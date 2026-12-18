"""ClickHouse access for Step 1b: secrets, client, chunked cached fetches, pinned run.

The replay rows of the Glamsterdam simulator's run `20260907T122124Z` (simulator
commit `5f520ed`) and the Xatu enrichment are read from the ethpandaops ClickHouse
cluster in 5,000-block chunks. Each chunk is cached under `block-sim/data/` as
parquet with a provenance JSON next to it, so a rerun reads the cache and never
touches the network.

`query_df` is the single seam that talks to ClickHouse; tests replace it (or pass
their own `query_fn` to `cached_query`) so the module carries no offline mode.

The gas derivation and the outcome classification mirror the simulator's
`data/load_tx_gas_results.py` at `5f520ed`: execution gas is
`max(schedule_total_gas_spent - schedule_state_gas_spent, schedule_floor_gas)`,
where `schedule_total_gas_spent` is the pre-refund total, and `replay_outcome` is
derived from the two success flags and `min_multiplier_to_succeed`.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import time
from collections.abc import Callable, Iterator
from decimal import Decimal
from pathlib import Path

import numpy as np
import pandas as pd

# --- Paths ----------------------------------------------------------------------

BLOCK_SIM_DIR = Path(__file__).resolve().parent.parent
SECRETS_PATH = BLOCK_SIM_DIR / "secrets.json"
DATA_DIR = BLOCK_SIM_DIR / "data"

# --- Connection -----------------------------------------------------------------

CLICKHOUSE_HOST = "clickhouse.xatu.ethpandaops.io"
CLICKHOUSE_PORT = 443
CLICKHOUSE_DATABASE = "default"

REPLAY_TABLE = "gas_analysis.gas_analysis_tx_gas_result"
CANONICAL_TX_TABLE = "default.canonical_execution_transaction"
EXECUTION_TX_TABLE = "default.execution_transaction"
META_NETWORK_NAME = "mainnet"

BLOCK_CHUNK = 5_000

# --- Pinned run -----------------------------------------------------------------

RUN_ID = "20260907T122124Z"
SIMULATOR_COMMIT = "5f520ed"
CHAIN_ID = 1
ANALYSIS_CONFIG_HASH = "0xaf08989bd9afb7230bf74365d93b4f328ae7dc142f83ce863eecabda4679f347"
SCHEDULE_NAME = "amsterdam"
SCHEDULE_CONFIG_HASH = "0xdeff11480216c4cc3d7bd296966ac8db219eba3bf466923dae562581f48082b2"
FIRST_BLOCK = 25_168_786
LAST_BLOCK = 25_319_985

PINNED_TOTALS = {
    "tx_count": 44_013_261,
    "block_count": 151_144,
    "execution_gas": 5_440_027_227_711,
    "state_gas": 3_830_377_616_460,
}

# `replay_outcome_summary.csv` of the run (release `run-20260907T122124Z` of
# misilva73/glamsterdam-gas-limit-sim), pinned so the check runs from this
# repository alone.
PINNED_OUTCOME_SUMMARY = {
    # outcome: (tx_count, execution_gas, state_gas, schedule_gas_used)
    "simulatable": (31_822_628, 3_173_262_745_300, 533_673_342_180, 3_496_914_393_760),
    "baseline_only_failure": (1_091, 550_847_822, 14_351_400, 483_459_052),
    "schedule_gas_rescuable": (11_081_893, 1_918_792_533_642, 3_265_572_851_730, 5_038_998_177_335),
    "schedule_halted_regardless": (314_219, 142_072_938_474, 6_490_520_100, 147_255_893_489),
    "both_failed": (793_430, 205_348_162_473, 24_626_551_050, 228_482_991_458),
}

REPLAY_OUTCOMES = tuple(PINNED_OUTCOME_SUMMARY)

# Transaction types whose priority fee is absent upstream (legacy, access list).
LEGACY_TX_TYPES = frozenset({0, 1})

INT64_MIN, INT64_MAX = -(2**63), 2**63 - 1

# --- Output contract (INTERFACES.md Section 1) ----------------------------------

JOINED_DTYPES = {
    "block_number": "int64",
    "tx_index": "int32",
    "tx_type": "int8",
    "replay_outcome": "category",
    "total_gas": "int64",
    "state_gas": "int64",
    "exec_raw": "int64",
    "floor_gas": "int64",
    "intrinsic_gas": "Int64",
    "exec_gas": "int64",
    "max_fee_per_gas": "float64",
    "max_priority_fee_per_gas": "float64",
    "is_create": "bool",
    "is_self": "bool",
    "value_pos": "bool",
    "n_input_bytes": "int32",
    "n_input_zero_bytes": "int32",
    "selector": "category",
    "to_address": "category",
    "n_al_addresses": "int32",
    "n_al_keys": "int32",
    "n_auth": "int16",
    "n_blobs": "int16",
    "size": "int32",
}
JOINED_COLUMNS = tuple(JOINED_DTYPES)


# --- Secrets and client ---------------------------------------------------------


def read_secrets(path: Path = SECRETS_PATH) -> dict:
    """Read the Xatu credentials. Never print or log the returned values."""
    path = Path(path)
    if not path.exists():
        raise FileNotFoundError(
            f"{path} not found; it must hold Xatu credentials as "
            '{"xatu_username": ..., "xatu_password": ...} (see secrets.example.json)'
        )
    secrets = json.loads(path.read_text())
    missing = [key for key in ("xatu_username", "xatu_password") if not secrets.get(key)]
    if missing:
        raise KeyError(f"{path} is missing required key(s): {', '.join(missing)}")
    return secrets


def clickhouse_client(secrets_path: Path = SECRETS_PATH):
    import clickhouse_connect

    secrets = read_secrets(secrets_path)
    return clickhouse_connect.get_client(
        host=CLICKHOUSE_HOST,
        port=CLICKHOUSE_PORT,
        secure=True,
        database=CLICKHOUSE_DATABASE,
        username=secrets["xatu_username"],
        password=secrets["xatu_password"],
    )


_CLIENT = None


def query_df(sql: str) -> pd.DataFrame:
    """The network seam: run one query, return a DataFrame.

    The client is created on first use, so a rerun served from the cache never
    reads the secrets or opens a connection.
    """
    global _CLIENT
    if _CLIENT is None:
        _CLIENT = clickhouse_client()
    return _CLIENT.query_df(sql)


# --- Chunks ---------------------------------------------------------------------


def block_chunks(
    first_block: int = FIRST_BLOCK, last_block: int = LAST_BLOCK, chunk: int = BLOCK_CHUNK
) -> Iterator[tuple[int, int]]:
    """Inclusive (lo, hi) chunks on the run's 5,000-block grid, clipped to the range.

    The grid starts at the run's first block, so the full range gives the
    simulator's chunks and a trial range gives sub-ranges of them.
    """
    if not FIRST_BLOCK <= first_block <= last_block <= LAST_BLOCK:
        raise ValueError(
            f"block range {first_block}-{last_block} is not inside the run's "
            f"{FIRST_BLOCK}-{LAST_BLOCK}"
        )
    start = FIRST_BLOCK + (first_block - FIRST_BLOCK) // chunk * chunk
    for lo in range(start, last_block + 1, chunk):
        yield max(lo, first_block), min(lo + chunk - 1, last_block)


# --- SQL ------------------------------------------------------------------------


def _quote(value: str) -> str:
    escaped = str(value).replace("\\", "\\\\").replace("'", "\\'")
    return f"'{escaped}'"


def replay_sql(lo: int, hi: int) -> str:
    """Replay rows of the pinned run, filtered on the primary-key prefix."""
    return f"""SELECT
    schedule_config_hash,
    block_number,
    block_hash,
    tx_index,
    tx_hash,
    tx_type,
    max_fee_per_gas,
    max_priority_fee_per_gas,
    baseline_success,
    schedule_success,
    schedule_gas_used,
    schedule_total_gas_spent,
    schedule_floor_gas,
    schedule_state_gas_spent,
    schedule_intrinsic_gas,
    min_multiplier_to_succeed
