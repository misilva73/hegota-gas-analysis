"""Step 3b (PLAN.md Sections 7.3-7.6 and 8): closed-form solves, the fixed-demand bound and block-model runs.

Inputs: inputs/scenarios.json (s2_scenarios.py), inputs/k_choice.json (s1f_choose_k.py), inputs/kappa_pq.json
(s1e_calibration.write_kappa_pq, via s3a_static.py), inputs/references/ (s1e), and the per-transaction arrays
of block_sim.classes.load_tx (INTERFACES.md Section 5), loaded once per FrameParams set.

What is computed:

- Closed form (PLAN.md 7.5) for the headline, every one-at-a-time sensitivity scenario and every cell of the
  elastic grid (scenarios.json k_selection_grid, run at the chosen K): baseline (alpha = 0, k = 1) and PQ, B*,
  the ratio, execution and state utilisation and the binding dimension, work included overall and in the three
  reporting groups, transactions and bytes per block, and cost per transaction for three shapes. Each scenario
  is also run through the block model (transition metrics and a closed-form agreement check).
- The fixed-demand bound (PLAN.md 7.6) per L: solve_fixed per transaction with historical fee caps, and the
  block-model transition with absolute fee-cap groups per class.
- The block-model runs of scenarios.json (headline and lambda = 0 at the chosen K and 2K; the fixed-demand
  bound at K and 2K): 7,200-block warm-up, switch, run to stationarity, per-block paths saved, settled values
  checked against the closed form (a failure makes the script exit with status 1 after writing everything), and
  the PLAN.md 6.1 check of K against 2K.
- The warm-up check per L against inputs/references/demand_cases.csv (PLAN.md 7.3).

Conventions (stated again in the report):

- Work is counted in units of an average source block's work (today's demand at P0 = L units per block).
  "Work included" is L sum_j m_j w_j; its ratio to the baseline is the share of the baseline's work still sent.
- Transactions and bytes per block are in trace units (per unit of work: the class's transactions and encoded
  bytes per source block), not rescaled by the calibration factors that rescale the gas bundles.
- Cost per transaction: median gas (execution + state, which both pay the base fee and the tip) of each shape,
  times the settled price B* + tip per gas. Tip per gas: pi(B*) when lambda = 1; pi(B*) / k_shape when
  lambda = 0, with k_shape = median PQ gas / median baseline gas of the shape (the tip per transaction kept).
- Stranded work (queued above its relative fee cap at the end of a run) is never included and is counted as
  priced out (INTERFACES.md Section 4); the reported peak backlog is the peak eligible backlog.

Run from block-sim/:  ../.venv/bin/python scripts/s3b_runs.py [--no-bm-all] [--allow-fail]
"""

from __future__ import annotations

import argparse
import dataclasses
import gc
import json
import math
import sys
import time
import warnings
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from block_sim import block_model as BM  # noqa: E402
from block_sim import equilibrium as EQ  # noqa: E402
from block_sim import inputs as INP  # noqa: E402
from block_sim.repricing import FrameParams  # noqa: E402

RESULTS = ROOT / "results"
PATHS_DIR = RESULTS / "s3b_paths"
GROUPS = ("floor_bound_small", "mid_sized", "heavy")  # TxArrays.group codes 0, 1, 2
SHAPES = {1: "transfer", 2: "erc20_transfer", 3: "swap"}  # TxArrays.shape codes
FULL_BLOCKS = 151_144
FULL_TX = 44_013_261
# EIP-7934 (ethereum/EIPs at b65a0196, EIPS/eip-7934.md lines 41-43): MAX_BLOCK_SIZE - SAFETY_MARGIN
EIP7934_MAX_RLP_BLOCK_SIZE = 10_485_760 - 2_097_152
WEI_PER_GWEI = 1e9
WEI_PER_ETH = 1e18
# Agreement of a block-model run's settled state with the closed form (as tests/test_block_model.py)
TOL_B_REL = 0.03
TOL_USAGE = 0.01
TOL_WORK_ABS = 0.005
TOL_FIXED_B_REL = 0.10  # absolute fee caps: the base fee saw-tooths around the marginal cap
FLOOR_B_MAX_WEI = 100  # closed form at the floor: the integer rule sticks at some tens of wei
# PLAN.md 6.1 rule tolerances, applied to the block-model check of K against 2K
TOL_K_B_REL = 0.02
TOL_K_WORK_PP = 1.0
K_MAX_ESCALATION = 192  # coordinator: double K up to 192 in the K-vs-2K check
KAPPA_FILE_TOL = 1e-3  # recomputed kappa' against inputs/kappa_pq.json, default FrameParams of P1/P2/P3


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _f(x):
    """JSON-safe float."""
    if x is None:
        return None
    x = float(x)
    return x if math.isfinite(x) else None


def pinned_component_files(log=print) -> list[Path]:
    """The components chunks readable now (a chunk still being written has no parquet footer yet and is
    skipped). Pinned once, so that every FrameParams set reads the same transactions while the fetch runs."""
    import pyarrow.parquet as pq
    from block_sim import classes as C
    ok = []
    for f in C.component_files():
        try:
            pq.ParquetFile(f).metadata
            ok.append(f)
        except Exception as e:  # noqa: BLE001 - any unreadable file is left out and reported
            log(f"skipping {f.name}: not readable yet ({type(e).__name__})")
    if not ok:
        raise FileNotFoundError("no readable components_*.parquet")
    return ok


def classes_api(files: list[Path] | None = None):
    """block_sim.classes (INTERFACES.md Section 5), imported late so that tests can pass their own. `files`
    pins the components chunks read by every load_tx call."""
    from block_sim import classes as C
    load = C.load_tx if files is None else (lambda fp=FrameParams(): C.load_tx(fp, files=files))
    return SimpleNamespace(load_tx=load, build_classes=C.build_classes, cut_points=C.cut_points, class_fee_caps=C.class_fee_caps)


def coverage_of(tx) -> dict:
    chunks = [Path(str(c)).name for c in getattr(tx, "chunks", [])]
    n_tx, n_blocks = int(len(tx.e)), int(tx.n_blocks)
    return dict(chunks=chunks, n_chunks=len(chunks), n_blocks=n_blocks, n_tx=n_tx, complete=bool(n_blocks == FULL_BLOCKS and n_tx == FULL_TX),
                share_blocks=n_blocks / FULL_BLOCKS, share_tx=n_tx / FULL_TX)


def coverage_cols(cov: dict) -> dict:
    return dict(cov_chunks=cov["n_chunks"], cov_blocks=cov["n_blocks"], cov_tx=cov["n_tx"], cov_complete=cov["complete"])


