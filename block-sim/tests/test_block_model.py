"""Block model (PLAN.md Section 7): the k_c = 1 reduction to the pinned spam model, the warm-up against the
simulator's settled values, and the settled state against the closed form (Sections 7.5 and 7.6)."""

from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from block_sim import block_model as BM
from block_sim.equilibrium import solve_elastic, solve_fixed
from block_sim.inputs import load_references, rescale_bundles
from tests.reference import eip8483_block_model as REF

CASES = ("low", "central", "high")


@pytest.fixture(scope="module")
def refs():
    return load_references()


def _ref_inputs(refs):
    """The attributes of eip8483.inputs.Inputs that the pinned demand_params reads."""
    a = refs.anchors
    return SimpleNamespace(demand_cases={n: SimpleNamespace(L=c.L, epsilon=c.epsilon) for n, c in refs.demand_cases.items()},
                           P0_wei=a.P0_wei, r_min=a.r_min, r_max=a.r_max)


def _synthetic(refs, ks, shares):
    """Classes splitting today's anchors by `shares`, with PQ execution gas set so that (E'+S')/(E+S) = k."""
    ks, sh = np.asarray(ks, float), np.asarray(shares, float)
    Eb, Sb = sh * refs.anchors.E0, sh * refs.anchors.S0
    return BM.DemandClasses(tuple(f"c{i}" for i in range(len(ks))), Eb, Sb, ks * (Eb + Sb) - Sb, Sb, ks)


@pytest.fixture(scope="module")
def warm(refs):
    """The port's 7,200-block warm-up for each demand case (K = 1, k = 1, no switch)."""
    items = BM.build_items(BM.DemandClasses.single_baseline(refs), refs)
    out = {}
    for c in CASES:
        dc = refs.demand_cases[c]
        out[c] = BM.warm_up(BM.demand_params(refs, L=dc.L, eps=dc.epsilon), items, refs, 7200).frame()
    return out


# ---------------------------------------------------------------- reduction to the pinned model