FROM {REPLAY_TABLE} FINAL
WHERE chain_id = {int(CHAIN_ID)}
  AND analysis_config_hash = {_quote(ANALYSIS_CONFIG_HASH)}
  AND schedule_name = {_quote(SCHEDULE_NAME)}
  AND block_number >= {int(lo)}
  AND block_number <= {int(hi)}
ORDER BY block_number, tx_index"""


def canonical_tx_sql(lo: int, hi: int) -> str:
    """Xatu enrichment, computed server-side so the `input` column is never downloaded.

    Always read with FINAL: without it the table holds duplicate rows for the
    same transaction (99,057,774 rows for 44,013,261 transactions in the run's
    range). `al_*_mismatch` flag rows where the stored access-list counts
    disagree with the arrays they summarise. Aliases never reuse a column name:
    ClickHouse substitutes aliases inside the same SELECT, so `... AS to_address`
    would turn `to_address IS NULL` into a test on the alias.
    """
    return f"""SELECT
    lower(transaction_hash) AS tx_hash,
    block_number,
    transaction_index,
    transaction_type,
    to_address IS NULL AS is_create,
    ifNull(lower(from_address) = lower(to_address), false) AS is_self,
    value > 0 AS value_pos,
    n_input_bytes,
    n_input_zero_bytes,
    if(n_input_bytes >= 4, lower(substring(input, 1, 10)), '') AS selector,
    lower(ifNull(to_address, '')) AS to_address_lower,
    ifNull(n_access_list_addresses, 0) AS n_al_addresses,
    arraySum(access_list_storage_key_counts) AS n_al_keys,
    ifNull(n_access_list_addresses, 0) != length(access_list_addresses)
        OR length(access_list_storage_key_counts) != length(access_list_addresses)
        AS al_addresses_mismatch,
    arraySum(access_list_storage_key_counts) != length(access_list_storage_keys)
        AS al_keys_mismatch,
    length(authorization_addresses) AS n_auth,
    length(blob_versioned_hashes) AS n_blobs
