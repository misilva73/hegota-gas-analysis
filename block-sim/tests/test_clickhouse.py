"""Offline tests for block_sim.clickhouse: the network seam is stubbed throughout."""

from __future__ import annotations

import json

import pandas as pd
import pytest

from block_sim import clickhouse as ch

# --- Chunking -------------------------------------------------------------------


def _covered(chunks):
    blocks = [b for lo, hi in chunks for b in range(lo, hi + 1)]
    return blocks


def test_full_range_chunks_cover_the_run_exactly():
    chunks = list(ch.block_chunks())
    assert chunks[0][0] == ch.FIRST_BLOCK and chunks[-1][1] == ch.LAST_BLOCK
    assert len(chunks) == 31
    assert all(hi - lo + 1 == ch.BLOCK_CHUNK for lo, hi in chunks[:-1])
    for (_, hi), (lo, _) in zip(chunks, chunks[1:]):
        assert lo == hi + 1
    assert sum(hi - lo + 1 for lo, hi in chunks) == ch.LAST_BLOCK - ch.FIRST_BLOCK + 1


@pytest.mark.parametrize("first,last", [(25_300_000, 25_300_999), (25_168_786, 25_168_786),
                                        (25_170_000, 25_190_123), (25_319_000, 25_319_985)])
def test_trial_chunks_cover_range_and_stay_on_the_grid(first, last):
    chunks = list(ch.block_chunks(first, last))
    assert _covered(chunks) == list(range(first, last + 1))
    full = list(ch.block_chunks())
    for lo, hi in chunks:  # each trial chunk sits inside one full-range chunk
        assert any(flo <= lo and hi <= fhi for flo, fhi in full)


def test_chunks_refuse_a_range_outside_the_run():
    with pytest.raises(ValueError):
        list(ch.block_chunks(ch.FIRST_BLOCK - 1, ch.FIRST_BLOCK + 10))


# --- Cached fetch and provenance ------------------------------------------------


class StubQuery:
    def __init__(self, frame):
        self.frame = frame
        self.calls = []

    def __call__(self, sql):
        self.calls.append(sql)
        return self.frame.copy()


def _raw_replay(n=3, block=25_300_000):
    return pd.DataFrame({
        "schedule_config_hash": [ch.SCHEDULE_CONFIG_HASH.encode()] * n,
        "block_number": pd.Series([block] * n, dtype="uint64"),
        "block_hash": [b"0xBB"] * n,
        "tx_index": pd.Series(range(n), dtype="uint32"),
        "tx_hash": [f"0x{i:064x}".encode() for i in range(n)],
        "tx_type": pd.Series([2, 0, 4][:n], dtype="uint8"),
        "max_fee_per_gas": ["5000000000", "4000000000", "123456789012"][:n],
        "max_priority_fee_per_gas": ["1", None, "2"][:n],
        "baseline_success": [True, False, True][:n],
        "schedule_success": [True, False, False][:n],
        "schedule_gas_used": pd.Series([50_000, 21_000, 80_000][:n], dtype="uint64"),
        "schedule_total_gas_spent": pd.Series([60_000, 21_000, 100_000][:n], dtype="uint64"),
        "schedule_floor_gas": pd.Series([19_000, 21_000, 30_000][:n], dtype="uint64"),
        "schedule_state_gas_spent": pd.Series([0, 0, 90_000][:n], dtype="uint64"),
        "schedule_intrinsic_gas": [15_000, 21_000, None][:n],
        "min_multiplier_to_succeed": [None, None, 1.5][:n],
    })


def test_cached_query_writes_provenance_and_reuses_cache(tmp_path):
    stub = StubQuery(_raw_replay())
    first = ch.cached_query("replay", 25_300_000, 25_300_999, tmp_path, query_fn=stub)
    parquet, provenance_path = ch.cache_paths(tmp_path, "replay", 25_300_000, 25_300_999)
    assert parquet.exists() and provenance_path.exists()

    provenance = json.loads(provenance_path.read_text())
    assert provenance["query"] == stub.calls[0]
    assert provenance["query_sha256"] == ch.sha256_text(stub.calls[0])
    assert provenance["block_range"] == [25_300_000, 25_300_999]
    assert provenance["row_count"] == 3
    assert provenance["analysis_config_hash"] == ch.ANALYSIS_CONFIG_HASH
    assert provenance["schedule_config_hashes"] == [ch.SCHEDULE_CONFIG_HASH]
    assert provenance["parquet_sha256"] == ch.sha256_file(parquet)
    assert provenance["fetched_at_utc"].endswith("+00:00")

    second = ch.cached_query("replay", 25_300_000, 25_300_999, tmp_path, query_fn=stub)
    assert len(stub.calls) == 1  # served from the cache
    pd.testing.assert_frame_equal(first, second)


