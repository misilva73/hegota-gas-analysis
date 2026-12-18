"""Closed-form settled states (PLAN.md 7.5 and 7.6; INTERFACES.md Section 3).

Items are given as arrays of equal length n: a demand class, or a single transaction for the K = N
reference. For item j, E[j] and S[j] are its execution and state gas per unit of demand multiplier,
already rescaled with `block_sim.inputs.rescale_bundles`, and k[j] its cost ratio (1 for baseline or
non-adopting work).

Convention for E, S and the work weights w: E and S carry the item's weight. For classes, E[j] is the
class's gas per average source block (the bundle). For transactions, E[j] is the transaction's gas
divided by the number of source blocks N_B (times the calibration factor), so that sum_j E[j] is the
bundle of all demand. Work weights w are optional: by default w[j] = (E[j] + S[j]) / k[j], the item's
baseline gas, which is its share of today's work when k = (e' + s') / (e + s) (the definition of k in
PLAN.md Section 6). `work_included` is sum_j m_j w_j / sum_j w_j, with m_j the multiplier divided by L,
so it is 1 at P~ = P0.

Inputs may be float32 or float64; sums are accumulated in float64.
"""

from __future__ import annotations

import math

import numpy as np
from scipy.optimize import brentq

from block_sim.inputs import TipCurve

LOG_B_MAX = math.log(1e24)  # 1e15 gwei: far beyond any economically meaningful base fee
N_BINS = 8192
N_FIXED_BINS = 1 << 16


def _f64sum(x) -> float:
    return float(np.sum(x, dtype=np.float64))


CHUNK = 1 << 20  # items per chunk: keeps temporaries in cache and float32 inputs without a full float64 copy


class _Elastic:
    """Usage at base fee B for elastic demand (PLAN.md 7.5 left-hand side, divided by L). Evaluated in
    float64 over chunks of the item arrays."""

    def __init__(self, E, S, k, *, eps, lam, tips, P0_wei, r_min, r_max, kappa):
        self.E, self.S, self.k = E, S, k
        self.eps, self.lam, self.tips, self.P0, self.rmin, self.rmax, self.kappa = eps, lam, tips, P0_wei, r_min, r_max, kappa
        # lam = 1: P = k (B + pi), so m = clip(k^-eps ((B + pi)/P0)^-eps): precompute a = k^-eps once
        # (float64: 350 MB at 44M items).
        self.a = None
        if lam == 1 and eps != 0:
            self.a = np.empty(k.shape, dtype=np.float64)
            for i in range(0, k.size, CHUNK):
                self.a[i:i + CHUNK] = np.power(k[i:i + CHUNK].astype(np.float64), -eps)

    def _m_chunk(self, i: int, B: float, pi: float) -> np.ndarray:
        """Multipliers / L of items i .. i + CHUNK, float64."""
        k = self.k[i:i + CHUNK].astype(np.float64, copy=False)
        if self.eps == 0:
            return np.ones(k.shape)
        if self.a is not None:
            m = self.a[i:i + CHUNK] * ((B + pi) / self.P0) ** (-self.eps)
        else:
            P = k * (B / self.P0)
            P += (pi / self.P0) if self.lam == 0 else np.power(k, self.lam) * (pi / self.P0)
            m = np.power(P, -self.eps, out=P)
        return np.clip(m, self.rmin, self.rmax, out=m)

    def m(self, B: float, dtype=np.float64) -> np.ndarray:
        """Per-item multiplier divided by L at the settled base fee B (Bbar = B, pibar = pi(B))."""
        pi = self.tips.pi(B)
        out = np.empty(self.k.shape, dtype=dtype)
        for i in range(0, self.k.size, CHUNK):
            out[i:i + CHUNK] = self._m_chunk(i, B, pi)
        return out

    def usage(self, B: float) -> tuple[float, float]:
        """(kappa sum m E, sum m S) at settled base fee B."""
        pi = self.tips.pi(B)
        ue = us = 0.0
        for i in range(0, self.k.size, CHUNK):
            m = self._m_chunk(i, B, pi)
            ue += float(np.dot(m, self.E[i:i + CHUNK].astype(np.float64, copy=False)))
            us += float(np.dot(m, self.S[i:i + CHUNK].astype(np.float64, copy=False)))
        return self.kappa * ue, us


def _dot64(a: np.ndarray, b: np.ndarray) -> float:
    """Dot product accumulated in float64, over chunks."""
    tot = 0.0
    for i in range(0, a.size, CHUNK):
        tot += float(np.dot(a[i:i + CHUNK].astype(np.float64, copy=False), b[i:i + CHUNK].astype(np.float64, copy=False)))
    return tot