def fp_from(d: dict) -> FrameParams:
    return FrameParams(**d)


def fp_tag(fp: FrameParams) -> str:
    t = f"v{fp.verify_gas}_p{fp.proof_bytes}_{fp.floor_rule}"
    return t + (f"{fp.p3_floor_per_byte}" if fp.floor_rule == "P3" else "")


# ---------------------------------------------------------------- per FrameParams summaries

@dataclass
class ClassSet:
    """Classes at one K plus what the reports need per class: work share by reporting group, transactions and
    bytes per source block (per unit of multiplier), and the cut points."""

    K: int
    rule: str
    classes: BM.DemandClasses
    cuts: np.ndarray
    group_share: np.ndarray  # (K, 3): share of class c's baseline work (e + s) in each reporting group
    ntx: np.ndarray  # (K,) transactions per source block
    bytes_base: np.ndarray  # (K,) encoded bytes per source block today
    bytes_pq: np.ndarray  # (K,) as frame transactions
    abs_caps: tuple | None = None  # class_fee_caps output (headline parameters only)
    K_requested: int | None = None  # K asked for; K is the effective number of classes


@dataclass
class ParamSummary:
    fp: FrameParams
    coverage: dict
    kappa_pq_blocks: float  # kappa' recomputed from this parameter set's per-block sums
    sets: dict = field(default_factory=dict)  # K -> ClassSet
    shapes: pd.DataFrame | None = None
    group_work: np.ndarray | None = None  # (3,) baseline work share of each reporting group


def assign_classes(tx, cuts: np.ndarray, classes: BM.DemandClasses) -> np.ndarray:
    """Class label of each transaction from the cut points, checked against build_classes's E_base and S_base
    (tries half-open intervals [lo, hi), then (lo, hi])."""
    K = len(classes.names)
    if len(cuts) != K - 1:
        raise ValueError(f"cut_points gave {len(cuts)} cuts for {K} classes")
    nb = float(tx.n_blocks)
    for side in ("right", "left"):
        lab = np.searchsorted(np.asarray(cuts, float), np.asarray(tx.k, np.float64), side=side).astype(np.int16)
        Eb = np.bincount(lab, weights=tx.e, minlength=K) / nb
        Sb = np.bincount(lab, weights=tx.s, minlength=K) / nb
        if np.allclose(Eb, classes.E_base, rtol=1e-5, atol=1.0) and np.allclose(Sb, classes.S_base, rtol=1e-5, atol=1.0):
            return lab
    raise ValueError("cannot reproduce build_classes's class totals from cut_points: class assignment rule differs")


def class_set(tx, K: int, rule: str, api, *, with_caps: bool = False, n_cap_groups: int = 20) -> ClassSet:
    classes = api.build_classes(tx, K, rule)
    work = np.asarray(tx.e, np.float64) + tx.s
    cuts = np.asarray(api.cut_points(tx.k, work, K, rule), float)
    lab = assign_classes(tx, cuts, classes)
    Ke = len(classes.names)
    nb = float(tx.n_blocks)
    W = np.bincount(lab.astype(np.int64) * 3 + tx.group, weights=work, minlength=3 * Ke).reshape(Ke, 3)
    tot = W.sum(1, keepdims=True)
    gs = np.divide(W, tot, out=np.zeros_like(W), where=tot > 0)
    cs = ClassSet(K=Ke, rule=rule, classes=classes, cuts=cuts, group_share=gs, ntx=np.bincount(lab, minlength=Ke) / nb,
                  bytes_base=np.bincount(lab, weights=tx.size, minlength=Ke) / nb, bytes_pq=np.bincount(lab, weights=tx.size_pq, minlength=Ke) / nb)
    if with_caps:
        cs.abs_caps = tuple(tuple((float(c), float(w)) for c, w in grp) for grp in api.class_fee_caps(tx, cuts, n_groups=n_cap_groups))
    return cs