def test_cached_query_refuses_a_cache_fetched_with_another_query(tmp_path):
    stub = StubQuery(_raw_replay())
    ch.cached_query("replay", 25_300_000, 25_300_999, tmp_path, query_fn=stub)
    _, provenance_path = ch.cache_paths(tmp_path, "replay", 25_300_000, 25_300_999)
    provenance = json.loads(provenance_path.read_text())
    provenance["query_sha256"] = "stale"
    provenance_path.write_text(json.dumps(provenance))
    with pytest.raises(RuntimeError, match="different query"):
        ch.cached_query("replay", 25_300_000, 25_300_999, tmp_path, query_fn=stub)


def test_parquet_without_provenance_is_not_a_cache_hit(tmp_path):
    stub = StubQuery(_raw_replay())
    ch.cached_query("replay", 25_300_000, 25_300_999, tmp_path, query_fn=stub)
    _, provenance_path = ch.cache_paths(tmp_path, "replay", 25_300_000, 25_300_999)
    provenance_path.unlink()
    ch.cached_query("replay", 25_300_000, 25_300_999, tmp_path, query_fn=stub)
    assert len(stub.calls) == 2


def test_replay_sql_filters_on_the_primary_key_prefix_and_range():
    sql = ch.replay_sql(10, 20)
    for clause in (f"chain_id = {ch.CHAIN_ID}", f"analysis_config_hash = '{ch.ANALYSIS_CONFIG_HASH}'",
                   f"schedule_name = '{ch.SCHEDULE_NAME}'", "block_number >= 10",
                   "block_number <= 20", "FINAL"):
        assert clause in sql


def test_xatu_sql_reads_final_and_never_downloads_input():
    sql = ch.canonical_tx_sql(10, 20)
    assert "canonical_execution_transaction FINAL" in sql
    assert "meta_network_name = 'mainnet'" in sql
    select = sql.split("FROM")[0]
    assert "    input," not in select and "AS input" not in select
    assert "AS to_address\n" not in select  # an alias named like a column shadows it
    assert "execution_transaction FINAL" in ch.execution_tx_sql(10, 20)


# --- Replay derivation ----------------------------------------------------------


def test_prepare_replay_mirrors_the_simulator():
    replay = ch.prepare_replay(ch._bytes_to_str(_raw_replay()))
    assert replay["exec_raw"].tolist() == [60_000, 21_000, 10_000]
    assert replay["exec_gas"].tolist() == [60_000, 21_000, 30_000]  # floor binds on the last
    assert replay["replay_outcome"].tolist() == ["simulatable", "both_failed",
                                                 "schedule_gas_rescuable"]
    assert replay["intrinsic_gas"].isna().tolist() == [False, False, True]
    assert pd.isna(replay["max_priority_fee_per_gas"].iloc[1])
    assert replay["max_fee_per_gas"].iloc[2] == 123_456_789_012.0
    assert replay["block_hash"].iloc[0] == "0xbb"


# --- Join -----------------------------------------------------------------------


def _canonical(replay):
    n = len(replay)
    return pd.DataFrame({
        "tx_hash": replay["tx_hash"].tolist(),
        "block_number": replay["block_number"].astype("uint64").tolist(),
        "transaction_index": replay["tx_index"].astype("uint64").tolist(),
        "transaction_type": replay["tx_type"].astype("uint8").tolist(),
        "is_create": [False, False, True][:n],
        "is_self": [False, True, False][:n],
        "value_pos": [True, False, False][:n],
        "n_input_bytes": pd.Series([68, 0, 300][:n], dtype="uint32"),
        "n_input_zero_bytes": pd.Series([40, 0, 10][:n], dtype="uint32"),
        "selector": ["0xa9059cbb", "", "0x60806040"][:n],
        "to_address_lower": ["0xaa", "0xcc", ""][:n],
        "n_al_addresses": pd.Series([0, 0, 1][:n], dtype="uint32"),
        "n_al_keys": pd.Series([0, 0, 2][:n], dtype="uint64"),
        "al_addresses_mismatch": [False] * n,
        "al_keys_mismatch": [False] * n,
        "n_auth": pd.Series([0, 0, 1][:n], dtype="uint64"),
        "n_blobs": pd.Series([0, 0, 0][:n], dtype="uint64"),
    })


