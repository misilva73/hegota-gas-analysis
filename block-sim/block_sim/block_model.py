"""Deterministic aggregate block model with demand classes (PLAN.md Section 7).

Port of the EIP-8483 spam analysis's block model (eip-8483-spam-analysis at e18da5a, eip8483/block_model.py,
MODEL.md Section 5) with the attacker removed and demand split into classes. One block per step, aggregate
quantities only. With K = 1, k = 1 and no switch it is the pinned model without the attacker
(tests/test_block_model.py checks this block by block against a vendored copy in tests/reference/).

Mapping to PLAN.md 7.2 (all in `BlockModel._block`):

1. Price signal: P~_c = k_c Bbar + k_c^lambda pibar, with separate EMAs Bbar, pibar (`DemandParams.multipliers`).
   The pinned model keeps one EMA of B + pi; with k = 1 the sum of the two EMAs is the same signal (linearity).
2. New work: m_c = L clamp((P~_c / P0)^-eps, r_min, r_max), in units of the demand multiplier. One unit of
   multiplier for item j is the gas bundle (E_j, S_j) and w_j units of work (an average source block's work = 1).
3. Fee caps: relative mode (elastic runs) adds one queue bucket per fee-cap group with threshold h B_t, as the
   pinned model; absolute mode (fixed-demand bound, PLAN.md 7.6) holds work per (item, cap group) with caps in
   wei, and drops (not delays) the work whose cap is below the base fee.
4. Packing up to G in each dimension: lambda = 1 (or all k equal) proportional across everything eligible;
   lambda = 0 by tip per gas, groups of equal k in increasing k, each group proportional within itself.
   Queues hold work in multiplier units by item; gas = units x the item's current bundle, so the switch at
   t0 reprices queued work automatically.
5. Base fee: integer EIP-1559 on U = max(kappa E, S) (written E + (kappa - 1) E as in the pinned model),
   floor 1 wei, denominator 8, target = gas limit / 2. The gas limit ramps from the calibration's
   60M start by floor(G_t / 1024) per block up to the configured limit, as the pinned warm-up does.
6. EMAs: Bbar <- a B_t + (1 - a) Bbar, pibar <- a pi(B_t) + (1 - a) pibar, a = 2 / (H + 1); pi keeps its
   previous value in a block that includes nothing (as the pinned model's tip_prev).

Adoption alpha: each class is split into an adopting item (share alpha, PQ bundle and k_c after the switch)
and a non-adopting item (share 1 - alpha, baseline bundle, k = 1 throughout); see `build_items`.
Before the switch every item uses its baseline bundle and k = 1.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from block_sim.inputs import References, TipCurve, rescale_bundles

G_DEFAULT = 200_000_000
D_B = 8
ELASTICITY = 2  # target = gas limit // 2
B_DIVERGED_WEI = 10**30  # stop a run whose base fee runs away (demand above target even at r_min)


def next_base_fee(B: int, U: int, floor: int = 1, target: int = G_DEFAULT // 2) -> int:
    """EIP-1559 integer rule (identical to the pinned model's)."""
    if U > target:
        return B + max(1, B * (U - target) // (target * D_B))
    return max(floor, B - B * (target - U) // (target * D_B))


# ---------------------------------------------------------------- demand items

@dataclass(frozen=True)
class DemandClasses:
    """K demand classes, bundles per unit of multiplier in trace units (before calibration rescaling).

    E_base[c], S_base[c]: class c's execution and state gas per average source block today (they sum to the
    anchors E0, S0 over classes). E_pq, S_pq: the same work as frame transactions. k[c]: the class's
    work-weighted cost ratio. w[c]: class c's share of today's work (sums to 1); by default its share of
    baseline gas E_base + S_base.
    """

    names: tuple
    E_base: np.ndarray
    S_base: np.ndarray
    E_pq: np.ndarray
    S_pq: np.ndarray
    k: np.ndarray
    w: np.ndarray | None = None

    def __post_init__(self):
        for f in ("E_base", "S_base", "E_pq", "S_pq", "k"):
            object.__setattr__(self, f, np.atleast_1d(np.asarray(getattr(self, f), dtype=np.float64)))
        if self.w is None:
            g = self.E_base + self.S_base
            object.__setattr__(self, "w", g / g.sum())
        else:
            object.__setattr__(self, "w", np.atleast_1d(np.asarray(self.w, dtype=np.float64)))
        n = len(self.names)
        if any(len(getattr(self, f)) != n for f in ("E_base", "S_base", "E_pq", "S_pq", "k", "w")):
            raise ValueError("all class arrays must have one entry per name")

    @classmethod
    def single_baseline(cls, refs: References) -> "DemandClasses":
        """K = 1 with today's anchors and k = 1 (the spam model's demand)."""
        a = refs.anchors
        return cls(("all",), [a.E0], [a.S0], [a.E0], [a.S0], [1.0])


@dataclass(frozen=True)
class Items:
    """Demand items: classes split by adoption, bundles already rescaled to simulator units."""

    cls: np.ndarray  # class index of each item
    adopting: np.ndarray  # bool
    E_pre: np.ndarray
    S_pre: np.ndarray
    E_post: np.ndarray
    S_post: np.ndarray
    k_post: np.ndarray
    w: np.ndarray  # work per unit multiplier (units of an average source block's work)
    class_names: tuple

    @property
    def n(self) -> int:
        return len(self.cls)


def build_items(classes: DemandClasses, refs: References, alpha: float = 1.0) -> Items:
    """Split each class into an adopting part (share alpha) and a non-adopting part (1 - alpha), drop empty
    parts, and rescale all bundles with `rescale_bundles`."""
    if not 0 <= alpha <= 1:
        raise ValueError("alpha must be in [0, 1]")
    Eb, Sb = rescale_bundles(classes.E_base, classes.S_base, refs)
    Ep, Sp = rescale_bundles(classes.E_pq, classes.S_pq, refs)
    rows = []
    for c in range(len(classes.names)):
        if alpha > 0:
            rows.append((c, True, alpha * Eb[c], alpha * Sb[c], alpha * Ep[c], alpha * Sp[c], classes.k[c], alpha * classes.w[c]))
        if alpha < 1:
            b = 1 - alpha
            rows.append((c, False, b * Eb[c], b * Sb[c], b * Eb[c], b * Sb[c], 1.0, b * classes.w[c]))
    cols = list(zip(*rows))
    return Items(np.array(cols[0], int), np.array(cols[1], bool), *(np.array(x, float) for x in cols[2:]), class_names=tuple(classes.names))


# ---------------------------------------------------------------- parameters

@dataclass(frozen=True)
class DemandParams:
    """Demand and fee-market parameters of one run.

    fee caps: `headroom` ((h, weight), ...) gives relative caps h x arrival base fee (elastic runs). Set
    `abs_caps` to a per-class tuple of ((cap_wei, weight), ...) for the fixed-demand bound: absolute caps,
    work dropped once the base fee exceeds its cap. Weights of each class must sum to 1.
    """

    L: float
    eps: float
    lam: float
    P0_wei: float
    r_min: float
    r_max: float
    H: int
    tips: TipCurve
    kappa_pre: float
    kappa_post: float
    headroom: tuple = ()
    abs_caps: tuple | None = None
    gas_limit: int = G_DEFAULT
    floor: int = 1

    @property
    def alpha_ema(self) -> float:
        return 2.0 / (self.H + 1)

    def multipliers(self, k: np.ndarray, Bbar: float, pibar: float) -> np.ndarray:
        """m_c = L clamp((P~_c/P0)^-eps, r_min, r_max), P~_c = k_c Bbar + k_c^lam pibar (PLAN.md 7.2 steps 1-2)."""
        if self.eps == 0:
            return np.full(k.shape, float(self.L))
        P = k * Bbar + k**self.lam * pibar
        with np.errstate(divide="ignore"):
            m = self.L * np.minimum(np.maximum((P / self.P0_wei) ** (-self.eps), self.r_min), self.r_max)
        return np.where(P > 0, m, float(self.L))

    def multiplier_scalar(self, Pbar: float) -> float:
        """Pinned form for k = 1 (used when every item has k = 1, so the reduction is bit-for-bit)."""
        if self.eps == 0 or Pbar <= 0:
            return self.L
        return self.L * min(max((Pbar / self.P0_wei) ** (-self.eps), self.r_min), self.r_max)


def demand_params(refs: References, *, L: float, eps: float, lam: float = 1.0, kappa_post: float | None = None,
                  gas_limit: int = G_DEFAULT, abs_caps: tuple | None = None) -> DemandParams:
    cal, anc = refs.calibration, refs.anchors
    return DemandParams(L=L, eps=eps, lam=lam, P0_wei=anc.P0_wei, r_min=anc.r_min, r_max=anc.r_max, H=cal.H_blocks, tips=refs.tips,
                        kappa_pre=cal.kappa, kappa_post=cal.kappa if kappa_post is None else kappa_post, headroom=cal.headroom,
                        abs_caps=abs_caps, gas_limit=gas_limit)


# ---------------------------------------------------------------- the model

@dataclass
class State:
    t: int
    B: int
    Bbar: float
    pibar: float
    tip_prev: float
    gas_limit: int
    switched: bool = False
    # relative mode: buckets (threshold_B, multiplier units per item); absolute mode: Q[item, cap group]
    thr: np.ndarray = field(default_factory=lambda: np.zeros(0))
    Q: np.ndarray = field(default_factory=lambda: np.zeros((0, 0)))


def _take(E: float, S: float, RE: float, RS: float) -> float:
    """Share of (E, S) that fits in the remaining budgets (RE, RS): the pinned model's take()."""
    f = min(1.0, RE / E if E > 0 else 1.0, RS / S if S > 0 else 1.0)
    return max(0.0, f)


class BlockModel:
    """Aggregate block model. Call `step()` per block or `run(n)`; records are in `frame()`."""

    def __init__(self, dp: DemandParams, items: Items, state: State, t_switch: int | None = None):
        self.dp, self.it, self.s, self.t_switch = dp, items, state, t_switch
        n = items.n
        self.absolute = dp.abs_caps is not None
        if self.absolute:
            ng = max(len(c) for c in dp.abs_caps)
            if len(dp.abs_caps) != len(items.class_names):
                raise ValueError("abs_caps needs one list of (cap_wei, weight) per class")
            self.caps = np.full((n, ng), np.inf)
            self.cap_w = np.zeros((n, ng))
            for j in range(n):
                cg = dp.abs_caps[items.cls[j]]
                self.caps[j, :len(cg)] = [c for c, _ in cg]
                self.cap_w[j, :len(cg)] = [w for _, w in cg]
            if not np.allclose(self.cap_w.sum(1), 1):
                raise ValueError("cap weights of each class must sum to 1")
            if state.Q.shape != (n, ng):
                state.Q = np.zeros((n, ng))
        else:
            self.h = np.array([h for h, _ in dp.headroom], float)
            self.hw = np.array([w for _, w in dp.headroom], float)
            if state.Q.shape[1:] != (n,):
                state.Q, state.thr = np.zeros((0, n)), np.zeros(0)
        self._rec: dict[str, list] = {k: [] for k in ("t", "B", "Bbar", "pibar", "gas_limit", "E", "S", "U", "switched")}
        self._rec_items: dict[str, list] = {k: [] for k in ("m", "arrived", "included", "queued", "eligible", "dropped", "E_inc")}

    # current regime
    def bundles(self):
        it = self.it
        if self.s.switched:
            return it.E_post, it.S_post, it.k_post
        return it.E_pre, it.S_pre, np.ones(it.n)

    @property
    def kappa(self) -> float:
        return self.dp.kappa_post if self.s.switched else self.dp.kappa_pre

    def _block(self) -> None:
        dp, s = self.dp, self.s
        if self.t_switch is not None and s.t >= self.t_switch and not s.switched:
            s.switched = True  # PLAN.md 7.3: new and queued work repriced at once
        E_j, S_j, k_j = self.bundles()
        B, Gl = s.B, s.gas_limit
        # steps 1-2: price signal and new work
        if np.all(k_j == 1.0):
            m = np.full(self.it.n, dp.multiplier_scalar(s.Bbar + s.pibar))
        else:
            m = dp.multipliers(k_j, s.Bbar, s.pibar)
        # step 3: fee caps; eligible multiplier units per item
        dropped = np.zeros(self.it.n)
        if self.absolute:
            s.Q += m[:, None] * self.cap_w
            out = self.caps < B
            dropped = np.where(out, s.Q, 0.0).sum(1)
            s.Q[out] = 0.0
            qe = s.Q.sum(1)
        else:
            new_thr = self.h * B
            s.thr = np.concatenate([s.thr, new_thr])
            s.Q = np.concatenate([s.Q, self.hw[:, None] * m[None, :]])
            elig = s.thr >= B
            qe = s.Q[elig].sum(0)
        eE, eS = qe * E_j, qe * S_j
        # step 4: packing
        f = np.ones(self.it.n)
        if dp.lam == 1 or np.all(k_j == k_j[0]):
            f[:] = _take(float(eE.sum()), float(eS.sum()), float(Gl), float(Gl))
            ordE, ordS = f[0] * float(eE.sum()), f[0] * float(eS.sum())
        else:
            RE, RS = float(Gl), float(Gl)
            for kv in np.unique(k_j):  # increasing k = decreasing tip per gas (pi / k)
                g = k_j == kv
                gE, gS = float(eE[g].sum()), float(eS[g].sum())
                fg = _take(gE, gS, RE, RS)
                f[g] = fg
                RE, RS = RE - fg * gE, RS - fg * gS
            ordE, ordS = float((f * eE).sum()), float((f * eS).sum())
        inc = f * qe
        # step 5: base fee
        U = int(round(max(ordE + (self.kappa - 1.0) * ordE, ordS)))
        B_next = next_base_fee(B, U, dp.floor, Gl // ELASTICITY)
        # queue update
        if self.absolute:
            s.Q *= (1.0 - f)[:, None]
            queued = s.Q.sum(1)
            elig_next = queued
        else:
            s.Q[elig] *= (1.0 - f)[None, :]
            gasE, gasS = s.Q @ E_j, s.Q @ S_j
            keep = (gasE > 1e-3) | (gasS > 1e-3)
            if not keep.all():
                s.Q, s.thr = s.Q[keep], s.thr[keep]
            queued = s.Q.sum(0)
            elig_next = s.Q[s.thr >= B_next].sum(0)
        # step 6: price signal
        a = dp.alpha_ema
        pi = dp.tips.pi(B) if ordE + ordS > 0 else s.tip_prev
        s.tip_prev = pi
        s.Bbar = a * B + (1 - a) * s.Bbar
        s.pibar = a * pi + (1 - a) * s.pibar
        # records
        r = self._rec
        for k, v in (("t", s.t), ("B", B), ("Bbar", s.Bbar), ("pibar", s.pibar), ("gas_limit", Gl), ("E", ordE), ("S", ordS),
                     ("U", U), ("switched", s.switched)):
            r[k].append(v)
        ri = self._rec_items
        for k, v in (("m", m), ("arrived", m), ("included", inc), ("queued", queued), ("eligible", elig_next), ("dropped", dropped),
                     ("E_inc", inc * E_j)):
            ri[k].append(v)
        s.B = B_next
        if Gl < dp.gas_limit:
            s.gas_limit = min(Gl + Gl // 1024, dp.gas_limit)
        s.t += 1

    def step(self) -> None:
        self._block()

    def run(self, n: int) -> "BlockModel":
        for _ in range(n):
            self._block()
            if self.s.B > B_DIVERGED_WEI:
                break
        return self

    # ------------------------------------------------------------ records

    def frame(self) -> pd.DataFrame:
        """Per-block records: B, E, S, U, and per class the work (units of an average source block's work)
        arrived, included, queued (all queued work), eligible (queued work eligible at the next block's base
        fee) and dropped (absolute caps), plus the multiplier m and included execution gas E_inc."""
        df = pd.DataFrame(self._rec)
        it = self.it
        K = len(it.class_names)
        M = np.zeros((it.n, K))
        M[np.arange(it.n), it.cls] = 1.0
        for k, v in self._rec_items.items():
            A = np.asarray(v) if v else np.zeros((0, it.n))
            if k == "m":  # multiplier per class: work-weighted mean over the class's items
                cw = M * it.w[:, None]
                per = A @ cw / cw.sum(0)
            elif k == "E_inc":
                per = A @ M
            else:
                per = (A * it.w[None, :]) @ M
            for c, name in enumerate(it.class_names):
                df[f"{k}_{name}"] = per[:, c]
            if k != "m":
                df[k] = per.sum(1)
        return df


def start_state(refs: References, B_start: int | None = None, gas_limit_start: int | None = None) -> State:
    """The simulator's start (as the pinned warm_up): empty queue, price signal at P0 split into base fee
    P0 - tip_ref and tip tip_ref, base fee and gas limit from the calibration file."""
    cal, anc = refs.calibration, refs.anchors
    tip = cal.reference_tip_wei
    return State(t=0, B=int(cal.starting_base_fee_wei if B_start is None else B_start), Bbar=anc.P0_wei - tip, pibar=tip, tip_prev=tip,
                 gas_limit=int(cal.gas_limit_start if gas_limit_start is None else gas_limit_start))


def warm_up(dp: DemandParams, items: Items, refs: References, blocks: int = 7200, t_switch: int | None = None) -> BlockModel:
    """Baseline from the simulator's start for `blocks` blocks (PLAN.md 7.3)."""
    return BlockModel(dp, items, start_state(refs), t_switch).run(blocks)


def settled_stats(df: pd.DataFrame, first: int = 3000, last: int = 7199, G: int = G_DEFAULT) -> dict:
    """As the pinned settled_stats: medians over blocks first..last."""
    s = df[(df.t >= first) & (df.t <= last)]
    return dict(B0_gwei=float(s.B.median()) / 1e9, util_binding=float(s.U.median()) / G, util_exec=float(s.E.median()) / G,
                util_state=float(s.S.median()) / G)


# ---------------------------------------------------------------- stationarity and transition metrics

def is_stationary(B: np.ndarray, window: int = 1000, rtol: float = 0.01) -> bool:
    """Mean base fee over the last `window` blocks within rtol of the mean over the `window` before."""
    if len(B) < 2 * window:
        return False
    a, b = float(np.mean(B[-2 * window:-window])), float(np.mean(B[-window:]))
    return abs(b - a) <= rtol * a


def run_until_stationary(bm: BlockModel, *, min_blocks: int = 2000, max_blocks: int = 50_000, window: int = 1000, rtol: float = 0.01,
                         check_every: int = 100) -> dict:
    """Step until the base fee is stationary over the blocks run here (from bm's current t), or max_blocks.
    Returns dict(blocks, stationary, diverged)."""
    B: list[int] = []
    i = 0
    while i < max_blocks:
        bm.step()
        B.append(bm._rec["B"][-1])
        i += 1
        if bm.s.B > B_DIVERGED_WEI:
            return dict(blocks=i, stationary=False, diverged=True)
        if i >= max(min_blocks, 2 * window) and i % check_every == 0 and is_stationary(np.asarray(B, float), window, rtol):
            return dict(blocks=i, stationary=True, diverged=False)
    return dict(blocks=i, stationary=False, diverged=False)


def run_switch(dp: DemandParams, items: Items, refs: References, *, warm_blocks: int = 7200, **kw) -> tuple[BlockModel, dict]:
    """Warm up the baseline for warm_blocks blocks, switch at t0 = warm_blocks, run until stationary."""
    bm = BlockModel(dp, items, start_state(refs), t_switch=warm_blocks).run(warm_blocks)
    info = run_until_stationary(bm, **kw)
    info["t0"] = warm_blocks
    return bm, info


def transition_metrics(df: pd.DataFrame, t0: int, *, settle_window: int = 1000, pre_window: int = 1000, frac: float = 0.9) -> dict:
    """Transition after a switch at block t0.

    B_old: mean base fee over the pre_window blocks before t0. B_new: mean over the last settle_window blocks.
    blocks_to_90: blocks after t0 until the base fee first covers `frac` of the move B_old -> B_new (in linear
    terms; for a rise of several orders of magnitude this is B >= ~0.9 B_new). overshoot: for a rise,
    max B after t0 / B_new - 1; for a fall, 1 - min B after t0 / B_new (0 if none). peak_backlog: the largest
    queued work after t0 (units of an average source block's work), and the largest eligible queued work.
    """
    B = df.B.to_numpy(float)
    t = df.t.to_numpy()
    pre, post = B[(t < t0) & (t >= t0 - pre_window)], B[t >= t0]
    B_old, B_new = float(pre.mean()), float(B[-settle_window:].mean())
    move = B_new - B_old
    if move == 0:
        n90 = 0
    else:
        hit = np.nonzero((post - B_old) / move >= frac)[0]
        n90 = int(hit[0]) if hit.size else None
    if move >= 0:
        over = max(0.0, float(post.max()) / B_new - 1)
    else:
        over = max(0.0, 1 - float(post.min()) / B_new)
    q = df.queued.to_numpy()[t >= t0]
    qe = df.eligible.to_numpy()[t >= t0]
    return dict(B_old_wei=B_old, B_new_wei=B_new, ratio=B_new / B_old, blocks_to_90=n90, overshoot=over,
                peak_backlog_work=float(q.max()), peak_backlog_block=int(np.argmax(q)), peak_eligible_backlog_work=float(qe.max()),
                stranded_work_end=float(q[-1] - qe[-1]))


def settled_values(df: pd.DataFrame, window: int = 1000, G: int | None = None) -> dict:
    """Means over the last `window` blocks: base fee, gas, utilisation of the target (G/2) and limit, work included."""
    s = df.iloc[-window:]
    Gl = int(s.gas_limit.iloc[-1]) if G is None else G
    return dict(B_wei=float(s.B.mean()), E=float(s.E.mean()), S=float(s.S.mean()), U=float(s.U.mean()), util_exec_limit=float(s.E.mean()) / Gl,
                util_state_limit=float(s.S.mean()) / Gl, usage_over_target=float(s.U.mean()) / (Gl // ELASTICITY),
                work_included=float(s.included.mean()), work_arrived=float(s.arrived.mean()),
                share_blocks_above_target=float((s.U > Gl // ELASTICITY).mean()))