def _compress(E, S, k, n_bins: int = N_BINS):
    """Bin items on log k (E + S weighted mean k per bin) for a fast first bracket."""
    lk = np.log(k.astype(np.float64))
    lo, hi = float(lk.min()), float(lk.max())
    if hi - lo < 1e-12:
        return np.array([_f64sum(E)]), np.array([_f64sum(S)]), np.array([float(np.exp(lo))])
    idx = np.minimum(((lk - lo) * (n_bins / (hi - lo))).astype(np.int64), n_bins - 1)
    Eb = np.bincount(idx, weights=E, minlength=n_bins)
    Sb = np.bincount(idx, weights=S, minlength=n_bins)
    g = E.astype(np.float64) + S
    Lk = np.bincount(idx, weights=g * lk, minlength=n_bins)
    Gb = np.bincount(idx, weights=g, minlength=n_bins)
    keep = Gb > 0
    return Eb[keep], Sb[keep], np.exp(Lk[keep] / Gb[keep])


def solve_elastic(E, S, k, *, L: float, eps: float, lam: float, tips: TipCurve, P0_wei: float, r_min: float, r_max: float, kappa: float,
                  target: float, w=None, floor_wei: float = 1.0, xtol: float = 1e-9, return_m: bool = True) -> dict:
    """Settled base fee B* of the elastic model (PLAN.md 7.5):

        L max(kappa sum_j m_j(B*) E_j, sum_j m_j(B*) S_j) = target,
        m_j(B) = clamp(((k_j B + k_j^lam pi(B)) / P0)^-eps, r_min, r_max).

    Usage falls with B (pi(B) is increasing), so B* is found by bisection on log B (a coarse solve on items
    binned by log k, then Brent's method on the full arrays). If usage at the floor is already at or below
    the target, the base fee settles at the floor (`at_floor`; B_star_wei = floor_wei, although the integer
    EIP-1559 rule leaves a block-model run stuck at some tens of wei, see demand_anchors.json). If usage is
    still above the target at B = 1e24 wei (demand clamped at r_min still exceeds the target, or eps = 0),
    there is no settled state: `diverged` is True and B_star_wei is inf.

    Returns B_star_wei, at_floor, diverged, m (per item, multiplier / L), exec_usage (kappa-weighted, gas),
    exec_gas (without kappa), state_usage, binding ("exec"/"state"), work_included, n_eval.
    """
    E, S, k = np.asarray(E), np.asarray(S), np.asarray(k)
    if not (E.shape == S.shape == k.shape and E.ndim == 1):
        raise ValueError("E, S, k must be 1-d arrays of equal length")
    full = _Elastic(E, S, k, eps=eps, lam=lam, tips=tips, P0_wei=P0_wei, r_min=r_min, r_max=r_max, kappa=kappa)
    T = target / L
    n_eval = [0]

    def g_full(logB):
        n_eval[0] += 1
        ue, us = full.usage(math.exp(logB))
        return max(ue, us) / T - 1.0

    lo, hi = math.log(floor_wei), LOG_B_MAX
    # Large inputs: a coarse copy binned on log k (N_BINS items) answers the floor / divergence questions
    # and gives a starting point; the full arrays are evaluated only near the root (and near a boundary).
    big = E.size > 4 * N_BINS
    if big:
        Ec, Sc, kc = _compress(E, S, k)
        comp = _Elastic(Ec, Sc, kc, eps=eps, lam=lam, tips=tips, P0_wei=P0_wei, r_min=r_min, r_max=r_max, kappa=kappa)
        g_probe = lambda x: max(*comp.usage(math.exp(x))) / T - 1.0  # noqa: E731
    else:
        g_probe = g_full

    def g_check(x):
        g = g_probe(x)
        return g_full(x) if big and abs(g) < 1e-2 else g

    at_floor = diverged = False
    if g_check(lo) <= 0:
        B, at_floor = floor_wei, True
    elif g_check(hi) > 0:
        B, diverged = math.inf, True
    else:
        if big:
            x0 = brentq(g_probe, lo, hi, xtol=1e-12, rtol=1e-12)
            d = 1e-3
            while True:  # bracket the root on the full arrays around the coarse root
                a, b = max(lo, x0 - d), min(hi, x0 + d)
                if (a == lo or g_full(a) > 0) and (b == hi or g_full(b) <= 0):
                    lo, hi = a, b
                    break
                d *= 8
        x = brentq(g_full, lo, hi, xtol=xtol)  # xtol in log B: relative precision of B*
        B = math.exp(x)
    m = full.m(B if math.isfinite(B) else math.exp(LOG_B_MAX), dtype=E.dtype if E.dtype == np.float32 else np.float64)
    ue, us = full.kappa * _dot64(m, E), _dot64(m, S)
    if w is None:
        w = (E.astype(np.float64) + S) / k
    w = np.asarray(w)
    out = dict(B_star_wei=B, at_floor=at_floor, diverged=diverged, exec_usage=L * ue, exec_gas=L * ue / kappa, state_usage=L * us,
               binding="exec" if ue >= us else "state", work_included=_dot64(m, w) / _f64sum(w), n_eval=n_eval[0])
    if return_m:
        out["m"] = m
    return out