def _sizes(replay):
    return pd.DataFrame({
        "tx_hash": replay["tx_hash"].tolist(),
        "block_number": replay["block_number"].astype("uint64").tolist(),
        "block_hash_lower": replay["block_hash"].tolist(),
        "position": replay["tx_index"].astype("uint32").tolist(),
        "type": replay["tx_type"].astype("uint8").tolist(),
        "size": pd.Series([182, 108, 500][: len(replay)], dtype="uint32"),
    })


@pytest.fixture
def replay():
    return ch.prepare_replay(ch._bytes_to_str(_raw_replay()))


def test_join_produces_the_contract(replay):
    joined, checks = ch.join_chunk(replay, _canonical(replay), _sizes(replay))
    assert joined is not None
    assert ch.check_dtypes(joined) == []
    assert all(c.get("passed", True) for c in checks.values())
    assert joined["size"].tolist() == [182, 108, 500]
    assert joined["to_address"].astype(str).tolist() == ["0xaa", "0xcc", ""]


def test_dtypes_match_interfaces_section_1(replay):
    joined, _ = ch.join_chunk(replay, _canonical(replay), _sizes(replay))
    expected = {
        "block_number": "int64", "tx_index": "int32", "tx_type": "int8",
        "replay_outcome": "category", "total_gas": "int64", "state_gas": "int64",
        "exec_raw": "int64", "floor_gas": "int64", "intrinsic_gas": "Int64",
        "exec_gas": "int64", "max_fee_per_gas": "float64",
        "max_priority_fee_per_gas": "float64", "is_create": "bool", "is_self": "bool",
        "value_pos": "bool", "n_input_bytes": "int32", "n_input_zero_bytes": "int32",
        "selector": "category", "to_address": "category", "n_al_addresses": "int32",
        "n_al_keys": "int32", "n_auth": "int16", "n_blobs": "int16", "size": "int32",
    }
    assert {c: str(t) for c, t in joined.dtypes.items()} == expected
    assert list(joined.columns) == list(expected)


def test_dtypes_survive_a_parquet_round_trip(replay, tmp_path):
    joined, _ = ch.join_chunk(replay, _canonical(replay), _sizes(replay))
    joined.to_parquet(tmp_path / "j.parquet", index=False)
    assert ch.check_dtypes(pd.read_parquet(tmp_path / "j.parquet")) == []


def test_join_fails_on_a_missing_enrichment_row(replay):
    joined, checks = ch.join_chunk(replay, _canonical(replay).iloc[:2], _sizes(replay))
    assert joined is None
    assert checks["canonical_tx_join"]["passed"] is False
    assert checks["canonical_tx_join"]["replay_rows_missing"] == 1

    joined, checks = ch.join_chunk(replay, _canonical(replay), _sizes(replay).iloc[1:])
    assert joined is None
    assert checks["execution_tx_join"]["replay_rows_missing"] == 1


def test_join_fails_on_a_duplicate_enrichment_row(replay):
    canonical = _canonical(replay)
    doubled = pd.concat([canonical, canonical.iloc[[0]]], ignore_index=True)
    joined, checks = ch.join_chunk(replay, doubled, _sizes(replay))
    assert joined is None
    assert checks["canonical_tx_join"]["passed"] is False
    assert checks["canonical_tx_join"]["replay_rows_multiply_matched"] == 1


def test_execution_tx_duplicates_are_resolved_to_the_canonical_block(replay):
    sizes = _sizes(replay)
    reorged = sizes.iloc[[0]].assign(block_hash_lower="0xother", size=999)
    joined, checks = ch.join_chunk(replay, _canonical(replay),
                                   pd.concat([reorged, sizes], ignore_index=True))
    assert joined is not None
    assert checks["execution_tx_dedupe"]["rows_off_canonical_blocks_dropped"] == 1
    assert joined["size"].iloc[0] == 182


def test_type_disagreement_is_reported(replay):
    canonical = _canonical(replay)
    canonical.loc[0, "transaction_type"] = 1
    _, checks = ch.join_chunk(replay, canonical, _sizes(replay))
    assert checks["tx_type_agrees"]["passed"] is False
    assert checks["tx_type_agrees"]["mismatch_rows"] == 1


def test_pinned_outcome_summary_adds_up_to_pinned_totals():
    rows = list(ch.PINNED_OUTCOME_SUMMARY.values())
    assert sum(r[0] for r in rows) == ch.PINNED_TOTALS["tx_count"]
    assert sum(r[1] for r in rows) == ch.PINNED_TOTALS["execution_gas"]
    assert sum(r[2] for r in rows) == ch.PINNED_TOTALS["state_gas"]


def test_query_df_is_the_only_network_seam(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(ch, "query_df", lambda sql: calls.append(sql) or _raw_replay())
    ch.cached_query("replay", 25_300_000, 25_300_999, tmp_path)
    assert len(calls) == 1