def test_next_base_fee_hand_cases():
    G = 200_000_000
    assert BM.next_base_fee(800, G) == 900
    assert BM.next_base_fee(800, 0) == 700
    assert BM.next_base_fee(800, G // 2) == 800
    assert BM.next_base_fee(7, G // 2 + 1) == 8
    assert BM.next_base_fee(7, 0) == 7
    assert BM.next_base_fee(800, 300_000_000, target=150_000_000) == 900  # 300M limit
    for B, U in ((12345678, 0), (987654321, 199_999_999), (1, 10**8 + 1)):
        assert BM.next_base_fee(B, U) == REF.next_base_fee(B, U)


def test_rescale_k1_gives_simulator_arrivals(refs):
    E, S = rescale_bundles(refs.anchors.E0, refs.anchors.S0, refs)
    assert E == pytest.approx(refs.calibration.E_per_multiplier, rel=1e-14)
    assert S == pytest.approx(refs.calibration.S_per_multiplier, rel=1e-14)


@pytest.mark.parametrize("case", CASES)
def test_k1_reduction_block_by_block(refs, case):
    """K = 1, k = 1, no switch: identical base fee in every block of a 7,200-block warm-up, gas to 1e-12.

    The models are stepped together so that two claims are checked rather than assumed: the separate EMAs
    of B and pi sum to the pinned single EMA of B + pi, and the pinned packing (high tippers, then the
    attacker's zero gas, then low tippers) reduces to proportional inclusion when there is no attacker."""
    cal = REF.load_calibration()[0]
    dc = refs.demand_cases[case]
    ref = REF.BlockModel(REF.demand_params(_ref_inputs(refs), case),
                         REF.State(t=0, B=cal["starting_base_fee_wei"], Pbar=refs.anchors.P0_wei, tip_prev=cal["reference_tip_wei"],
                                   gas_limit=cal["gas_limit_start"], buckets=[]))
    port = BM.BlockModel(BM.demand_params(refs, L=dc.L, eps=dc.epsilon, lam=1.0),
                         BM.build_items(BM.DemandClasses.single_baseline(refs), refs), BM.start_state(refs))
    assert port.s.B == ref.s.B and port.s.gas_limit == ref.s.gas_limit
    max_pbar = 0.0
    for _ in range(7200):
        ref.step()
        port.step()
        assert port.s.B == ref.s.B
        assert port.s.gas_limit == ref.s.gas_limit
        max_pbar = max(max_pbar, abs(port.s.Bbar + port.s.pibar - ref.s.Pbar) / ref.s.Pbar)
    assert max_pbar < 1e-12
    p, q = pd.DataFrame(ref.records), port.frame()
    np.testing.assert_array_equal(p.base_fee_wei.to_numpy(), q.B.to_numpy())
    np.testing.assert_array_equal(p.U.to_numpy(), q.U.to_numpy())
    np.testing.assert_allclose(q.E.to_numpy(), p.ord_exec.to_numpy(), rtol=1e-12, atol=1e-3)
    np.testing.assert_allclose(q.S.to_numpy(), p.ord_state.to_numpy(), rtol=1e-12, atol=1e-3)
    np.testing.assert_allclose(q.m_all.to_numpy(), p.multiplier.to_numpy(), rtol=1e-12)
    assert ref.s.included_E == pytest.approx(float(q.E.sum()), rel=1e-12)
    assert ref.s.arrived_E == pytest.approx(float((q.arrived * refs.calibration.E_per_multiplier).sum()), rel=1e-12)


@pytest.mark.parametrize("lam", [1.0, 0.0])
def test_k1_reduction_with_three_classes(refs, lam):
    """Three classes, all k = 1, splitting today's anchors: the same base-fee path as the pinned model
    (exercises the per-class queue and, for lambda = 0, the packing by groups of equal k)."""
    cal = REF.load_calibration()[0]
    ref = REF.warm_up(REF.demand_params(_ref_inputs(refs), "central"), cal["starting_base_fee_wei"], 7200, cal["gas_limit_start"])
    cl = _synthetic(refs, [1, 1, 1], [0.5, 0.3, 0.2])
    dc = refs.demand_cases["central"]
    q = BM.warm_up(BM.demand_params(refs, L=dc.L, eps=dc.epsilon, lam=lam), BM.build_items(cl, refs), refs, 7200).frame()
    p = pd.DataFrame(ref.records)
    assert np.abs(p.base_fee_wei.to_numpy() - q.B.to_numpy()).max() <= 1
    np.testing.assert_allclose(q.E.to_numpy(), p.ord_exec.to_numpy(), rtol=1e-9)


def test_vector_multiplier_matches_scalar(refs):
    dp = BM.demand_params(refs, L=1.5, eps=0.2, lam=0.0)
    for Bbar, pibar in ((1e3, 3.7e7), (2.9e8, 7.3e8), (1e12, 6.7e8)):
        m = dp.multipliers(np.ones(4), Bbar, pibar)
        assert np.allclose(m, dp.multiplier_scalar(Bbar + pibar), rtol=1e-14)


def test_warm_up_matches_demand_cases(refs, warm):
    """As the spam analysis's test: near-target cases within 25% of B0 and utilisation within 0.01 of 0.5;
    the low case in the floor regime."""
    for c, df in warm.items():
        st = BM.settled_stats(df)
        B0 = refs.demand_cases[c].B0_wei
        if B0 > 1000:
            assert abs(np.log(st["B0_gwei"] * 1e9 / B0)) < np.log(1.25), c
            assert abs(st["util_binding"] - 0.5) < 0.01, c
        else:
            assert st["B0_gwei"] * 1e9 < 100 and st["util_binding"] < 0.45, c


def test_adoption_zero_and_k1_switch_change_nothing(refs):
    """alpha = 0 (nobody adopts) and a switch to identical bundles leave the base-fee path unchanged."""
    dc = refs.demand_cases["high"]
    dp = BM.demand_params(refs, L=dc.L, eps=dc.epsilon)
    base = BM.warm_up(dp, BM.build_items(BM.DemandClasses.single_baseline(refs), refs), refs, 3000).frame()
    no_adopt = BM.BlockModel(dp, BM.build_items(_synthetic(refs, [5.0], [1.0]), refs, alpha=0.0), BM.start_state(refs), t_switch=1000)
    same = BM.BlockModel(dp, BM.build_items(_synthetic(refs, [1.0], [1.0]), refs, alpha=0.6), BM.start_state(refs), t_switch=1000)
    for bm in (no_adopt, same):
        df = bm.run(3000).frame()
        assert np.abs(df.B.to_numpy() - base.B.to_numpy()).max() <= 1


def test_switch_reprices_queued_work(refs):
    """Queues hold work units: at the switch, the gas of the queue jumps by the PQ bundle ratio."""
    dp = BM.demand_params(refs, L=2.5, eps=0.2)
    it = BM.build_items(_synthetic(refs, [4.0], [1.0]), refs)
    bm = BM.BlockModel(dp, it, BM.start_state(refs), t_switch=50).run(49)  # ramp from 60M: work queues early on
    units = bm.s.Q.sum(0).copy()
    assert units.sum() > 0
    gas_before = float(units @ bm.bundles()[0])
    bm.s.switched = True
    assert float(units @ bm.bundles()[0]) == pytest.approx(gas_before * it.E_post[0] / it.E_pre[0])


def test_partial_adoption_items(refs):
    cl = _synthetic(refs, [1.0, 3.0, 15.0], [0.5, 0.3, 0.2])
    it = BM.build_items(cl, refs, alpha=0.25)
    assert it.n == 6 and it.w.sum() == pytest.approx(1.0)
    assert np.allclose(it.E_pre.sum(), refs.calibration.E_per_multiplier)
    assert np.all(it.k_post[~it.adopting] == 1.0)
    assert np.allclose(it.E_post[~it.adopting], it.E_pre[~it.adopting])


# ---------------------------------------------------------------- settled state against the closed form

@pytest.mark.parametrize("ks,shares", [([3.0], [1.0]), ([1.0, 3.0, 15.0], [0.5, 0.3, 0.2])])
@pytest.mark.parametrize("lam", [1.0, 0.0])
@pytest.mark.parametrize("L", [1.0, 2.5])
def test_block_model_settles_at_closed_form(refs, ks, shares, lam, L):
    a = refs.anchors
    it = BM.build_items(_synthetic(refs, ks, shares), refs)
    dp = BM.demand_params(refs, L=L, eps=0.2, lam=lam)
    bm, info = BM.run_switch(dp, it, refs, max_blocks=30_000)
    assert info["stationary"]
    sv = BM.settled_values(bm.frame())
    r = solve_elastic(it.E_post, it.S_post, it.k_post, L=L, eps=0.2, lam=lam, tips=refs.tips, P0_wei=a.P0_wei, r_min=a.r_min,
                      r_max=a.r_max, kappa=dp.kappa_post, target=100_000_000)
    assert abs(sv["B_wei"] / r["B_star_wei"] - 1) < 0.03
    assert abs(sv["usage_over_target"] - 1) < 0.01
    assert sv["work_included"] / L == pytest.approx(r["work_included"], abs=0.005)


def test_fixed_demand_block_model_against_solve_fixed(refs):
    """Fixed-demand bound: absolute caps, work dropped above its cap; the base fee hovers at B_dagger."""
    it = BM.build_items(_synthetic(refs, [1.0, 3.0, 15.0], [0.5, 0.3, 0.2]), refs)
    caps = ((0.5e9, 0.2), (1e9, 0.2), (2e9, 0.2), (5e9, 0.2), (20e9, 0.2))
    abs_caps = (caps, caps, ((0.1e9, 0.5), (3e9, 0.5)))
    for L in (1.0, 2.5):
        dp = BM.demand_params(refs, L=L, eps=0.0, abs_caps=abs_caps)
        bm, info = BM.run_switch(dp, it, refs, max_blocks=30_000)
        df = bm.frame()
        sv = BM.settled_values(df)
        E, S, C, W = [], [], [], []
        for j in range(it.n):
            for cap, w in abs_caps[it.cls[j]]:
                E.append(it.E_post[j] * w); S.append(it.S_post[j] * w); C.append(cap); W.append(it.w[j] * w)
        r = solve_fixed(np.array(E), np.array(S), np.array(C), L=L, kappa=dp.kappa_post, target=100_000_000, w=np.array(W))
        assert info["stationary"]
        assert abs(sv["B_wei"] / r["B_dagger_wei"] - 1) < 0.1  # sawtooth around the marginal cap
        assert sv["work_included"] / L == pytest.approx(r["work_kept"], abs=0.02)
        assert df.dropped.iloc[-1000:].sum() > 0
        assert df.queued.iloc[-1] < 1.0  # no stranded work: absolute caps drop rather than delay


def test_transition_helpers_on_a_synthetic_path():
    t = np.arange(3000)
    B = np.where(t < 1000, 100.0, np.where(t < 1100, 100 * 1.125 ** (t - 1000), 1e7))
    B[1100:1150] = 2e7  # overshoot
    df = pd.DataFrame(dict(t=t, B=B, queued=np.where((t > 1000) & (t < 1200), 5.0, 0.0), eligible=0.0))
    m = BM.transition_metrics(df, 1000)
    assert m["B_old_wei"] == 100 and m["B_new_wei"] == 1e7
    assert m["blocks_to_90"] == int(np.argmax(B[1000:] >= 100 + 0.9 * (1e7 - 100)))
    assert m["overshoot"] == pytest.approx(1.0)
    assert m["peak_backlog_work"] == 5.0
    assert BM.is_stationary(np.r_[np.full(1000, 100.0), np.full(1000, 100.5)])
    assert not BM.is_stationary(np.r_[np.full(1000, 100.0), np.full(1000, 102.0)])
    assert not BM.is_stationary(np.full(1999, 100.0))
