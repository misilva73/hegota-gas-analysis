"""Closed-form solvers (PLAN.md 7.5 and 7.6): the equation holds at the solution, the floor and divergent
regimes, the classed solution converging to the per-item reference, and solve_fixed on hand cases."""

import numpy as np
import pytest

from block_sim.equilibrium import solve_elastic, solve_fixed
from block_sim.inputs import load_references

T = 100_000_000


@pytest.fixture(scope="module")
def refs():
    return load_references()


def _kw(refs, **over):
    a = refs.anchors
    kw = dict(L=1.0, eps=0.2, lam=1.0, tips=refs.tips, P0_wei=a.P0_wei, r_min=a.r_min, r_max=a.r_max, kappa=1.0, target=T)
    kw.update(over)
    return kw


def _usage(refs, E, S, k, B, kw):
    pi = refs.tips.pi(B)
    P = k * B + k ** kw["lam"] * pi
    m = np.clip((P / kw["P0_wei"]) ** (-kw["eps"]), kw["r_min"], kw["r_max"])
    return kw["L"] * max(kw["kappa"] * float(m @ E), float(m @ S)), m


@pytest.mark.parametrize("lam", [1.0, 0.0, 0.5])
@pytest.mark.parametrize("eps", [0.1, 0.2, 1.0])
def test_elastic_solution_satisfies_equation(refs, lam, eps):
    E = np.array([60e6, 50e6, 90e6]); S = np.array([12e6, 8e6, 5e6]); k = np.array([1.0, 3.0, 15.0])
    kw = _kw(refs, lam=lam, eps=eps, kappa=1.02, L=1.5)
    r = solve_elastic(E, S, k, **kw)
    assert not r["at_floor"] and not r["diverged"]
    U, m = _usage(refs, E, S, k, r["B_star_wei"], kw)
    assert U == pytest.approx(T, rel=1e-8)
    np.testing.assert_allclose(r["m"], m, rtol=1e-12)
    assert r["binding"] == "exec"
    w = (E + S) / k
    assert r["work_included"] == pytest.approx(float(m @ w / w.sum()))


def test_elastic_hand_case_single_class(refs):
    """One class, lam = 1, no clamp: m = (k (B + pi) / P0)^-eps, so B* + pi(B*) = P0 / k (T / (L kappa E))^(1/eps)."""
    E, S, k = np.array([150e6]), np.array([25e6]), np.array([4.0])
    kw = _kw(refs)
    r = solve_elastic(E, S, k, **kw)
    X = refs.anchors.P0_wei / 4.0 * (T / 150e6) ** (-1 / 0.2)
    assert r["B_star_wei"] + refs.tips.pi(r["B_star_wei"]) == pytest.approx(X, rel=1e-8)


def test_elastic_floor_and_divergent_regimes(refs):
    # baseline today: 37M exec per unit multiplier at L = 1 stays under the target even at the floor
    r = solve_elastic(np.array([37.3e6]), np.array([25.2e6]), np.array([1.0]), **_kw(refs, kappa=1.058))
    assert r["at_floor"] and r["B_star_wei"] == 1.0 and r["exec_usage"] < T
    # fixed demand above the target: no settled state
    r = solve_elastic(np.array([150e6]), np.array([25e6]), np.array([4.0]), **_kw(refs, eps=0.0))
    assert r["diverged"] and r["B_star_wei"] == np.inf
    # clamped at r_min and still above target: no settled state
    r = solve_elastic(np.array([150e6]), np.array([25e6]), np.array([4.0]), **_kw(refs, L=20.0, eps=0.1))
    assert r["diverged"]


def test_elastic_very_high_base_fee(refs):
    """PQ demand far above target at low elasticity: B* far above the tip curve's range (1e13 wei) is found."""
    r = solve_elastic(np.array([400e6]), np.array([25e6]), np.array([10.0]), **_kw(refs, eps=0.1, L=2.5))
    assert r["B_star_wei"] > 1e13 and not r["diverged"]
    assert max(r["exec_usage"], r["state_usage"]) == pytest.approx(T, rel=1e-8)


def _items(n=100_000, seed=1):
    rng = np.random.default_rng(seed)
    k = 1 + np.exp(rng.normal(1.6, 1.0, n))  # lognormal cost ratios, 1 .. hundreds
    base = rng.lognormal(0, 1.2, n)
    base *= 62.6e6 / base.sum()  # baseline gas per unit multiplier, about E0 + S0
    S = base * rng.uniform(0.2, 0.6, n)
    E_base = base - S
    E = k * base - S  # (E' + S') / (E + S) = k, S' = S
    return E, S, k, E_base


def _classes(E, S, k, E_base, K, rule="quantile"):
    """Work-weighted quantiles (or equal log k) of k; class k = gas-weighted (E'+S')/(E+S)."""
    w = E_base + S
    o = np.argsort(k)
    if rule == "quantile":
        cw = np.cumsum(w[o]) / w.sum()
        lab = np.empty(k.size, int)
        lab[o] = np.minimum((cw * K).astype(int), K - 1)
    else:
        lk = np.log(k)
        lab = np.minimum(((lk - lk.min()) / (np.ptp(lk) + 1e-12) * K).astype(int), K - 1)
    Ec = np.bincount(lab, E, K); Sc = np.bincount(lab, S, K); Wc = np.bincount(lab, w, K)
    keep = Wc > 0
    return Ec[keep], Sc[keep], ((Ec + Sc) / Wc)[keep], Wc[keep]