FROM {CANONICAL_TX_TABLE} FINAL
WHERE meta_network_name = {_quote(META_NETWORK_NAME)}
  AND block_number >= {int(lo)}
  AND block_number <= {int(hi)}
ORDER BY block_number, transaction_index"""


def execution_tx_sql(lo: int, hi: int) -> str:
    """Encoded transaction size by hash. Keyed by block hash, so it may hold
    rows of non-canonical blocks; the join keeps those of the replay's blocks."""
    return f"""SELECT
    lower(hash) AS tx_hash,
    block_number,
    lower(block_hash) AS block_hash_lower,
    position,
    type,
    size
FROM {EXECUTION_TX_TABLE} FINAL
WHERE meta_network_name = {_quote(META_NETWORK_NAME)}
  AND block_number >= {int(lo)}
  AND block_number <= {int(hi)}
ORDER BY block_number, position"""


SOURCES = {
    "replay": (REPLAY_TABLE, replay_sql),
    "canonical_tx": (CANONICAL_TX_TABLE, canonical_tx_sql),
    "execution_tx": (EXECUTION_TX_TABLE, execution_tx_sql),
}


# --- Cached fetch ---------------------------------------------------------------


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def cache_paths(cache_dir: Path, source: str, lo: int, hi: int) -> tuple[Path, Path]:
    stem = Path(cache_dir) / source / f"{source}_{lo}_{hi}"
    return stem.with_suffix(".parquet"), stem.with_suffix(".provenance.json")