def solve_fixed(E, S, fee_cap_wei, *, L: float, kappa: float, target: float, w=None, k=None, floor_wei: float = 1.0) -> dict:
    """Fixed-demand bound (PLAN.md 7.6): eps = 0, each item keeps its own absolute fee cap and is dropped
    once the base fee exceeds it. With G(B) the items whose cap is at least B,

        L max(kappa sum_{cap_j >= B} E_j, sum_{cap_j >= B} S_j) = target.

    Usage is a step function of B, so B_dagger is the cap of the marginal item (or tie group of equal caps):
    all items with a higher cap are kept, those with a lower cap are dropped, and the marginal group is kept
    in the share theta that puts usage exactly at the target (in a block-model run the base fee hovers at that
    cap and drops just enough arrivals). If everything fits at the floor, B_dagger = floor_wei (at_floor).

    Exact without a full argsort of the caps (which takes 5-8 s at 44M items): the caps are binned on log cap,
    suffix sums over bins find the marginal bin, and only that bin's items are sorted for the suffix
    cumulative sums that locate the marginal cap and its tie group.

    Returns B_dagger_wei, at_floor, keep (per item share kept, 0..1, in the input order), work_kept (share of
    work kept; w defaults to (E + S) / k if k is given, else E + S), exec_usage (kappa-weighted), state_usage,
    binding, theta.
    """
    E, S, cap = np.asarray(E), np.asarray(S), np.asarray(fee_cap_wei)
    if not (E.shape == S.shape == cap.shape and E.ndim == 1):
        raise ValueError("E, S, fee_cap_wei must be 1-d arrays of equal length")
    if np.any(cap <= 0):
        raise ValueError("fee caps must be positive")
    T = target / L
    totE, totS = _f64sum(E), _f64sum(S)
    if w is None:
        w = (E.astype(np.float64) + S) if k is None else (E.astype(np.float64) + S) / np.asarray(k)
    w = np.asarray(w)
    if max(kappa * totE, totS) <= T:
        keep = np.ones(E.shape, dtype=np.float32)
        return dict(B_dagger_wei=floor_wei, at_floor=True, keep=keep, work_kept=1.0, exec_usage=L * kappa * totE, state_usage=L * totS,
                    binding="exec" if kappa * totE >= totS else "state", theta=1.0)
    # pass 1: bins on log cap (equal caps share a bin), suffix sums over bins
    lc = np.log(cap.astype(np.float64))
    lo, hi = float(lc.min()), float(lc.max())
    nb = N_FIXED_BINS if hi > lo else 1
    idx = np.minimum(((lc - lo) * (nb / (hi - lo) if hi > lo else 0.0)).astype(np.int64), nb - 1)
    del lc
    bE = np.bincount(idx, weights=E, minlength=nb)
    bS = np.bincount(idx, weights=S, minlength=nb)
    sufE = np.concatenate([np.cumsum(bE[::-1])[::-1], [0.0]])
    sufS = np.concatenate([np.cumsum(bS[::-1])[::-1], [0.0]])
    b_star = int(np.argmax(np.maximum(kappa * sufE, sufS) <= T))  # first bin suffix at or below target (exists: sufE[nb] = 0)
    mb = b_star - 1  # marginal bin (b_star >= 1 because everything together is above target)
    AE0, AS0 = sufE[b_star], sufS[b_star]
    # pass 2: sort the marginal bin only
    sel = np.nonzero(idx == mb)[0]
    del idx
    o = sel[np.argsort(cap[sel], kind="stable")]
    cs = cap[o]
    sE = np.concatenate([np.cumsum(E[o][::-1], dtype=np.float64)[::-1], [0.0]]) + AE0
    sS = np.concatenate([np.cumsum(S[o][::-1], dtype=np.float64)[::-1], [0.0]]) + AS0
    i_star = max(1, int(np.argmax(np.maximum(kappa * sE, sS) <= T)))  # first position at or below target within the bin
    c = cs[i_star - 1]  # the marginal cap: i_star >= 1 because the whole bin plus above is over target
    j0 = int(np.searchsorted(cs, c, side="left"))
    j1 = int(np.searchsorted(cs, c, side="right"))
    AE, AS = sE[j1], sS[j1]
    GE, GS = sE[j0] - AE, sS[j0] - AS
    th = [1.0]
    if GE > 0:
        th.append((T / kappa - AE) / GE)
    if GS > 0:
        th.append((T - AS) / GS)
    theta = float(min(1.0, max(0.0, min(th))))
    keep = np.where(cap > c, np.float32(1.0), np.where(cap == c, np.float32(theta), np.float32(0.0))).astype(np.float32)
    ue, us = kappa * (AE + theta * GE), AS + theta * GS
    return dict(B_dagger_wei=float(c), at_floor=False, keep=keep, work_kept=_dot64(keep, w) / _f64sum(w), exec_usage=L * ue,
                state_usage=L * us, binding="exec" if ue >= us else "state", theta=theta)