def class_set_safe(tx, K: int, rule: str, api, *, with_caps: bool = False, log=print) -> ClassSet:
    """class_set at K; if the cut rule cannot give K non-empty classes (ties in k collapse cut points), use the
    largest K that it can give (bisection; K = 1 always works). The ClassSet records the requested K
    (`K_requested`) and the effective one (`K`)."""
    try:
        cs = class_set(tx, K, rule, api, with_caps=with_caps)
    except ValueError as err:
        log(f"  K = {K}: {err}; looking for the largest K the cut rule supports")
        lo, hi, best = 1, K, None  # lo works (or is untried), hi fails
        while hi - lo > 1 or best is None:
            mid = max(lo, (lo + hi) // 2) if best is not None else lo
            try:
                c = class_set(tx, mid, rule, api, with_caps=False)
                best, lo = c, mid
            except ValueError:
                hi = mid
            if mid == lo and hi - lo <= 1:
                break
        cs = class_set(tx, best.K, rule, api, with_caps=with_caps) if with_caps else best
    cs.K_requested = K
    if cs.K != K:
        log(f"  K requested {K}, effective {cs.K} (cut points collapse on ties)")
    return cs


def escalate_K(K0: int, run_pair, *, K_max: int = 192, log=print) -> dict:
    """PLAN.md 6.1: "If they differ by more than the rule's tolerances, raise K". `run_pair(K)` returns the
    k_check dicts of the block-model check of K against 2K (headline and lambda = 0). Start at K0 and double K
    while any check fails, up to K_max; if the check still fails at the last K, use it and flag `capped`."""
    steps, K = [], int(K0)
    while True:
        checks = run_pair(K)
        ok = all(c["passed"] for c in checks)
        steps.append(dict(K=K, K2=2 * K, K_effective=[c.get("K") for c in checks], K2_effective=[c.get("K2") for c in checks],
                          checks=checks, passed=ok))
        log(f"  K check {K} vs {2 * K}: {'pass' if ok else 'fail'}")
        if ok or 2 * K > K_max:
            return dict(K_from_s1f=int(K0), K_final=K, K_escalated=K != K0, capped=not ok, steps=steps)
        K *= 2


def shape_stats(tx) -> pd.DataFrame:
    rows = []
    for code, name in SHAPES.items():
        m = np.asarray(tx.shape) == code
        n = int(m.sum())
        if n == 0:
            rows.append(dict(shape=name, n_tx=0, share_tx=0.0))
            continue
        e, s, ep, sp = (np.asarray(a)[m].astype(np.float64) for a in (tx.e, tx.s, tx.e_pq, tx.s_pq))
        g, gp = float(np.median(e + s)), float(np.median(ep + sp))
        rows.append(dict(shape=name, n_tx=n, share_tx=n / len(tx.e), e_med=float(np.median(e)), e_pq_med=float(np.median(ep)),
                         s_med=float(np.median(s)), s_pq_med=float(np.median(sp)), gas_med=g, gas_pq_med=gp, k_shape=gp / g if g > 0 else np.nan))
    return pd.DataFrame(rows)


def kappa_from_blocks(tx) -> float:
    b = np.asarray(tx.block_number, np.int64)
    b = b - b.min()
    E = np.bincount(b, weights=tx.e_pq)
    S = np.bincount(b, weights=tx.s_pq)
    keep = E + S > 0
    return float(np.maximum(E[keep], S[keep]).mean() / E[keep].mean())


def summarise(tx, fp: FrameParams, Ks, rule: str, api, *, caps_for=()) -> ParamSummary:
    ps = ParamSummary(fp=fp, coverage=coverage_of(tx), kappa_pq_blocks=kappa_from_blocks(tx))
    for K in Ks:
        ps.sets[K] = class_set(tx, K, rule, api, with_caps=K in caps_for)
    ps.shapes = shape_stats(tx)
    work = np.asarray(tx.e, np.float64) + tx.s
    gw = np.bincount(tx.group, weights=work, minlength=3)
    ps.group_work = gw / gw.sum()
    return ps


# ---------------------------------------------------------------- closed form (PLAN.md 7.5)

def _solve(refs, E, S, k, w, *, L, eps, lam, kappa, target) -> dict:
    a = refs.anchors
    return EQ.solve_elastic(E, S, k, L=L, eps=eps, lam=lam, tips=refs.tips, P0_wei=a.P0_wei, r_min=a.r_min, r_max=a.r_max, kappa=kappa,
                            target=target, w=w)


def _derived(prefix: str, r: dict, it: BM.Items, cs: ClassSet, refs, *, L, lam, gas_limit, pq: bool, shapes: pd.DataFrame | None) -> dict:
    """Utilisation, work by group, transactions, bytes and cost per transaction at a closed-form solution."""
    target = gas_limit / 2
    B = r["B_star_wei"]
    m = np.asarray(r["m"], float)
    out = {f"{prefix}B_star_wei": B, f"{prefix}B_star_gwei": B / WEI_PER_GWEI, f"{prefix}at_floor": r["at_floor"], f"{prefix}diverged": r["diverged"],
           f"{prefix}binding": r["binding"], f"{prefix}exec_util_limit": r["exec_gas"] / gas_limit, f"{prefix}state_util_limit": r["state_usage"] / gas_limit,
           f"{prefix}exec_util_target": r["exec_gas"] / target, f"{prefix}state_util_target": r["state_usage"] / target,
           f"{prefix}usage_over_target": max(r["exec_usage"], r["state_usage"]) / target,
           f"{prefix}work_included": L * r["work_included"]}
    gs = cs.group_share[it.cls]  # (n items, 3)
    wg = it.w[:, None] * gs
    for g, name in enumerate(GROUPS):
        den = wg[:, g].sum()
        out[f"{prefix}work_included_{name}"] = L * float(m @ wg[:, g]) / den if den > 0 else np.nan
    frac = it.w / cs.classes.w[it.cls]  # share of the class in this item (alpha or 1 - alpha)
    units = L * m * frac  # multiplier units of the class arriving per block, by item
    out[f"{prefix}tx_per_block"] = float(units @ cs.ntx[it.cls])
    by = np.where(it.adopting & pq, cs.bytes_pq[it.cls], cs.bytes_base[it.cls])
    out[f"{prefix}bytes_per_block"] = float(units @ by)
    out[f"{prefix}bytes_over_eip7934"] = out[f"{prefix}bytes_per_block"] / EIP7934_MAX_RLP_BLOCK_SIZE
    if shapes is not None and math.isfinite(B):
        pi = refs.tips.pi(B)
        for row in shapes.itertuples():
            if row.n_tx == 0:
                continue
            gas = row.gas_pq_med if pq else row.gas_med
            tip = pi if (lam == 1 or not pq) else pi / row.k_shape
            price = B + tip
            out[f"{prefix}tip_gwei_{row.shape}"] = tip / WEI_PER_GWEI
            out[f"{prefix}cost_gwei_{row.shape}"] = gas * price / WEI_PER_GWEI
            out[f"{prefix}cost_eth_{row.shape}"] = gas * price / WEI_PER_ETH
    return out


def closed_form_scenario(sc: dict, cs: ClassSet, refs, *, kappa_base: float, kappa_pq: float, shapes: pd.DataFrame | None = None) -> dict:
    """Baseline (alpha = 0, k = 1) and PQ closed-form solutions of one scenario, with derived quantities.
    Returns one flat dict with base_ and pq_ prefixed columns and the ratios."""
    L, eps, lam, alpha, G = float(sc["L"]), float(sc["eps"]), float(sc["lam"]), float(sc["alpha"]), int(sc["gas_limit"])
    it = BM.build_items(cs.classes, refs, alpha=alpha)
    kap = INP.kappa_for_adoption(alpha, kappa_base, kappa_pq)
    base = _solve(refs, it.E_pre, it.S_pre, np.ones(it.n), it.w, L=L, eps=eps, lam=lam, kappa=kappa_base, target=G / 2)
    pq = _solve(refs, it.E_post, it.S_post, it.k_post, it.w, L=L, eps=eps, lam=lam, kappa=kap, target=G / 2)
    row = dict(id=sc["id"], L=L, eps=eps, lam=lam, alpha=alpha, gas_limit=G, K=cs.K, rule=cs.rule, kappa_base=kappa_base, kappa_pq=kap,
               **{f"fp_{k}": v for k, v in sc["frame_params"].items()},
               tip_rule="pi(B*) per gas" if lam == 1 else "pi(B*)/k per gas (tip per transaction kept)")
    row.update(_derived("base_", base, it, cs, refs, L=L, lam=lam, gas_limit=G, pq=False, shapes=shapes))
    row.update(_derived("pq_", pq, it, cs, refs, L=L, lam=lam, gas_limit=G, pq=True, shapes=shapes))
    row["B_ratio"] = row["pq_B_star_wei"] / row["base_B_star_wei"]
    for suf in ["", *[f"_{g}" for g in GROUPS]]:
        b = row[f"base_work_included{suf}"]
        row[f"work_share_of_base{suf}"] = row[f"pq_work_included{suf}"] / b if b and b > 0 else np.nan
    row["tx_ratio"] = row["pq_tx_per_block"] / row["base_tx_per_block"] if row["base_tx_per_block"] > 0 else np.nan
    row["_pq_solution"] = pq  # kept in memory for the block-model check, dropped before writing
    return row


# ---------------------------------------------------------------- fixed-demand bound (PLAN.md 7.6)

def fixed_bound_pertx(tx, refs, *, L: float, kappa_base: float, kappa_pq: float, gas_limit: int) -> dict:
    """solve_fixed per transaction, baseline and PQ, with historical fee caps (absolute, in wei). Caps of 0 wei
    are raised to 1 wei (counted)."""
    nb = float(tx.n_blocks)
    cap = np.asarray(tx.fee_cap_wei, np.float64)
    n_zero = int((cap <= 0).sum())
    cap = np.maximum(cap, 1.0)
    work = np.asarray(tx.e, np.float64) + tx.s
    grp = np.asarray(tx.group)
    gw = np.bincount(grp, weights=work, minlength=3)
    out = dict(id=f"fixed_L{L:g}", L=L, gas_limit=gas_limit, n_caps_raised_to_1wei=n_zero)
    for pref, e, s, kap in (("base_", tx.e, tx.s, kappa_base), ("pq_", tx.e_pq, tx.s_pq, kappa_pq)):
        E, S = INP.rescale_bundles(np.asarray(e, np.float64) / nb, np.asarray(s, np.float64) / nb, refs)
        r = EQ.solve_fixed(E, S, cap, L=L, kappa=kap, target=gas_limit / 2, w=work)
        del E, S
        keep = r["keep"]
        kept_g = np.bincount(grp, weights=keep * work, minlength=3)
        out.update({f"{pref}B_dagger_wei": r["B_dagger_wei"], f"{pref}B_dagger_gwei": r["B_dagger_wei"] / WEI_PER_GWEI, f"{pref}at_floor": r["at_floor"],
                    f"{pref}binding": r["binding"], f"{pref}kappa": kap, f"{pref}exec_util_limit": r["exec_usage"] / kap / gas_limit,
                    f"{pref}state_util_limit": r["state_usage"] / gas_limit, f"{pref}usage_over_target": max(r["exec_usage"], r["state_usage"]) / (gas_limit / 2),
                    f"{pref}work_kept": r["work_kept"], f"{pref}work_dropped": 1 - r["work_kept"]})
        for g, name in enumerate(GROUPS):
            out[f"{pref}work_dropped_{name}"] = 1 - kept_g[g] / gw[g] if gw[g] > 0 else np.nan
        del keep, r
    return out


def fixed_items_solution(it: BM.Items, abs_caps: tuple, refs, *, L: float, kappa: float, target: float) -> dict:
    """solve_fixed on the block model's own (item, cap group) pairs: the settled state the absolute-cap block
    model should reach (as tests/test_block_model.py)."""
    E, S, C, W = [], [], [], []
    for j in range(it.n):
        for cap, w in abs_caps[it.cls[j]]:
            E.append(it.E_post[j] * w); S.append(it.S_post[j] * w); C.append(max(cap, 1.0)); W.append(it.w[j] * w)
    return EQ.solve_fixed(np.array(E), np.array(S), np.array(C), L=L, kappa=kappa, target=target, w=np.array(W))


# ---------------------------------------------------------------- block model

def _stat_kw(settings: dict) -> dict:
    st = settings["stationarity"]
    return dict(min_blocks=st["min_blocks"], max_blocks=st["max_blocks"], window=st["window"], rtol=st["rtol"], check_every=st["check_every"])


def run_block_model(sc: dict, cs: ClassSet, refs, settings: dict, *, kappa_base: float, kappa_pq: float, closed: dict | None = None,
                    fixed: bool = False) -> tuple[dict, pd.DataFrame]:
    """Warm-up, switch and run to stationarity; transition metrics, settled values and the agreement check
    against the closed form (`closed`: the PQ solution of solve_elastic on the same items; for fixed runs it
    is computed here from the absolute cap groups)."""
    L, eps, lam, alpha, G = float(sc["L"]), float(sc["eps"]), float(sc["lam"]), float(sc["alpha"]), int(sc["gas_limit"])
    it = BM.build_items(cs.classes, refs, alpha=alpha)
    kap = INP.kappa_for_adoption(alpha, kappa_base, kappa_pq)
    abs_caps = cs.abs_caps if fixed else None
    if fixed and abs_caps is None:
        raise ValueError("fixed-demand block-model run needs the class's absolute fee caps")
    dp = BM.demand_params(refs, L=L, eps=eps, lam=lam, kappa_post=kap, gas_limit=G, abs_caps=abs_caps)
    warm = int(settings["warm_blocks"])
    t0 = time.time()
    bm, info = BM.run_switch(dp, it, refs, warm_blocks=warm, **_stat_kw(settings))
    df = bm.frame()
    tr = settings["transition"]
    tm = BM.transition_metrics(df, warm, settle_window=tr["settle_window"], pre_window=tr["pre_window"], frac=tr["frac_of_move"])
    sv = BM.settled_values(df, window=tr["settle_window"])
    row = dict(id=sc["id"], L=L, eps=eps, lam=lam, alpha=alpha, gas_limit=G, K=cs.K, rule=cs.rule, fixed=fixed, kappa_pq=kap,
               **{f"fp_{k}": v for k, v in sc["frame_params"].items()}, blocks_after_switch=info["blocks"], stationary=info["stationary"],
               diverged=info["diverged"], runtime_s=time.time() - t0)
    row.update({f"bm_{k}": v for k, v in tm.items()})
    row["bm_B_old_gwei"] = tm["B_old_wei"] / WEI_PER_GWEI
    row["bm_B_new_gwei"] = tm["B_new_wei"] / WEI_PER_GWEI
    row.update({f"bm_{k}": v for k, v in sv.items()})
    row["bm_work_share_of_L"] = sv["work_included"] / L
    # by reporting group and transactions per block, from the per-class included work
    post = df.iloc[-tr["settle_window"]:]
    inc_c = np.array([post[f"included_{n}"].mean() for n in it.class_names])
    for g, name in enumerate(GROUPS):
        den = float(cs.classes.w @ cs.group_share[:, g])
        row[f"bm_work_share_of_L_{name}"] = float(inc_c @ cs.group_share[:, g]) / (L * den) if den > 0 else np.nan
    row["bm_tx_per_block"] = float((inc_c / cs.classes.w) @ cs.ntx)
    row["bm_stranded_work_end"] = tm["stranded_work_end"]
    row["bm_total_dropped"] = float(df.dropped.iloc[warm:].sum()) if "dropped" in df else 0.0
    # closed-form agreement
    if fixed:
        cf = fixed_items_solution(it, abs_caps, refs, L=L, kappa=kap, target=G / 2)
        row["cf_B_wei"], row["cf_work_share"] = cf["B_dagger_wei"], cf["work_kept"]
        row["cf_at_floor"] = cf["at_floor"]
        B_ok = abs(sv["B_wei"] / cf["B_dagger_wei"] - 1) < TOL_FIXED_B_REL or (cf["at_floor"] and sv["B_wei"] < FLOOR_B_MAX_WEI)
        work_ok = abs(row["bm_work_share_of_L"] - cf["work_kept"]) < 0.02
        usage_ok = True
        crossed = np.nonzero(df.B.to_numpy()[warm:] >= cf["B_dagger_wei"])[0]
        row["blocks_to_B_dagger"] = int(crossed[0]) if crossed.size else None
    else:
        cf = closed
        row["cf_B_wei"], row["cf_work_share"], row["cf_at_floor"] = cf["B_star_wei"], cf["work_included"], cf["at_floor"]
        if cf["diverged"]:
            B_ok = work_ok = usage_ok = bool(info["diverged"])
        elif cf["at_floor"]:
            B_ok = sv["B_wei"] < FLOOR_B_MAX_WEI
            usage_ok = sv["usage_over_target"] <= 1 + TOL_USAGE
            work_ok = abs(row["bm_work_share_of_L"] - cf["work_included"]) < TOL_WORK_ABS
        else:
            B_ok = abs(sv["B_wei"] / cf["B_star_wei"] - 1) < TOL_B_REL
            usage_ok = abs(sv["usage_over_target"] - 1) < TOL_USAGE
            work_ok = abs(row["bm_work_share_of_L"] - cf["work_included"]) < TOL_WORK_ABS
    row["cf_B_gwei"] = row["cf_B_wei"] / WEI_PER_GWEI
    row["bm_vs_cf_B_rel"] = sv["B_wei"] / row["cf_B_wei"] - 1 if row["cf_B_wei"] and math.isfinite(row["cf_B_wei"]) else np.nan
    row["bm_vs_cf_work_pp"] = 100 * (row["bm_work_share_of_L"] - row["cf_work_share"])
    row["agree_B"], row["agree_usage"], row["agree_work"] = bool(B_ok), bool(usage_ok), bool(work_ok)
    row["agree"] = bool(B_ok and usage_ok and work_ok and (info["stationary"] or cf.get("diverged", False)))
    return row, df


def warmup_check(cs: ClassSet, refs, settings: dict) -> list[dict]:
    """PLAN.md 7.3: the baseline warm-up per demand case against the simulator's settled values, with the
    criteria of the spam analysis's test (near-target cases: B0 within 25%, binding utilisation within 0.01 of
    0.5; floor case: B below 100 wei and utilisation below 0.45)."""
    out = []
    it = BM.build_items(cs.classes, refs, alpha=1.0)
    for name, dc in refs.demand_cases.items():
        dp = BM.demand_params(refs, L=dc.L, eps=dc.epsilon)
        df = BM.warm_up(dp, it, refs, int(settings["warm_blocks"])).frame()
        st = BM.settled_stats(df)
        B = st["B0_gwei"] * WEI_PER_GWEI
        if dc.B0_wei > 1000:
            ok = abs(math.log(B / dc.B0_wei)) < math.log(1.25) and abs(st["util_binding"] - 0.5) < 0.01
            crit = "B within 25% of the simulator's, binding utilisation within 0.01 of 0.5"
        else:
            ok = B < FLOOR_B_MAX_WEI and st["util_binding"] < 0.45
            crit = "floor regime: B < 100 wei and binding utilisation < 0.45"
        out.append(dict(case=name, L=dc.L, eps=dc.epsilon, regime=dc.regime, model_B_gwei=st["B0_gwei"], sim_B_gwei=dc.B0_gwei,
                        model_util_binding=st["util_binding"], sim_util_max=dc.util_max, model_util_exec=st["util_exec"], sim_util_exec=dc.util_exec,
                        model_util_state=st["util_state"], sim_util_state=dc.util_state, criterion=crit, passed=bool(ok)))
    return out


def k_check(rK: dict, r2K: dict) -> dict:
    """PLAN.md 6.1 block-model check of K against 2K, with the rule's tolerances (B 2%, work 1 pp; blocks to
    90% and peak eligible backlog at 2% relative, or 2 blocks and 0.01 work units absolute)."""
    def rel(a, b):
        return abs(a / b - 1) if b else (0.0 if a == b else math.inf)
    b90a, b90b = rK["bm_blocks_to_90"], r2K["bm_blocks_to_90"]
    d = dict(id=rK["id"].rsplit("_", 1)[0], K=rK["K"], K2=r2K["K"],
             B_rel=rel(rK["bm_B_wei"], r2K["bm_B_wei"]), work_pp=100 * abs(rK["bm_work_share_of_L"] - r2K["bm_work_share_of_L"]),
             blocks_to_90=[b90a, b90b], peak_eligible_backlog=[rK["bm_peak_eligible_backlog_work"], r2K["bm_peak_eligible_backlog_work"]])
    d["pass_B"] = d["B_rel"] <= TOL_K_B_REL
    d["pass_work"] = d["work_pp"] <= TOL_K_WORK_PP
    d["pass_blocks_to_90"] = (b90a is not None and b90b is not None and (abs(b90a - b90b) <= max(2, TOL_K_B_REL * max(b90a, b90b))))
    pa, pb = d["peak_eligible_backlog"]
    d["pass_peak_backlog"] = abs(pa - pb) <= max(0.01, TOL_K_B_REL * max(pa, pb))
    d["passed"] = bool(d["pass_B"] and d["pass_work"] and d["pass_blocks_to_90"] and d["pass_peak_backlog"])
    return d


# ---------------------------------------------------------------- scenario bookkeeping

def resolve_K(K, K_chosen: int):
    if K in ("chosen", "swept"):
        return K_chosen
    if K == "2*chosen":
        return 2 * K_chosen
    return int(K)


def collect_scenarios(sc: dict) -> list[dict]:
    """Elastic closed-form scenarios: headline, sensitivity and grid cells (K swept -> chosen)."""
    out = [dict(sc["headline"], set="headline", axis="", value="")]
    for s in sc["sensitivity"]:
        out.append(dict(s, set="sensitivity"))
    for c in sc["k_selection_grid"]["cells"]:
        out.append(dict(c, id=c["id"].replace("ksel_", "grid_"), K="chosen", set="grid", axis="", value=""))
    return out


def _fp_key(fp_dict: dict) -> tuple:
    fp = fp_from(fp_dict)
    return (fp.verify_gas, fp.proof_bytes, fp.floor_rule, fp.p3_floor_per_byte, fp.proof_limit)


def run_all(*, scenarios: dict, K_chosen: int, rule: str, kappa_pq_file: float, refs, api, bm_all: bool = True,
            save_paths: Path | None = PATHS_DIR, log=print, kappa_pq_by_rule: dict | None = None) -> dict:
    """Everything of this step, in memory. Returns dict of DataFrames and the checks dict."""
    settings = scenarios["run_settings"]
    kappa_base = refs.calibration.kappa
    elastic = collect_scenarios(scenarios)
    bm_listed = scenarios["block_model_runs"]
    fixed_list = scenarios["fixed_demand_bound"]
    head_fp = scenarios["headline"]["frame_params"]
    head_key = _fp_key(head_fp)
    K_from_s1f = K_chosen
    summaries: dict[tuple, ParamSummary] = {}
    fixed_rows, timings, paths = [], {}, {}

    # 1. headline parameters: K escalation (PLAN.md 6.1 "raise K"), then the sets at the final K and the
    #    per-transaction fixed bound, while the transactions are in memory
    fp = fp_from(head_fp)
    t = time.time()
    tx = api.load_tx(fp)
    t_load = time.time() - t
    ps = summarise(tx, fp, [], rule, api)
    summaries[head_key] = ps

    def get_set(K: int, caps: bool = False) -> ClassSet:
        if K not in ps.sets:
            ps.sets[K] = class_set_safe(tx, K, rule, api, with_caps=caps, log=log)
        elif caps and ps.sets[K].abs_caps is None:
            cs = ps.sets[K]
            cs.abs_caps = tuple(tuple((float(c), float(w)) for c, w in grp) for grp in api.class_fee_caps(tx, cs.cuts, n_groups=20))
        return ps.sets[K]

    pair = [s for s in bm_listed if s["solver"] == "block_model" and s["K"] == "chosen"]  # headline and lambda = 0

    def run_pair(K: int) -> list[dict]:
        out = []
        for s in pair:
            rows = []
            for KK in (K, 2 * K):
                cs = get_set(KK)
                closed = closed_form_scenario(s, cs, refs, kappa_base=kappa_base, kappa_pq=ps.kappa_pq_blocks)["_pq_solution"]
                rows.append(run_block_model(s, cs, refs, settings, kappa_base=kappa_base, kappa_pq=ps.kappa_pq_blocks, closed=closed)[0])
            kc = k_check(rows[0], rows[1])
            kc["id"] = s["id"].rsplit("_", 1)[0]
            kc["K_requested"], kc["K2_requested"] = K, 2 * K
            out.append(kc)
        return out

    t = time.time()
    esc = escalate_K(K_from_s1f, run_pair, K_max=K_MAX_ESCALATION, log=log) if pair else dict(
        K_from_s1f=K_from_s1f, K_final=K_from_s1f, K_escalated=False, capped=False, steps=[])
    timings["K_escalation"] = time.time() - t
    K_chosen = esc["K_final"]
    for K in list(ps.sets):  # keep only the sets used from here on
        if K not in (1, K_chosen, 2 * K_chosen):
            del ps.sets[K]
    get_set(1)
    get_set(K_chosen, caps=True)
    get_set(2 * K_chosen, caps=True)
    log(f"[{fp_tag(fp)}] load_tx {t_load:.1f}s, {ps.coverage['n_tx']:,} tx, {ps.coverage['n_blocks']:,} blocks, kappa' (blocks) "
        f"{ps.kappa_pq_blocks:.4f}; K from s1f {K_from_s1f}, final K {K_chosen} (effective {ps.sets[K_chosen].K})"
        + (" CAPPED: K-vs-2K check still fails" if esc["capped"] else ""))
    timings[f"load_and_summarise_{fp_tag(fp)}"] = time.time() - t
    for f in fixed_list:
        t = time.time()
        r = fixed_bound_pertx(tx, refs, L=float(f["L"]), kappa_base=kappa_base, kappa_pq=ps.kappa_pq_blocks, gas_limit=int(f["gas_limit"]))
        r.update(coverage_cols(ps.coverage))
        fixed_rows.append(r)
        timings[f"fixed_pertx_{f['id']}"] = time.time() - t
        log(f"  fixed bound L={f['L']}: B_dagger {r['pq_B_dagger_gwei']:.4g} gwei, work dropped {r['pq_work_dropped']:.3f} ({time.time() - t:.1f}s)")
    del tx
    gc.collect()

    # 2. the other parameter sets, at the final K
    need: dict[tuple, dict] = {}
    for s in elastic + bm_listed:
        key = _fp_key(s["frame_params"])
        if key != head_key:
            need.setdefault(key, dict(fp=s["frame_params"], Ks=set()))["Ks"].add(resolve_K(s["K"], K_chosen))
    for key, nd in need.items():
        fp = fp_from(nd["fp"])
        t = time.time()
        tx = api.load_tx(fp)
        t_load = time.time() - t
        ps2 = summarise(tx, fp, [], rule, api)
        for K in sorted(nd["Ks"]):
            ps2.sets[K] = class_set_safe(tx, K, rule, api, log=log)
        summaries[key] = ps2
        log(f"[{fp_tag(fp)}] load_tx {t_load:.1f}s, summary {time.time() - t - t_load:.1f}s, kappa' (blocks) {ps2.kappa_pq_blocks:.4f}")
        timings[f"load_and_summarise_{fp_tag(fp)}"] = time.time() - t
        del tx
        gc.collect()

    by_rule = dict(kappa_pq_by_rule or {})

    def kappa_for(key) -> float:
        # kappa' recomputed from this parameter set's own per-block repriced sums (PLAN.md 7.2 step 5;
        # coordinator decision). inputs/kappa_pq.json is used only as a check (below).
        return summaries[key].kappa_pq_blocks

    def kappa_source(key) -> str:
        return "per-block sums of this parameter set"

    # check against inputs/kappa_pq.json at the default FrameParams of each floor rule: must agree to 1e-3
    kappa_file_check = []
    for fr in ("P1", "P2", "P3"):
        key = _fp_key(dataclasses.asdict(FrameParams(floor_rule=fr)))
        file_v = by_rule.get(fr, kappa_pq_file if fr == "P1" else None)
        if key not in summaries or file_v is None:
            continue
        rec = summaries[key].kappa_pq_blocks
        kappa_file_check.append(dict(floor_rule=fr, file=float(file_v), recomputed=rec, abs_diff=abs(rec - file_v), passed=abs(rec - file_v) <= KAPPA_FILE_TOL))
    bad = [c for c in kappa_file_check if not c["passed"]]
    if bad:
        raise ValueError(f"kappa' recomputed from per-block sums disagrees with inputs/kappa_pq.json by more than {KAPPA_FILE_TOL}: {bad} "
                         "(different data coverage or repricing between s3a and s3b?)")

    head = summaries[head_key]
    coverage = head.coverage
    # closed form
    cf_rows = []
    t = time.time()
    for s in elastic:
        key = _fp_key(s["frame_params"])
        ps = summaries[key]
        cs = ps.sets[resolve_K(s["K"], K_chosen)]
        row = closed_form_scenario(s, cs, refs, kappa_base=kappa_base, kappa_pq=kappa_for(key), shapes=ps.shapes)
        row.update(set=s["set"], axis=s.get("axis", ""), value=str(s.get("value", "")), kappa_pq_source=kappa_source(key), kappa_pq_recomputed=summaries[key].kappa_pq_blocks)
        row.update(coverage_cols(ps.coverage))
        cf_rows.append(row)
    timings["closed_form_all"] = time.time() - t
    log(f"closed form: {len(cf_rows)} scenarios in {timings['closed_form_all']:.1f}s")
    by_id = {r["id"]: r for r in cf_rows}

    # block-model runs: the listed ones (paths saved), then (optionally) every elastic scenario
    bm_rows = []
    t = time.time()
    for s in bm_listed:
        key = _fp_key(s["frame_params"])
        ps = summaries[key]
        K = resolve_K(s["K"], K_chosen)
        cs = ps.sets[K]
        fixed = s["solver"] == "block_model_fixed"
        closed = None
        if not fixed:
            closed = closed_form_scenario(s, cs, refs, kappa_base=kappa_base, kappa_pq=kappa_for(key))["_pq_solution"]
        row, df = run_block_model(s, cs, refs, settings, kappa_base=kappa_base, kappa_pq=kappa_for(key), closed=closed, fixed=fixed)
        row.update(listed=True, set="listed", K_label=s["K"])
        row.update(coverage_cols(ps.coverage))
        bm_rows.append(row)
        paths[s["id"]] = df
        log(f"  {s['id']}: K={K} B {row['bm_B_new_gwei']:.4g} gwei vs closed form {row['cf_B_gwei']:.4g}, to 90% {row['bm_blocks_to_90']} blocks, "
            f"agree={row['agree']} ({row['runtime_s']:.1f}s)")
    # fixed-demand bound transition per L (chosen K)
    for f in fixed_list:
        if float(f["L"]) == float(scenarios["headline"]["L"]) and any(b["solver"] == "block_model_fixed" for b in bm_listed):
            continue  # already run as bm_fixed_K
        s = dict(f, id=f"bm_fixed_L{float(f['L']):g}_K", K="chosen", eps=0.0)
        row, df = run_block_model(s, head.sets[K_chosen], refs, settings, kappa_base=kappa_base, kappa_pq=head.kappa_pq_blocks, fixed=True)
        row.update(listed=False, set="fixed_per_L", K_label="chosen")
        row.update(coverage_cols(head.coverage))
        bm_rows.append(row)
        paths[s["id"]] = df
        log(f"  {s['id']}: B {row['bm_B_new_gwei']:.4g} gwei vs class-group B_dagger {row['cf_B_gwei']:.4g}, agree={row['agree']}")
    if bm_all:
        for s in elastic:
            key = _fp_key(s["frame_params"])
            cs = summaries[key].sets[resolve_K(s["K"], K_chosen)]
            row, _ = run_block_model(s, cs, refs, settings, kappa_base=kappa_base, kappa_pq=kappa_for(key), closed=by_id[s["id"]]["_pq_solution"])
            row.update(listed=False, set=s["set"], K_label=s["K"])
            row.update(coverage_cols(summaries[key].coverage))
            bm_rows.append(row)
    timings["block_model_all"] = time.time() - t
    log(f"block model: {len(bm_rows)} runs in {timings['block_model_all']:.1f}s")
    bm_df = pd.DataFrame(bm_rows)
    # transition metrics onto the closed-form rows
    cf_df = pd.DataFrame([{k: v for k, v in r.items() if k != "_pq_solution"} for r in cf_rows])
    if bm_all:
        tm = bm_df[bm_df.set.isin(["headline", "sensitivity", "grid"])].set_index("id")
        for c in ("bm_B_old_wei", "bm_B_new_wei", "bm_blocks_to_90", "bm_overshoot", "bm_peak_eligible_backlog_work", "bm_peak_backlog_work",
                  "bm_stranded_work_end", "bm_share_blocks_above_target", "bm_util_exec_limit", "bm_util_state_limit", "stationary", "agree"):
            cf_df[c] = cf_df.id.map(tm[c])

    # checks
    t = time.time()
    warm = warmup_check(head.sets[K_chosen], refs, settings)
    timings["warmup_check"] = time.time() - t
    listed = bm_df[bm_df.listed]
    kchecks = []
    for base_id in sorted({i.rsplit("_", 1)[0] for i in listed.id}):
        a, b = listed[listed.id == f"{base_id}_K"], listed[listed.id == f"{base_id}_2K"]
        if len(a) and len(b) and not a.iloc[0]["fixed"]:
            kchecks.append(k_check(a.iloc[0].to_dict(), b.iloc[0].to_dict()))
    agreement_fail = [dict(id=r.id, fixed=bool(r.fixed), bm_B_gwei=r.bm_B_wei / WEI_PER_GWEI, cf_B_gwei=r.cf_B_gwei, B_rel=r.bm_vs_cf_B_rel,
                           work_pp=r.bm_vs_cf_work_pp, usage_over_target=r.bm_usage_over_target, stationary=bool(r.stationary))
                      for r in bm_df[~bm_df.agree].itertuples()]
    fatal = [f for f in agreement_fail if f["id"] in set(listed.id) or f["id"].startswith("bm_fixed")]
    kappa_check = dict(kappa_pq_file=kappa_pq_file, kappa_pq_recomputed=head.kappa_pq_blocks, tolerance=KAPPA_FILE_TOL,
                       by_floor_rule=kappa_file_check,
                       note="every scenario uses kappa' recomputed from its own parameter set's per-block sums; inputs/kappa_pq.json is a check only")
    checks = dict(generated_utc=_now(), script="scripts/s3b_runs.py", coverage=coverage, K_chosen=K_chosen, rule=rule, kappa_base=kappa_base,
                  K_from_s1f=esc["K_from_s1f"], K_final=esc["K_final"], K_final_effective=head.sets[K_chosen].K, K_escalated=esc["K_escalated"],
                  K_escalation_capped=esc["capped"], K_escalation_max=K_MAX_ESCALATION, K_escalation_steps=esc["steps"],
                  kappa_pq=kappa_check, kappa_pq_by_params={fp_tag(ps.fp): dict(kappa=kappa_for(k), source=kappa_source(k), recomputed_from_blocks=ps.kappa_pq_blocks)
                                                         for k, ps in summaries.items()},
                  coverage_by_params={fp_tag(ps.fp): coverage_cols(ps.coverage) for ps in summaries.values()},
                  warmup=warm, warmup_passed=all(w["passed"] for w in warm), k_check=kchecks, k_check_passed=all(k["passed"] for k in kchecks),
                  agreement=dict(tolerances=dict(B_rel=TOL_B_REL, usage_over_target=TOL_USAGE, work_share_abs=TOL_WORK_ABS, fixed_B_rel=TOL_FIXED_B_REL,
                                                 floor_B_max_wei=FLOOR_B_MAX_WEI),
                                 n_runs=len(bm_df), n_agree=int(bm_df.agree.sum()), failures=agreement_fail, fatal_failures=fatal),
                  shapes={fp_tag(ps.fp): ps.shapes.to_dict("records") for ps in summaries.values() if ps.fp == fp_from(head_fp)},
                  group_work_share=dict(zip(GROUPS, map(float, head.group_work))),
                  classes={str(K): dict(names=list(cs.classes.names), k=cs.classes.k.tolist(), w=cs.classes.w.tolist(), cuts=cs.cuts.tolist(),
                                        group_share=cs.group_share.tolist(), tx_per_block=cs.ntx.tolist(), bytes_per_block=cs.bytes_base.tolist(),
                                        bytes_per_block_pq=cs.bytes_pq.tolist()) for K, cs in head.sets.items()},
                  conventions=dict(work="units of an average source block's work; work_included = L sum_j m_j w_j; work_share_of_base = PQ / baseline",
                                   tip_rule="lambda = 1: tip per gas pi(B*); lambda = 0: pi(B*) / k_shape (tip per transaction kept)",
                                   cost_gas="median (execution + state) gas of each shape, times B* + tip per gas",
                                   tx_and_bytes="trace units per unit of work (not rescaled by the calibration factors)",
                                   stranded="queued work above its relative fee cap at the end of a run: never included, counted as priced out",
                                   peak_backlog="peak eligible backlog (units of work)", eip7934_max_rlp_block_size=EIP7934_MAX_RLP_BLOCK_SIZE),
                  timings_s=timings)
    return dict(closed_form=cf_df, fixed=pd.DataFrame(fixed_rows), block_runs=bm_df, paths=paths, checks=checks)


def write_outputs(res: dict, out_dir: Path = RESULTS) -> None:
    out_dir.mkdir(parents=True, exist_ok=True)
    pdir = out_dir / "s3b_paths"
    pdir.mkdir(exist_ok=True)
    res["closed_form"].to_csv(out_dir / "s3b_closed_form.csv", index=False)
    res["fixed"].to_csv(out_dir / "s3b_fixed_bound.csv", index=False)
    res["block_runs"].to_csv(out_dir / "s3b_block_runs.csv", index=False)
    cov = res["checks"]["coverage"]
    import pyarrow as pa
    import pyarrow.parquet as pq
    for rid, df in res["paths"].items():
        tab = pa.Table.from_pandas(df, preserve_index=False)
        meta = dict(tab.schema.metadata or {})
        meta[b"s3b_coverage"] = json.dumps({k: v for k, v in cov.items() if k != "chunks"} | {"chunks": cov["chunks"]}).encode()
        meta[b"s3b_run"] = json.dumps(dict(id=rid, t_switch=res["checks"].get("t_switch"))).encode()
        pq.write_table(tab.replace_schema_metadata(meta), pdir / f"{rid}.parquet")
    (out_dir / "s3b_checks.json").write_text(json.dumps(res["checks"], indent=2, default=_json_default) + "\n")


def _json_default(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return _f(o)
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(type(o))


def main() -> int:
    # BlockModel.frame() (Phase 1) adds per-class columns one at a time; pandas warns about fragmentation
    warnings.filterwarnings("ignore", category=pd.errors.PerformanceWarning)
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--no-bm-all", action="store_true", help="run the block model only for the scenarios.json runs and the fixed bound")
    ap.add_argument("--allow-fail", action="store_true", help="exit 0 even if a listed block-model run disagrees with the closed form")
    a = ap.parse_args()
    t0 = time.time()
    refs = INP.load_references()
    scenarios = INP.load_scenarios()
    kc = json.loads((INP.INPUTS_DIR / "k_choice.json").read_text())
    K_chosen, rule = int(kc["K"]), kc.get("rule", "work_quantile")
    kappa_pq = INP.load_kappa_pq()
    kj = json.loads((INP.INPUTS_DIR / "kappa_pq.json").read_text())
    by_rule = {r: float(v["kappa_pq"] if isinstance(v, dict) else v) for r, v in (kj.get("by_floor_rule") or {}).items()}
    print(f"K = {K_chosen} ({rule}), kappa = {refs.calibration.kappa:.4f}, kappa' = {kappa_pq:.4f}")
    files = pinned_component_files()
    print(f"components chunks pinned: {len(files)}")
    res = run_all(scenarios=scenarios, K_chosen=K_chosen, rule=rule, kappa_pq_file=kappa_pq, refs=refs, api=classes_api(files), bm_all=not a.no_bm_all,
                  kappa_pq_by_rule=by_rule)
    res["checks"]["t_switch"] = int(scenarios["run_settings"]["warm_blocks"])
    res["checks"]["kappa_pq_by_floor_rule_file"] = by_rule or None
    res["checks"]["k_choice"] = {k: v for k, v in kc.items() if k in ("K", "rule", "reason", "deviation_from_plan")}
    res["checks"]["timings_s"]["total"] = time.time() - t0
    write_outputs(res)
    ch = res["checks"]
    cov = ch["coverage"]
    print(f"coverage: {cov['n_chunks']} chunks, {cov['n_blocks']:,} blocks, {cov['n_tx']:,} transactions ({'complete' if cov['complete'] else 'PARTIAL'})")
    print(f"warm-up check: {'pass' if ch['warmup_passed'] else 'FAIL'}; K vs 2K: {'pass' if ch['k_check_passed'] else 'FAIL'}; "
          f"block model vs closed form: {ch['agreement']['n_agree']}/{ch['agreement']['n_runs']} agree")
    print(f"total {time.time() - t0:.1f}s")
    if ch["agreement"]["fatal_failures"]:
        print("FAIL: block-model runs disagree with the closed form:", file=sys.stderr)
        for f in ch["agreement"]["fatal_failures"]:
            print("  ", f, file=sys.stderr)
        if not a.allow_fail:
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