def cached_query(
    source: str,
    lo: int,
    hi: int,
    cache_dir: Path = DATA_DIR / "cache",
    query_fn: Callable[[str], pd.DataFrame] | None = None,
) -> pd.DataFrame:
    """Return one chunk of `source`, from the cache when present, else fetched.

    A chunk is cached only once its parquet and provenance are both written; the
    provenance is written last, so an interrupted fetch leaves no valid entry. A
    cache entry whose query differs from today's query is refused rather than
    silently reused or replaced: delete it to refetch.
    """
    table, build_sql = SOURCES[source]
    sql = build_sql(lo, hi)
    parquet_path, provenance_path = cache_paths(cache_dir, source, lo, hi)

    if parquet_path.exists() and provenance_path.exists():
        provenance = json.loads(provenance_path.read_text())
        if provenance["query_sha256"] != sha256_text(sql):
            raise RuntimeError(
                f"cached {parquet_path.name} was fetched with a different query; "
                "delete it (and its provenance) to refetch"
            )
        return pd.read_parquet(parquet_path)

    query_fn = query_fn or query_df
    started = time.monotonic()
    frame = _bytes_to_str(query_fn(sql))
    seconds = time.monotonic() - started

    parquet_path.parent.mkdir(parents=True, exist_ok=True)
    provenance_path.unlink(missing_ok=True)
    tmp = parquet_path.with_suffix(".parquet.tmp")
    frame.to_parquet(tmp, index=False)
    tmp.replace(parquet_path)
    provenance = {
        "source": source,
        "table": table,
        "host": CLICKHOUSE_HOST,
        "query": sql,
        "query_sha256": sha256_text(sql),
        "chain_id": CHAIN_ID,
        "analysis_config_hash": ANALYSIS_CONFIG_HASH if source == "replay" else None,
        "schedule_name": SCHEDULE_NAME if source == "replay" else None,
        "schedule_config_hashes": _distinct(frame, "schedule_config_hash"),
        "meta_network_name": None if source == "replay" else META_NETWORK_NAME,
        "block_range": [int(lo), int(hi)],
        "observed_block_range": (
            [int(frame["block_number"].min()), int(frame["block_number"].max())]
            if len(frame) else None
        ),
        "row_count": int(len(frame)),
        "parquet_sha256": sha256_file(parquet_path),
        "fetched_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "fetch_seconds": round(seconds, 2),
    }
    provenance_path.write_text(json.dumps(provenance, indent=2) + "\n")
    return frame


def _bytes_to_str(frame: pd.DataFrame) -> pd.DataFrame:
    """ClickHouse `FixedString` columns arrive as bytes; store and compare them as text."""
    for column in frame.columns:
        if frame[column].dtype != object:
            continue
        non_null = frame[column].dropna()
        if not non_null.empty and isinstance(non_null.iloc[0], bytes):
            frame[column] = frame[column].map(lambda v: v.decode() if isinstance(v, bytes) else v)
    return frame


def _distinct(frame: pd.DataFrame, column: str) -> list | None:
    if column not in frame.columns:
        return None
    return sorted(str(v) for v in pd.unique(frame[column].dropna()))


# --- Replay rows: dtypes, gas dimensions, outcome (as the simulator) ------------


def as_int64(values, name: str = "value") -> pd.Series:
    """Exact conversion to int64 (UInt64 or U256 decimal strings); raise on overflow."""
    series = pd.Series(values)
    if series.isna().any():
        raise ValueError(f"{name} contains nulls; expected an integer for every row")
    if pd.api.types.is_bool_dtype(series.dtype):
        return series.astype("int64")
    if pd.api.types.is_integer_dtype(series.dtype):
        if len(series) and (int(series.max()) > INT64_MAX or int(series.min()) < INT64_MIN):
            raise OverflowError(f"{name} exceeds int64")
        return series.astype("int64")
    ints = series.map(_exact_int)
    if len(ints) and (ints.max() > INT64_MAX or ints.min() < INT64_MIN):
        raise OverflowError(f"{name} does not fit in int64")
    return pd.Series(ints.to_numpy(dtype=np.int64), index=series.index, name=series.name)


def _exact_int(value) -> int:
    if isinstance(value, (int, np.integer)) and not isinstance(value, bool):
        return int(value)
    if isinstance(value, str):
        return int(value.strip(), 10)
    if isinstance(value, Decimal) and value == value.to_integral_value():
        return int(value)
    if isinstance(value, float) and value.is_integer():
        return int(value)
    raise TypeError(f"cannot convert {value!r} to an exact integer")


def replay_outcome(frame: pd.DataFrame) -> pd.Series:
    """The simulator's outcome class (`replay_outcome` in its loader at 5f520ed)."""
    baseline_failed = frame["baseline_success"].astype("int64") != 1
    schedule_failed = frame["schedule_success"].astype("int64") != 1
    rescuable = schedule_failed & frame["min_multiplier_to_succeed"].notna()
    return pd.Series(
        np.select(
            [baseline_failed & schedule_failed, baseline_failed, rescuable, schedule_failed],
            ["both_failed", "baseline_only_failure", "schedule_gas_rescuable",
             "schedule_halted_regardless"],
            default="simulatable",
        ),
        index=frame.index,
    )


