"""Step 3b and 4 drivers (scripts/s3b_runs.py, scripts/s4_report.py) on small synthetic transaction sets.

The classes API (INTERFACES.md Section 5) is replaced by a small fake with the same signatures, so these tests
do not depend on block_sim.classes or on the fetched data."""

import copy
import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from block_sim import block_model as BM
from block_sim.equilibrium import solve_elastic
from block_sim.inputs import load_references, load_scenarios, rescale_bundles
from block_sim.repricing import FrameParams

ROOT = Path(__file__).resolve().parents[1]


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


S3B = _load("s3b_runs")
S4 = _load("s4_report")


@pytest.fixture(scope="module")
def refs():
    return load_references()


# ---------------------------------------------------------------- synthetic transactions and a fake classes API

def _pq_exec(e, n_bytes, fp: FrameParams):
    body = e + 25_000 + fp.verify_gas + 16 * fp.proof_bytes
    per_byte = {"P1": 64, "P2": 0, "P3": fp.p3_floor_per_byte}[fp.floor_rule]
    return np.maximum(body, 12_000 + 64 * (n_bytes + 200) + per_byte * fp.proof_bytes)


def make_tx(refs, fp: FrameParams = FrameParams(), n_blocks: int = 40, per_block: int = 250, seed: int = 0):
    """Transfers, ERC-20 transfers, swaps and heavier calls; totals scaled to the trace anchors E0, S0."""
    rng = np.random.default_rng(seed)
    n = n_blocks * per_block
    shape = rng.choice([0, 1, 2, 3], size=n, p=[0.4, 0.3, 0.2, 0.1]).astype(np.int8)
    e = np.where(shape == 1, 21_000.0, np.where(shape == 2, 50_000.0, np.where(shape == 3, 160_000.0, rng.lognormal(12.5, 0.9, n))))
    s = np.where(shape == 0, rng.lognormal(11.5, 1.0, n), np.where(shape == 2, 20_000.0 * (rng.random(n) < 0.3), 0.0))
    other = shape == 0
    a = refs.anchors
    e[other] *= (a.E0 * n_blocks - e[~other].sum()) / e[other].sum()
    s[other] *= (a.S0 * n_blocks - s[~other].sum()) / s[other].sum()
    nbytes = np.where(shape == 1, 0, np.where(shape == 2, 68, rng.integers(100, 3000, n)))

    def pq(fp_):
        return _pq_exec(e, nbytes, fp_)

    e_pq = pq(fp)
    k = (e_pq + s) / (e + s)
    k_spec = (pq(FrameParams()) + s) / (e + s)
    group = np.where(k_spec >= 8, 0, np.where(k_spec >= 2, 1, 2)).astype(np.int8)
    size = 110 + nbytes
    return SimpleNamespace(block_number=np.repeat(np.arange(n_blocks), per_block) + 25_168_786, e=e, s=s, e_pq=e_pq, s_pq=s.copy(), k=k,
                           fee_cap_wei=rng.lognormal(np.log(1e9), 1.0, n), size=size, size_pq=size + fp.proof_bytes + 250, group=group,
                           shape=shape, n_blocks=n_blocks, chunks=["synthetic_0_39"])


def fake_cut_points(k, work, K, rule="work_quantile"):
    o = np.argsort(k, kind="stable")
    cw = np.cumsum(np.asarray(work, float)[o])
    cw /= cw[-1]
    return np.array([k[o][np.searchsorted(cw, q)] for q in np.arange(1, K) / K])


def fake_build_classes(tx, K, rule="work_quantile"):
    cuts = fake_cut_points(tx.k, tx.e + tx.s, K, rule)
    lab = np.searchsorted(cuts, tx.k, side="right")
    nb = tx.n_blocks
    s = lambda x: np.bincount(lab, weights=x, minlength=K) / nb  # noqa: E731
    Eb, Sb, Ep, Sp = s(tx.e), s(tx.s), s(tx.e_pq), s(tx.s_pq)
    if np.any(Eb + Sb <= 0) or len(np.unique(cuts)) < K - 1:
        raise ValueError(f"K = {K}: a class holds no work")  # as block_sim.classes.build_classes
    return BM.DemandClasses(tuple(f"c{i + 1}" for i in range(K)), Eb, Sb, Ep, Sp, (Ep + Sp) / (Eb + Sb))


