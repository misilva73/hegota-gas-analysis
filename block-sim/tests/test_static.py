"""Tests for block_sim.static: per-block sums, the class-total check, wait shares and the summary."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from block_sim import classes as C
from block_sim import static as ST
from tests.test_classes import _synthetic, _write_chunks


@pytest.fixture(scope="module")
def tx_df(tmp_path_factory):
    df = _synthetic(n_rows=240, seed=5)
    rdir, jdir = _write_chunks(tmp_path_factory.mktemp("st"), df, n_chunks=3)
    C.clear_cache()
    tx = C.load_tx(reprice_dir=rdir, joined_dir=jdir)
    yield tx, df
    C.clear_cache()


def test_block_sums_match_groupby(tx_df):
    tx, df = tx_df
    b = ST.block_sums(tx)
    g = pd.DataFrame(dict(block_number=tx.block_number, E=tx.e, S=tx.s, E_pq=tx.e_pq, S_pq=tx.s_pq, bytes=tx.size,
                          bytes_pq=tx.size_pq)).groupby("block_number").sum()
    assert list(b.block_number) == list(g.index)
    for c in ("E", "S", "E_pq", "S_pq", "bytes", "bytes_pq"):
        assert b[c].dtype == np.int64
        np.testing.assert_array_equal(b[c].to_numpy(), g[c].to_numpy().astype(np.int64))
    assert b.n_tx.sum() == len(df) and len(b) == tx.n_blocks


@pytest.mark.parametrize("K", [1, 3])
def test_static_block_sums_equal_class_totals(tx_df, K):
    tx, _ = tx_df
    b = ST.block_sums(tx)
    chk = ST.class_total_check(b, tx, C.build_classes(tx, K))
    assert chk["pass"]
    for c in ("E", "S", "E_pq", "S_pq"):
        assert chk[c]["blocks_sum"] == chk[c]["tx_sum"]


def test_wait_share():
    E = np.array([50e6, 300e6, 100e6, 400e6])
    S = np.array([10e6, 10e6, 250e6, 100e6])
    ws = ST.wait_share(E, S, 200e6)
    np.testing.assert_allclose(ws, [0.0, 1 / 3, 1 - 200 / 250, 0.5])
    wb = ST.wait_share(E, S, 200e6, nbytes=np.array([16e6, 1e6, 1e6, 1e6]), byte_cap=8e6)
    np.testing.assert_allclose(wb, [0.5, 1 / 3, 1 - 200 / 250, 0.5])


def test_eip7934_constant():
    assert ST.MAX_RLP_BLOCK_SIZE == 8_388_608 == 10_485_760 - 2_097_152


def test_summary_shares():
    blocks = pd.DataFrame(dict(block_number=np.arange(4), n_tx=[10, 10, 10, 10], E=[50e6, 60e6, 120e6, 30e6], S=[10e6, 150e6, 0, 10e6],
                               E_pq=[150e6, 300e6, 90e6, 30e6], S_pq=[10e6, 150e6, 0, 10e6], bytes=[1e5] * 4,
                               bytes_pq=[1e6, 9e6, 1e6, 1e6]))
    s = ST.summarise(blocks, gas_limits=(200_000_000,)).set_index(["regime", "metric", "stat"])["value"]
    assert s[("baseline", "above_target_G200M", "share_blocks")] == 0.5
    assert s[("baseline", "above_limit_G200M", "share_blocks")] == 0.0
    assert s[("pq", "above_target_G200M", "share_blocks")] == 0.5
    assert s[("pq", "above_limit_G200M", "share_blocks")] == 0.25
    assert s[("baseline", "binding", "share_exec_binds")] == 0.75
    # the one PQ block over the limit: 300M exec -> a third of its work waits
    assert s[("pq", "wait_G200M", "share_of_work_in_over_limit_blocks")] == pytest.approx(1 / 3)
    assert s[("pq", "wait_G200M", "share_of_all_work")] == pytest.approx((210e6 / 3) / 430e6)
    assert s[("pq", "bytes_vs_cap", "share_blocks_above_cap")] == 0.25
    assert s[("pq", "max_E_S", "median")] == pytest.approx(np.median([150e6, 300e6, 90e6, 30e6]))
    assert s[("pq/baseline", "E", "mean")] == pytest.approx(np.mean([150, 300, 90, 30]) / np.mean([50, 60, 120, 30]))
