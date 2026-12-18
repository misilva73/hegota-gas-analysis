"""Tests for block_sim.classes: per-transaction arrays, reporting groups, shapes, cut points, classes, fee caps."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from block_sim import classes as C
from block_sim import repricing as rp
from block_sim.equilibrium import solve_elastic
from block_sim.inputs import TipCurve
from tests.test_repricing import _random_rows, make_rows

ERC20 = C.SEL_ERC20_TRANSFER
SWAP = C.SEL_UR_EXECUTE


def _write_chunks(tmp_path, df: pd.DataFrame, n_chunks: int = 2):
    """Write `df` (joined schema) as n_chunks joined and components files, split by block."""
    rdir, jdir = tmp_path / "reprice", tmp_path / "joined"
    rdir.mkdir()
    jdir.mkdir()
    blocks = np.unique(df.block_number)
    for part in np.array_split(blocks, n_chunks):
        d = df[df.block_number.isin(part)].reset_index(drop=True)
        name = f"{part[0]}_{part[-1]}"
        d.to_parquet(jdir / f"joined_{name}.parquet", index=False)
        rp.components(d).to_parquet(rdir / f"components_{name}.parquet", index=False)
    return rdir, jdir


def _synthetic(n_rows=300, seed=1) -> pd.DataFrame:
    rows = _random_rows(n_rows, seed)
    df = make_rows(rows)
    rng = np.random.default_rng(seed)
    df["max_fee_per_gas"] = rng.lognormal(np.log(1e9), 1.0, len(df))
    sel = np.where(df.n_input_bytes >= 4, rng.choice([ERC20, SWAP, "0x12345678"], len(df)), "")
    df["selector"] = pd.Categorical(sel)
    return df


@pytest.fixture(scope="module")
def tx_and_df(tmp_path_factory):
    df = _synthetic()
    rdir, jdir = _write_chunks(tmp_path_factory.mktemp("syn"), df)
    C.clear_cache()
    tx = C.load_tx(reprice_dir=rdir, joined_dir=jdir)
    yield tx, df, rdir, jdir
    C.clear_cache()


def test_load_tx_arrays(tx_and_df):
    tx, df, *_ = tx_and_df
    assert tx.n_tx == len(df)
    assert tx.n_blocks == df.block_number.nunique()
    assert len(tx.chunks) == 2
    assert tx.e.dtype == np.float64 and tx.s.dtype == np.float64 and tx.k.dtype == np.float32
    assert np.array_equal(tx.e, df.exec_gas.to_numpy(np.float64))
    g = rp.frame_gas(rp.components(df))
    assert np.array_equal(tx.e_pq, g.exec_gas_pq.to_numpy(np.float64))
    base = tx.e + tx.s
    k = np.where(base > 0, (tx.e_pq + tx.s_pq) / np.where(base > 0, base, 1), 1.0)
    np.testing.assert_allclose(tx.k, k, rtol=1e-6)
    cov = tx.coverage()
    assert cov["n_tx"] == len(df) and cov["n_chunks"] == 2 and not cov["complete"]


def test_load_tx_params_change_k_but_not_groups(tx_and_df):
    tx, df, rdir, jdir = tx_and_df
    tx2 = C.load_tx(rp.FrameParams(floor_rule="P2"), reprice_dir=rdir, joined_dir=jdir)
    assert np.all(tx2.k <= tx.k + 1e-6) and np.any(tx2.k < tx.k - 1e-3)  # proof bytes out of the floor: cheaper
    assert np.array_equal(tx2.group, tx.group)  # groups are always at the spec params
    assert np.array_equal(tx2.e, tx.e)


def test_groups_on_synthetic_rows(tmp_path):
    rows = [
        dict(n=0, z=0, value=True, x=21_000),  # plain transfer: k ~ 18 -> floor-bound small
        dict(n=68, z=36, x=45_000),  # ERC-20 transfer: k ~ 9 -> floor-bound small
        dict(n=260, z=150, value=True, x=150_000, s=97_920),  # swap: mid-sized
        dict(n=100, z=50, x=3_000_000, s=2_000_000),  # heavy
    ]
    df = make_rows(rows)
    df["block_number"] = 25_300_000 + np.arange(len(df))
    df["selector"] = pd.Categorical(["", ERC20, SWAP, "0xdeadbeef"])
    rdir, jdir = _write_chunks(tmp_path, df, n_chunks=1)
    C.clear_cache()
    tx = C.load_tx(reprice_dir=rdir, joined_dir=jdir)
    C.clear_cache()
    k = tx.k
    exp = np.where(k < 2, C.GROUP_HEAVY, np.where(k < 8, C.GROUP_MID, C.GROUP_FLOOR_BOUND))
    assert np.array_equal(tx.group, exp)
    assert list(tx.group) == [C.GROUP_FLOOR_BOUND, C.GROUP_FLOOR_BOUND, C.GROUP_MID, C.GROUP_HEAVY]
    assert list(tx.shape) == [1, 2, 3, 0]


def test_shape_codes_rules():
    sel = pd.Series(pd.Categorical([ERC20, SWAP, "", "", ERC20, ""]))
    is_create = np.array([False, False, False, False, True, False])
    n_input = np.array([68, 260, 0, 0, 68, 0])
    value = np.array([False, True, True, False, False, True])
    out = C._shape_codes(sel, is_create, n_input, value)
    # erc20, swap, plain transfer, no value -> other, creation -> other, plain transfer
    assert list(out) == [2, 3, 1, 0, 0, 1]
    out2 = C._shape_codes(sel.astype(str), is_create, n_input, value)
    assert np.array_equal(out, out2)


# --------------------------------------------------------------------------------- cut points

@pytest.mark.parametrize("K", [1, 2, 3, 4, 5, 8, 12])
@pytest.mark.parametrize("rule", ["work_quantile", "log_equal"])
def test_cut_points_monotone_and_K(K, rule):
    rng = np.random.default_rng(K)
    k = np.exp(rng.normal(0.5, 0.8, 20_000)).astype(np.float32)
    k[:5_000] = 18.0  # a heavy tie, as plain transfers have
    w = rng.lognormal(10, 1, k.size)
    cuts = C.cut_points(k, w, K, rule)
    assert cuts.size == K - 1
    assert np.all(np.diff(cuts) > 0)
    ci = C.class_index(k, cuts)
    counts = np.bincount(ci, minlength=K)
    assert counts.size == K and np.all(counts > 0)


def test_work_quantile_cuts_balance_work():
    rng = np.random.default_rng(0)
    k = np.exp(rng.uniform(0, 3, 100_000))
    w = rng.uniform(1, 2, k.size)
    cuts = C.cut_points(k, w, 4, "work_quantile")
    shares = np.bincount(C.class_index(k, cuts), weights=w) / w.sum()
    np.testing.assert_allclose(shares, 0.25, atol=1e-3)


def test_cut_points_heavy_tie_moves_up():
    k = np.array([1.0] * 90 + [2.0, 3.0, 4.0] * 3 + [5.0])
    w = np.ones(k.size)
    cuts = C.cut_points(k, w, 3, "work_quantile")  # both quantiles fall on the tie at 1.0
    assert cuts[0] > 1.0 and cuts[1] > cuts[0]
    with pytest.raises(ValueError):
        C.cut_points(np.ones(10), np.ones(10), 2, "work_quantile")


def test_log_equal_spacing_and_alias():
    rng = np.random.default_rng(3)
    k = np.exp(rng.uniform(0, 3, 50_000))
    w = np.ones(k.size)
    c1 = C.cut_points(k, w, 5, "log_equal")
    c2 = C.cut_points(k, w, 5, "log_k_equal")
    np.testing.assert_array_equal(c1, c2)
    lo, hi = C._weighted_quantiles(k, w, [0.001, 0.999])
    edges = np.log(np.concatenate([[lo], c1, [hi]]))
    np.testing.assert_allclose(np.diff(edges), (np.log(hi) - np.log(lo)) / 5)
    with pytest.raises(ValueError):
        C.cut_points(k, w, 3, "nope")


def test_weighted_quantiles_exact():
    x = np.array([3.0, 1.0, 2.0, 4.0])
    w = np.array([1.0, 1.0, 1.0, 1.0])
    np.testing.assert_array_equal(C._weighted_quantiles(x, w, [0.25, 0.5, 0.51, 1.0]), [1.0, 2.0, 3.0, 4.0])
    w = np.array([0.0, 10.0, 1.0, 1.0])  # zero-work items are ignored
    np.testing.assert_array_equal(C._weighted_quantiles(x, w, [0.5, 0.9]), [1.0, 2.0])


# --------------------------------------------------------------------------------- classes

@pytest.mark.parametrize("K", [1, 2, 3, 5])
@pytest.mark.parametrize("rule", ["work_quantile", "log_equal"])
def test_class_sums_equal_totals(tx_and_df, K, rule):
    tx, *_ = tx_and_df
    dc = C.build_classes(tx, K, rule)
    NB = tx.n_blocks
    assert len(dc.names) == K
    np.testing.assert_allclose(dc.E_base.sum(), tx.e.sum() / NB, rtol=1e-13)
    np.testing.assert_allclose(dc.S_base.sum(), tx.s.sum() / NB, rtol=1e-13)
    np.testing.assert_allclose(dc.E_pq.sum(), tx.e_pq.sum() / NB, rtol=1e-13)
    np.testing.assert_allclose(dc.S_pq.sum(), tx.s_pq.sum() / NB, rtol=1e-13)
    np.testing.assert_allclose(dc.w.sum(), 1.0)
    t = dc.table
    assert t.n_tx.sum() == tx.n_tx
    np.testing.assert_allclose(t[[f"work_share_{g}" for g in C.GROUP_NAMES]].sum(axis=1), 1.0)
    np.testing.assert_allclose(t[[f"work_{g}" for g in C.GROUP_NAMES]].to_numpy().sum(), 1.0)
    np.testing.assert_allclose(t.bytes_per_block.sum(), tx.size.sum() / NB)
    assert np.all(t.k_lo <= t.k_c + 1e-6) and np.all(t.k_c <= t.k_hi + 1e-6)
    assert dc.names[0].startswith("c1[")


def test_K1_reproduces_single_bundle_ratio(tx_and_df):
    tx, *_ = tx_and_df
    dc = C.build_classes(tx, 1)
    single = (tx.e_pq.sum() + tx.s_pq.sum()) / (tx.e.sum() + tx.s.sum())
    assert dc.k[0] == pytest.approx(single, rel=1e-14)
    # and it is the work-weighted mean of k_i
    assert dc.k[0] == pytest.approx(np.sum(tx.k.astype(np.float64) * tx.work) / tx.work.sum(), rel=1e-6)
    assert dc.E_pq[0] * tx.n_blocks == pytest.approx(tx.e_pq.sum(), rel=1e-14)


def test_classes_converge_to_per_transaction_reference(tx_and_df):
    tx, *_ = tx_and_df
    tips = TipCurve(np.log(np.array([1.0, 1e13])), np.array([7e8, 7e8]))
    kw = dict(L=1.0, eps=0.5, lam=0.0, tips=tips, P0_wei=1e9, r_min=0.05, r_max=20, kappa=1.0)
    NB = tx.n_blocks
    target = 0.5 * (tx.e_pq.sum() / NB)  # half of the PQ demand at P0
    ref = solve_elastic(tx.e_pq / NB, tx.s_pq / NB, tx.k.astype(np.float64), target=target, w=tx.work, **kw)
    errs = []
    for K in (1, 3, 12):
        dc = C.build_classes(tx, K, "work_quantile")
        r = solve_elastic(dc.E_pq, dc.S_pq, dc.k, target=target, w=dc.w, **kw)
        errs.append(abs(r["B_star_wei"] / ref["B_star_wei"] - 1))
    assert errs[2] < errs[0]
    assert errs[2] < 0.05


def test_class_fee_caps(tx_and_df):
    tx, *_ = tx_and_df
    dc = C.build_classes(tx, 3)
    caps = C.class_fee_caps(tx, dc.cuts, n_groups=20)
    caps2 = C.class_fee_caps(tx, dc)  # also accepts the classes object
    assert caps == caps2
    assert len(caps) == 3
    ci = C.class_index(tx.k, dc.cuts)
    for c, groups in enumerate(caps):
        assert len(groups) == 20
        assert sum(w for _, w in groups) == pytest.approx(1.0)
        vals = [cap for cap, _ in groups]
        assert np.all(np.diff(vals) >= 0)
        sel = tx.fee_cap_wei[ci == c]
        assert min(vals) >= sel.min() and max(vals) <= sel.max()