def fake_class_fee_caps(tx, cuts, n_groups=20):
    lab = np.searchsorted(cuts, tx.k, side="right")
    out = []
    for c in range(len(cuts) + 1):
        m = lab == c
        cap = np.sort(tx.fee_cap_wei[m])
        qs = np.quantile(cap, (np.arange(n_groups) + 0.5) / n_groups)
        out.append([(float(q), 1.0 / n_groups) for q in qs])
    return out


def fake_api(refs):
    return SimpleNamespace(load_tx=lambda fp=FrameParams(): make_tx(refs, fp), build_classes=fake_build_classes, cut_points=fake_cut_points,
                           class_fee_caps=fake_class_fee_caps)


# ---------------------------------------------------------------- closed form driver

def _scenario(**over):
    s = dict(id="t", L=1.0, eps=0.2, lam=1.0, alpha=1.0, gas_limit=200_000_000, K=3, frame_params=dict(verify_gas=5000, proof_bytes=5682, floor_rule="P1"))
    s.update(over)
    return s


@pytest.mark.parametrize("L,lam,alpha", [(1.0, 1.0, 1.0), (2.5, 0.0, 1.0), (1.5, 1.0, 0.5)])
def test_closed_form_baseline_is_k1_solve_and_pq_is_higher(refs, L, lam, alpha):
    tx = make_tx(refs)
    cs = S3B.class_set(tx, 3, "work_quantile", fake_api(refs))
    sc = _scenario(L=L, lam=lam, alpha=alpha)
    row = S3B.closed_form_scenario(sc, cs, refs, kappa_base=refs.calibration.kappa, kappa_pq=1.01, shapes=S3B.shape_stats(tx))
    # the baseline is the K = 1, k = 1 solve on today's totals
    E, S = rescale_bundles(tx.e.sum() / tx.n_blocks, tx.s.sum() / tx.n_blocks, refs)
    a = refs.anchors
    r1 = solve_elastic(np.array([E]), np.array([S]), np.ones(1), L=L, eps=0.2, lam=lam, tips=refs.tips, P0_wei=a.P0_wei, r_min=a.r_min,
                       r_max=a.r_max, kappa=refs.calibration.kappa, target=100_000_000)
    assert row["base_B_star_wei"] == pytest.approx(r1["B_star_wei"], rel=1e-6)
    assert row["base_work_included"] == pytest.approx(L * r1["work_included"], rel=1e-6)
    # every group's baseline work is included in the same proportion (k = 1 everywhere)
    for g in S3B.GROUPS:
        assert row[f"base_work_included_{g}"] == pytest.approx(row["base_work_included"], rel=1e-9)
    assert row["pq_B_star_wei"] >= row["base_B_star_wei"]
    assert row["work_share_of_base"] <= 1 + 1e-12
    # floor-bound small transactions lose the most
    assert row["work_share_of_base_floor_bound_small"] <= row["work_share_of_base_heavy"] + 1e-12
    assert row["pq_bytes_per_block"] > 0 and row["pq_cost_gwei_transfer"] > row["base_cost_gwei_transfer"]
    if lam == 0:
        assert row["pq_tip_gwei_transfer"] < refs.tips.pi(row["pq_B_star_wei"]) / 1e9


def test_class_assignment_reproduces_build_classes(refs):
    tx = make_tx(refs)
    cl = fake_build_classes(tx, 4)
    cuts = fake_cut_points(tx.k, tx.e + tx.s, 4)
    lab = S3B.assign_classes(tx, cuts, cl)
    assert np.bincount(lab, minlength=4) @ np.ones(4) == len(tx.e)
    with pytest.raises(ValueError):
        S3B.assign_classes(tx, cuts * 1.3, cl)


# ---------------------------------------------------------------- fixed-demand bound driver

def _hand_tx(refs, e_pq, caps, groups):
    """Transactions in one source block, with PQ gas chosen so that rescaled execution gas is a round number."""
    fE = refs.calibration.E_per_multiplier / refs.anchors.E0
    e_pq = np.asarray(e_pq, float) / fE
    n = len(e_pq)
    return SimpleNamespace(e=e_pq / 4, s=np.zeros(n), e_pq=e_pq, s_pq=np.zeros(n), fee_cap_wei=np.asarray(caps, float), group=np.asarray(groups, np.int8),
                           n_blocks=1)