@pytest.mark.parametrize("eps,lam", [(0.2, 1.0), (1.0, 1.0), (0.2, 0.0), (1.0, 0.0)])
def test_classes_converge_to_per_item_reference(refs, eps, lam):
    E, S, k, Eb = _items()
    kw = _kw(refs, eps=eps, lam=lam, L=1.0, kappa=1.01)
    ref = solve_elastic(E, S, k, **kw)
    assert not ref["at_floor"] and not ref["diverged"]
    errs = []
    for K in (1, 3, 12, 100, 1000):
        Ec, Sc, kc, Wc = _classes(E, S, k, Eb, K)
        r = solve_elastic(Ec, Sc, kc, w=Wc, **kw)
        errs.append((abs(r["B_star_wei"] / ref["B_star_wei"] - 1), abs(r["work_included"] - ref["work_included"])))
    eB = [e[0] for e in errs]
    eW = [e[1] for e in errs]
    assert eB[-1] < 1e-3 and eW[-1] < 1e-3
    assert eB[-1] < eB[0] and eW[-1] < eW[0]
    assert all(b <= a * 1.5 + 1e-4 for a, b in zip(eB, eB[1:]))  # (nearly) monotone refinement


def test_large_input_path_matches_small_path(refs):
    """Above 4 x N_BINS items the solver brackets on binned items first: same root as direct Brent, and the
    same answer from float32 inputs."""
    E, S, k, _ = _items(200_000, seed=3)
    for lam in (1.0, 0.0):
        kw = _kw(refs, lam=lam)
        r = solve_elastic(E, S, k, **kw)
        U, _m = _usage(refs, E, S, k, r["B_star_wei"], kw)
        assert U == pytest.approx(T, rel=1e-7)
        r32 = solve_elastic(E.astype(np.float32), S.astype(np.float32), k.astype(np.float32), **kw)
        assert r32["B_star_wei"] == pytest.approx(r["B_star_wei"], rel=1e-5)
        assert r32["m"].dtype == np.float32


# ---------------------------------------------------------------- fixed-demand bound

def test_fixed_hand_cases():
    gwei = 1e9
    # marginal item partly kept
    r = solve_fixed(np.array([60e6, 60e6, 60e6]), np.zeros(3), np.array([1, 2, 3]) * gwei, L=1, kappa=1, target=T)
    assert r["B_dagger_wei"] == 2 * gwei and r["theta"] == pytest.approx(2 / 3)
    np.testing.assert_allclose(r["keep"], [0, 2 / 3, 1], rtol=1e-6)
    assert r["exec_usage"] == pytest.approx(T)
    # exactly at the target once the lowest cap drops
    r = solve_fixed(np.array([50e6, 50e6, 50e6]), np.zeros(3), np.array([1, 2, 3]) * gwei, L=1, kappa=1, target=T)
    assert r["B_dagger_wei"] == 1 * gwei and r["theta"] == pytest.approx(0)
    # tie group at the marginal cap, in shuffled order, L and kappa applied
    E = np.array([30e6, 60e6, 30e6, 60e6]); cap = np.array([2, 1, 2, 3]) * gwei
    r = solve_fixed(E / 2, np.zeros(4), cap, L=2, kappa=1, target=T)
    assert r["B_dagger_wei"] == 2 * gwei and r["theta"] == pytest.approx(40 / 60)
    np.testing.assert_allclose(r["keep"], [40 / 60, 0, 40 / 60, 1], rtol=1e-6)
    r = solve_fixed(E, np.zeros(4), cap, L=1, kappa=1.25, target=T)  # kappa: 1.25 x (60 + 60 theta) = 100
    assert r["B_dagger_wei"] == 2 * gwei and r["theta"] == pytest.approx((80 - 60) / 60)
    # state binds
    r = solve_fixed(np.full(3, 10e6), np.array([60e6, 60e6, 60e6]), np.array([1, 2, 3]) * gwei, L=1, kappa=1, target=T)
    assert r["binding"] == "state" and r["B_dagger_wei"] == 2 * gwei
    # everything fits: floor
    r = solve_fixed(np.array([30e6, 30e6]), np.zeros(2), np.array([1, 2]) * gwei, L=1, kappa=1, target=T)
    assert r["at_floor"] and r["work_kept"] == 1.0


def test_fixed_work_share_uses_k():
    gwei = 1e9
    E, S, k = np.array([60e6, 60e6]), np.zeros(2), np.array([1.0, 3.0])
    r = solve_fixed(E, S, np.array([1, 2]) * gwei, L=1, kappa=1, target=T, k=k)
    # keeps item 2 (work 20M of 80M) and 2/3 of item 1 (work 60M): (40 + 20) / 80
    assert r["work_kept"] == pytest.approx((40e6 + 20e6) / 80e6)


def test_fixed_large_matches_brute_force():
    rng = np.random.default_rng(5)
    n = 1_000_000
    E = rng.lognormal(0, 1, n); E *= 250e6 / E.sum()
    S = rng.lognormal(0, 1, n); S *= 30e6 / S.sum()
    cap = np.round(rng.lognormal(np.log(2e9), 1.0, n), -7)  # rounded: many ties
    r = solve_fixed(E.astype(np.float32), S.astype(np.float32), cap.astype(np.float32), L=1, kappa=1.01, target=T)
    o = np.argsort(cap, kind="stable")
    sufE = np.cumsum(E[o][::-1])[::-1]
    i = int(np.argmax(1.01 * sufE <= T))
    assert r["B_dagger_wei"] == pytest.approx(cap[o][i - 1], rel=1e-6)
    assert r["exec_usage"] == pytest.approx(T, rel=1e-5)