def prepare_replay(raw: pd.DataFrame) -> pd.DataFrame:
    """Replay rows with the contract's gas columns, the outcome and the join keys."""
    out = pd.DataFrame(index=raw.index)
    out["block_number"] = as_int64(raw["block_number"], "block_number")
    out["tx_index"] = as_int64(raw["tx_index"], "tx_index").astype("int32")
    out["tx_type"] = as_int64(raw["tx_type"], "tx_type").astype("int8")
    out["replay_outcome"] = replay_outcome(raw)
    out["total_gas"] = as_int64(raw["schedule_total_gas_spent"], "schedule_total_gas_spent")
    out["state_gas"] = as_int64(raw["schedule_state_gas_spent"], "schedule_state_gas_spent")
    out["exec_raw"] = out["total_gas"] - out["state_gas"]
    out["floor_gas"] = as_int64(raw["schedule_floor_gas"], "schedule_floor_gas")
    out["intrinsic_gas"] = pd.to_numeric(raw["schedule_intrinsic_gas"]).astype("Int64")
    out["exec_gas"] = np.maximum(out["exec_raw"], out["floor_gas"]).astype("int64")
    out["max_fee_per_gas"] = as_int64(raw["max_fee_per_gas"], "max_fee_per_gas").astype("float64")
    priority = raw["max_priority_fee_per_gas"]
    out["max_priority_fee_per_gas"] = np.nan
    present = priority.notna()
    out.loc[present, "max_priority_fee_per_gas"] = as_int64(
        priority[present], "max_priority_fee_per_gas"
    ).astype("float64")
    # Kept for the checks and the join; dropped from the joined output.
    out["schedule_gas_used"] = as_int64(raw["schedule_gas_used"], "schedule_gas_used")
    out["tx_hash"] = raw["tx_hash"].astype(str).str.lower()
    out["block_hash"] = raw["block_hash"].astype(str).str.lower()
    out["schedule_config_hash"] = raw["schedule_config_hash"].astype(str)
    return out.sort_values(["block_number", "tx_index"], ignore_index=True)


# --- Join -----------------------------------------------------------------------


def join_check(replay_hashes: pd.Series, enrich_hashes: pd.Series, name: str) -> dict:
    """Every replay hash must match exactly one enrichment row."""
    counts = enrich_hashes.value_counts()
    duplicated = counts[counts > 1]
    matched = replay_hashes.map(counts).fillna(0).astype("int64")
    result = {
        "source": name,
        "replay_rows": int(len(replay_hashes)),
        "enrichment_rows": int(len(enrich_hashes)),
        "duplicate_enrichment_hashes": int(len(duplicated)),
        "replay_rows_missing": int((matched == 0).sum()),
        "replay_rows_multiply_matched": int((matched > 1).sum()),
        "enrichment_rows_not_in_replay": int((~enrich_hashes.isin(replay_hashes)).sum()),
        "replay_hashes_duplicated": int(replay_hashes.duplicated().sum()),
    }
    result["passed"] = (
        result["replay_rows_missing"] == 0
        and result["replay_rows_multiply_matched"] == 0
        and result["replay_hashes_duplicated"] == 0
    )
    return result