def test_fixed_bound_hand_cases(refs):
    # two transactions of 80M PQ execution gas: together above the 100M target, so the 1 gwei one is the
    # marginal one, kept in the share theta = (100M - 80M) / 80M = 1/4; B_dagger = its cap
    tx = _hand_tx(refs, [80e6, 80e6], [1e9, 10e9], [0, 2])
    r = S3B.fixed_bound_pertx(tx, refs, L=1.0, kappa_base=1.0, kappa_pq=1.0, gas_limit=200_000_000)
    assert r["pq_B_dagger_wei"] == 1e9
    assert r["pq_work_dropped_floor_bound_small"] == pytest.approx(0.75)
    assert r["pq_work_dropped_heavy"] == pytest.approx(0.0)
    assert r["pq_work_dropped"] == pytest.approx(0.375)
    assert r["pq_exec_util_limit"] == pytest.approx(0.5)
    # baseline: a quarter of the gas, fits at the floor, nothing dropped
    assert r["base_at_floor"] and r["base_work_dropped"] == pytest.approx(0.0)
    # L = 2: the high-cap transaction alone (160M) is above target too; it is the marginal one, the other is dropped
    r = S3B.fixed_bound_pertx(tx, refs, L=2.0, kappa_base=1.0, kappa_pq=1.0, gas_limit=200_000_000)
    assert r["pq_B_dagger_wei"] == 10e9
    assert r["pq_work_dropped_floor_bound_small"] == pytest.approx(1.0)
    assert r["pq_work_dropped_heavy"] == pytest.approx(1 - 100 / 160)
    # a 300M limit (150M target) at L = 1: everything fits
    r = S3B.fixed_bound_pertx(tx, refs, L=1.0, kappa_base=1.0, kappa_pq=1.0, gas_limit=400_000_000)
    assert r["pq_at_floor"] and r["pq_work_dropped"] == pytest.approx(0.0)
    # kappa' scales execution usage; a zero cap is raised to 1 wei and counted
    tx = _hand_tx(refs, [50e6, 30e6, 40e6], [0.0, 2e9, 3e9], [0, 1, 2])
    r = S3B.fixed_bound_pertx(tx, refs, L=1.0, kappa_base=1.0, kappa_pq=1.25, gas_limit=200_000_000)
    assert r["n_caps_raised_to_1wei"] == 1
    # 1.25 x 120M = 150M > 100M, 1.25 x (30 + 40) = 87.5M <= 100M: the marginal one is the raised 1 wei cap,
    # kept in the share (100 / 1.25 - 70) / 50 = 0.2
    assert r["pq_B_dagger_wei"] == 1.0
    assert r["pq_work_dropped_floor_bound_small"] == pytest.approx(0.8)
    assert r["pq_work_dropped_mid_sized"] == pytest.approx(0.0)
    assert r["pq_exec_util_limit"] == pytest.approx(0.4)


# ---------------------------------------------------------------- end to end on a small scenario set, then the report

@pytest.fixture(scope="module")
def small_results(refs, tmp_path_factory):
    sc = copy.deepcopy(load_scenarios())
    sc["sensitivity"] = [s for s in sc["sensitivity"] if s["axis"] in ("lam", "floor_rule", "L", "K")]
    sc["k_selection_grid"]["cells"] = [c for c in sc["k_selection_grid"]["cells"] if c["L"] == 1.0 and c["eps"] in (0.2, 1.0) and c["frame_params"]["floor_rule"] in ("P1", "P2")]
    sc["run_settings"]["stationarity"]["max_blocks"] = 20_000
    kp = {fr: S3B.kappa_from_blocks(make_tx(refs, FrameParams(floor_rule=fr))) for fr in ("P1", "P2")}
    res = S3B.run_all(scenarios=sc, K_chosen=2, rule="work_quantile", kappa_pq_file=kp["P1"], refs=refs, api=fake_api(refs), log=lambda *a: None,
                      kappa_pq_by_rule={"P2": kp["P2"] + 5e-4})
    res["checks"]["t_switch"] = sc["run_settings"]["warm_blocks"]
    out = tmp_path_factory.mktemp("results")
    S3B.write_outputs(res, out)
    return res, out


def test_run_all_outputs(small_results):
    res, out = small_results
    for f in ("s3b_closed_form.csv", "s3b_fixed_bound.csv", "s3b_block_runs.csv", "s3b_checks.json"):
        assert (out / f).exists()
    cf = res["closed_form"]
    assert {"headline", "sensitivity", "grid"} <= set(cf.set)
    assert (cf.cov_blocks == 40).all() and not cf.cov_complete.any()
    assert (cf.pq_B_star_wei >= cf.base_B_star_wei).all()
    # kappa' recomputed per parameter set from its own per-block sums; the file values are a check only
    full = cf.alpha == 1.0
    assert (cf[full].kappa_pq == cf[full].kappa_pq_recomputed).all()
    ch_k = res["checks"]["kappa_pq"]["by_floor_rule"]
    assert {c["floor_rule"] for c in ch_k} == {"P1", "P2"} and all(c["passed"] for c in ch_k)
    ch = json.loads((out / "s3b_checks.json").read_text())
    assert ch["coverage"]["n_tx"] == 10_000 and not ch["coverage"]["complete"]
    assert ch["warmup_passed"]
    listed = res["block_runs"][res["block_runs"].listed]
    assert set(listed.id) == {"bm_headline_K", "bm_lam0_K", "bm_fixed_K", "bm_headline_2K", "bm_lam0_2K", "bm_fixed_2K"}
    assert not ch["agreement"]["fatal_failures"], ch["agreement"]["fatal_failures"]
    assert len(ch["k_check"]) == 2
    for rid in listed.id:
        assert (out / "s3b_paths" / f"{rid}.parquet").exists()
    assert len(res["fixed"]) == 3


def test_report_from_synthetic_results(small_results, tmp_path):
    _, out = small_results
    p = S4.build_report(out, ROOT / "inputs", tmp_path / "report")
    text = p.read_text()
    for h in ("## Data coverage", "partial-data results", "## 1. Static check", "## 2. Fixed-demand bound", "### 3.1 Headline", "### 3.2 The scenario grid",
              "### 3.4 Sensitivity", "### 3.7 Cost per transaction", "### 3.8 Bytes per block", "## 5. Limitations"):
        assert h in text, h
    assert "nan" not in text.lower().replace("finance", "")
    figs = {f.name for f in (tmp_path / "report" / "figures").glob("*.png")}
    assert {"transition.png", "tornado_base_fee.png", "grid_base_fee.png", "throughput_by_group.png", "fixed_transition.png"} <= figs
    # no hard-wrapped prose: every non-table, non-empty line is a block of its own
    for line in text.splitlines():
        assert not line.startswith(" ") or line.startswith("  -"), line


def test_kappa_file_mismatch_fails_loudly(refs):
    sc = copy.deepcopy(load_scenarios())
    sc["sensitivity"], sc["k_selection_grid"]["cells"], sc["block_model_runs"], sc["fixed_demand_bound"] = [], [], [], []
    with pytest.raises(ValueError, match="kappa"):
        S3B.run_all(scenarios=sc, K_chosen=2, rule="work_quantile", kappa_pq_file=1.5, refs=refs, api=fake_api(refs), log=lambda *a: None)


# ---------------------------------------------------------------- K escalation (PLAN.md 6.1 "raise K")

def _stub_pair(passing_from):
    calls = []

    def run_pair(K):
        calls.append(K)
        ok = K >= passing_from
        return [dict(id="bm_headline", K=K, K2=2 * K, passed=ok), dict(id="bm_lam0", K=K, K2=2 * K, passed=True)]
    return run_pair, calls


def test_escalate_K_doubles_until_the_check_passes():
    run_pair, calls = _stub_pair(48)
    r = S3B.escalate_K(24, run_pair, K_max=192, log=lambda *a: None)
    assert calls == [24, 48] and r["K_final"] == 48 and r["K_escalated"] and not r["capped"]
    assert [s["passed"] for s in r["steps"]] == [False, True]
    run_pair, calls = _stub_pair(1)
    r = S3B.escalate_K(24, run_pair, K_max=192, log=lambda *a: None)
    assert calls == [24] and r["K_final"] == 24 and not r["K_escalated"]


def test_escalate_K_caps_and_flags():
    run_pair, calls = _stub_pair(10**9)
    r = S3B.escalate_K(24, run_pair, K_max=192, log=lambda *a: None)
    assert calls == [24, 48, 96, 192] and r["K_final"] == 192 and r["capped"] and r["K_escalated"]


def test_class_set_safe_steps_down_when_classes_collapse(refs):
    tx = make_tx(refs)

    def strict_build(tx_, K, rule="work_quantile"):
        if K > 5:
            raise ValueError("a class holds no work")
        return fake_build_classes(tx_, K, rule)

    api = SimpleNamespace(**{**vars(fake_api(refs)), "build_classes": strict_build})
    cs = S3B.class_set_safe(tx, 8, "work_quantile", api, log=lambda *a: None)
    assert cs.K == 5 and cs.K_requested == 8