def dedupe_execution_tx(sizes: pd.DataFrame, replay: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Keep the `execution_transaction` rows of the replay's (canonical) blocks,
    then one row per hash, deterministically (first by block, block hash, position)."""
    canonical_blocks = set(zip(replay["block_number"], replay["block_hash"]))
    in_canonical = pd.Series(
        [key in canonical_blocks for key in zip(sizes["block_number"], sizes["block_hash_lower"])],
        index=sizes.index, dtype=bool,
    )
    kept = sizes[in_canonical].sort_values(["tx_hash", "block_number", "block_hash_lower", "position"])
    duplicated = kept["tx_hash"].duplicated()
    report = {
        "rows_fetched": int(len(sizes)),
        "rows_off_canonical_blocks_dropped": int((~in_canonical).sum()),
        "duplicate_hash_rows_dropped": int(duplicated.sum()),
    }
    return kept[~duplicated], report


def join_chunk(
    replay: pd.DataFrame, canonical: pd.DataFrame, sizes: pd.DataFrame
) -> tuple[pd.DataFrame | None, dict]:
    """Join one chunk's replay rows to their enrichment and check it.

    Returns the joined frame in the contract's columns and dtypes, or None if a
    check failed, plus the check results.
    """
    sizes, dedupe = dedupe_execution_tx(sizes, replay)
    checks = {
        "canonical_tx_join": join_check(replay["tx_hash"], canonical["tx_hash"], "canonical_tx"),
        "execution_tx_join": join_check(replay["tx_hash"], sizes["tx_hash"], "execution_tx"),
        "execution_tx_dedupe": dedupe,
        "access_list_counts_match_arrays": {
            "address_mismatch_rows": int(canonical["al_addresses_mismatch"].astype(bool).sum()),
            "key_mismatch_rows": int(canonical["al_keys_mismatch"].astype(bool).sum()),
        },
    }
    al = checks["access_list_counts_match_arrays"]
    al["passed"] = al["address_mismatch_rows"] == 0 and al["key_mismatch_rows"] == 0
    if not (checks["canonical_tx_join"]["passed"] and checks["execution_tx_join"]["passed"]):
        return None, checks

    canonical = canonical.rename(
        columns={"block_number": "xatu_block_number", "to_address_lower": "to_address"}
    )
    joined = replay.merge(canonical, on="tx_hash", how="left", validate="one_to_one")
    joined = joined.merge(
        sizes[["tx_hash", "type", "size", "position"]], on="tx_hash", how="left",
        validate="one_to_one",
    )
    checks["position_agrees"] = _agreement(
        (joined["xatu_block_number"].astype("int64") == joined["block_number"])
        & (joined["transaction_index"].astype("int64") == joined["tx_index"])
        & (joined["position"].astype("int64") == joined["tx_index"])
    )
    checks["tx_type_agrees"] = _type_agreement(joined)
    return to_contract(joined), checks


def _agreement(agrees: pd.Series) -> dict:
    return {"mismatch_rows": int((~agrees).sum()), "passed": bool(agrees.all())}


def _type_agreement(joined: pd.DataFrame) -> dict:
    canonical_type = joined["transaction_type"].astype("int64")
    execution_type = joined["type"].astype("int64")
    replay_type = joined["tx_type"].astype("int64")
    bad = (canonical_type != replay_type) | (execution_type != replay_type)
    by_type = (
        pd.DataFrame({"replay": replay_type[bad], "canonical": canonical_type[bad],
                      "execution": execution_type[bad]})
        .value_counts().reset_index(name="rows").to_dict("records")
    )
    return {"mismatch_rows": int(bad.sum()), "mismatches_by_type": by_type,
            "passed": not bad.any()}


def to_contract(joined: pd.DataFrame) -> pd.DataFrame:
    """Select and cast the INTERFACES.md Section 1 columns, sorted by block and index."""
    out = joined.sort_values(["block_number", "tx_index"], ignore_index=True)
    out = out[list(JOINED_COLUMNS)].copy()
    for column, dtype in JOINED_DTYPES.items():
        if dtype == "bool":
            out[column] = out[column].astype("int64").astype(bool)
        elif dtype == "category":
            out[column] = out[column].astype(str).astype("category")
        else:
            out[column] = out[column].astype(dtype)
    return out


def check_dtypes(frame: pd.DataFrame) -> list[str]:
    """Differences between a frame's columns and dtypes and the contract (empty if none)."""
    problems = []
    if tuple(frame.columns) != JOINED_COLUMNS:
        problems.append(f"columns {list(frame.columns)} != {list(JOINED_COLUMNS)}")
    for column, dtype in JOINED_DTYPES.items():
        if column in frame.columns and str(frame[column].dtype) != dtype:
            problems.append(f"{column}: {frame[column].dtype} != {dtype}")
    return problems
