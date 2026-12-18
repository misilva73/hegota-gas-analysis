"""Step 1b: fetch the replay rows and the Xatu enrichment, check them, join them.

Run from `block-sim/`:

    ../.venv/bin/python scripts/s1b_fetch_data.py                       # full run range
    ../.venv/bin/python scripts/s1b_fetch_data.py --blocks 25300000 25300999   # trial

For each 5,000-block chunk it reads three cached sources (fetching only what is
not cached yet): the replay rows of the pinned run, `canonical_execution_transaction`
and `execution_transaction`. It joins them by `tx_hash` and writes
`data/joined/joined_{lo}_{hi}.parquet` in the columns of INTERFACES.md Section 1,
then checks the totals against the pinned run and writes `data/joined/MANIFEST.json`.
A trial range writes under `data/trial_{lo}_{hi}/` instead and skips the totals
checks, which only hold for the whole range.

Any failed check is recorded in the manifest (`"status": "failed"`) and the
script exits with status 1.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
import time
from collections import defaultdict
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from block_sim import clickhouse as ch  # noqa: E402

SUMMARY_CSV = Path(
    "/Users/maria/Documents/ef/PQ/eip-8483-spam-analysis/data/"
    "glamsterdam-sim-20260907T122124Z/output/20260907T122124Z/replay_outcome_summary.csv"
)
OUTCOME_COLUMNS = ("tx_count", "execution_gas", "state_gas", "schedule_gas_used")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--blocks", nargs=2, type=int, metavar=("LO", "HI"),
                        help="trial block range (inclusive), inside the run's range")
    parser.add_argument("--summary-csv", type=Path, default=SUMMARY_CSV,
                        help="the run's replay_outcome_summary.csv")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    first, last = args.blocks or (ch.FIRST_BLOCK, ch.LAST_BLOCK)
    full_range = (first, last) == (ch.FIRST_BLOCK, ch.LAST_BLOCK)
    root = ch.DATA_DIR if full_range else ch.DATA_DIR / f"trial_{first}_{last}"
    cache_dir, joined_dir = root / "cache", root / "joined"
    joined_dir.mkdir(parents=True, exist_ok=True)

    started = time.monotonic()
    totals = Totals()
    chunks, failures = [], []
    for lo, hi in ch.block_chunks(first, last):
        t0 = time.monotonic()
        replay = ch.prepare_replay(ch.cached_query("replay", lo, hi, cache_dir))
        canonical = ch.cached_query("canonical_tx", lo, hi, cache_dir)
        sizes = ch.cached_query("execution_tx", lo, hi, cache_dir)
        joined, checks = ch.join_chunk(replay, canonical, sizes)
        totals.add(replay)

        path = joined_dir / f"joined_{lo}_{hi}.parquet"
        if joined is not None:
            checks["dtypes"] = {"problems": ch.check_dtypes(joined)}
            checks["dtypes"]["passed"] = not checks["dtypes"]["problems"]
            joined.to_parquet(path, index=False)
            totals.add_joined(joined)
        else:
            path.unlink(missing_ok=True)
        failed = [name for name, check in checks.items() if check.get("passed") is False]
        failures += [f"chunk {lo}-{hi}: {name}" for name in failed]
        chunks.append({
            "file": path.name if joined is not None else None,
            "block_range": [lo, hi],
            "rows": int(len(replay)),
            "blocks": int(replay["block_number"].nunique()),
            "checks": checks,
        })
        print(f"{lo}-{hi}: {len(replay):,} rows, {time.monotonic() - t0:.1f}s"
              + (f"  FAILED: {', '.join(failed)}" if failed else ""), flush=True)
        del replay, canonical, sizes, joined

    run_checks = totals.checks(full_range, first, last, args.summary_csv)
    failures += [name for name, check in run_checks.items() if check.get("passed") is False]

    manifest = {
        "status": "failed" if failures else "passed",
        "failures": failures,
        "written_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "seconds": round(time.monotonic() - started, 1),
        "run": {
            "run_id": ch.RUN_ID,
            "simulator_commit": ch.SIMULATOR_COMMIT,
            "chain_id": ch.CHAIN_ID,
            "analysis_config_hash": ch.ANALYSIS_CONFIG_HASH,
            "schedule_name": ch.SCHEDULE_NAME,
            "schedule_config_hash": ch.SCHEDULE_CONFIG_HASH,
        },
        "block_range": [first, last],
        "full_range": full_range,
        "columns": ch.JOINED_DTYPES,
        "checks": run_checks,
        "summary": totals.summary(),
        "chunks": chunks,
    }
    (joined_dir / "MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n")

    if failures:
        print("CHECKS FAILED:\n  " + "\n  ".join(failures), file=sys.stderr)
        return 1
    print(f"all checks passed; {totals.rows:,} rows in {len(chunks)} chunks")
    return 0


class Totals:
    """Sums accumulated chunk by chunk, so no chunk has to stay in memory."""

    def __init__(self):
        self.rows = 0
        self.blocks = 0
        self.min_block = None
        self.max_block = None
        self.execution_gas = 0
        self.state_gas = 0
        self.schedule_config_hashes = set()
        self.by_outcome = defaultdict(lambda: dict.fromkeys(OUTCOME_COLUMNS, 0))
        self.counts = defaultdict(int)
        self.by_type = defaultdict(int)
        self.null_intrinsic_by_outcome = defaultdict(int)
        self.null_priority_by_type = defaultdict(int)

    def add(self, replay: pd.DataFrame) -> None:
        if replay.empty:
            return
        self.rows += len(replay)
        self.blocks += replay["block_number"].nunique()  # chunks are disjoint
        lo, hi = int(replay["block_number"].min()), int(replay["block_number"].max())
        self.min_block = lo if self.min_block is None else min(self.min_block, lo)
        self.max_block = hi if self.max_block is None else max(self.max_block, hi)
        self.execution_gas += int(replay["exec_gas"].sum())
        self.state_gas += int(replay["state_gas"].sum())
        self.schedule_config_hashes |= set(replay["schedule_config_hash"].unique())
        grouped = replay.assign(tx_count=1, execution_gas=replay["exec_gas"]).groupby(
            "replay_outcome")[list(OUTCOME_COLUMNS)].sum()
        for outcome, row in grouped.iterrows():
            for column in OUTCOME_COLUMNS:
                self.by_outcome[outcome][column] += int(row[column])
        for outcome, n in replay.loc[replay["intrinsic_gas"].isna(), "replay_outcome"].value_counts().items():
            self.null_intrinsic_by_outcome[outcome] += int(n)
        nulls = replay.loc[replay["max_priority_fee_per_gas"].isna(), "tx_type"].value_counts()
        for tx_type, n in nulls.items():
            self.null_priority_by_type[int(tx_type)] += int(n)

    def add_joined(self, joined: pd.DataFrame) -> None:
        for tx_type, n in joined["tx_type"].value_counts().items():
            self.by_type[int(tx_type)] += int(n)
        self.counts["is_create"] += int(joined["is_create"].sum())
        self.counts["is_self"] += int(joined["is_self"].sum())
        self.counts["value_pos"] += int(joined["value_pos"].sum())
        self.counts["empty_calldata"] += int((joined["n_input_bytes"] == 0).sum())
        self.counts["short_calldata_1_to_3_bytes"] += int(joined["n_input_bytes"].between(1, 3).sum())
        self.counts["with_access_list"] += int((joined["n_al_addresses"] > 0).sum())
        self.counts["with_authorizations"] += int((joined["n_auth"] > 0).sum())
        self.counts["with_blobs"] += int((joined["n_blobs"] > 0).sum())
        self.counts["floor_binds"] += int((joined["floor_gas"] > joined["exec_raw"]).sum())

    def checks(self, full_range: bool, first: int, last: int, summary_csv: Path) -> dict:
        checks = {
            "single_schedule_config_hash": {
                "observed": sorted(self.schedule_config_hashes),
                "passed": self.schedule_config_hashes == {ch.SCHEDULE_CONFIG_HASH},
            },
            "observed_block_range": {
                "observed": [self.min_block, self.max_block],
                "passed": full_range is False or [self.min_block, self.max_block] == [first, last],
            },
        }
        if not full_range:
            checks["pinned_totals"] = {"skipped": "trial range; totals only hold for the full range"}
            return checks
        observed = {"tx_count": self.rows, "block_count": self.blocks,
                    "execution_gas": self.execution_gas, "state_gas": self.state_gas}
        checks["pinned_totals"] = {
            "observed": observed, "pinned": ch.PINNED_TOTALS,
            "passed": observed == ch.PINNED_TOTALS,
        }
        pinned_outcomes = {
            outcome: dict(zip(OUTCOME_COLUMNS, values))
            for outcome, values in ch.PINNED_OUTCOME_SUMMARY.items()
        }
        observed_outcomes = {o: dict(self.by_outcome.get(o, dict.fromkeys(OUTCOME_COLUMNS, 0)))
                             for o in ch.REPLAY_OUTCOMES}
        checks["pinned_outcome_summary"] = {
            "observed": observed_outcomes,
            "unexpected_outcomes": sorted(set(self.by_outcome) - set(ch.REPLAY_OUTCOMES)),
            "passed": observed_outcomes == pinned_outcomes
            and set(self.by_outcome) <= set(ch.REPLAY_OUTCOMES),
        }
        checks["replay_outcome_summary_csv"] = csv_check(summary_csv, observed_outcomes)
        return checks

    def summary(self) -> dict:
        return {
            "rows": self.rows,
            "blocks_with_rows": self.blocks,
            "execution_gas": self.execution_gas,
            "state_gas": self.state_gas,
            "by_outcome": {o: dict(v) for o, v in self.by_outcome.items()},
            "rows_by_tx_type": dict(sorted(self.by_type.items())),
            "counts": dict(self.counts),
            "null_intrinsic_gas_by_outcome": dict(self.null_intrinsic_by_outcome),
            "null_max_priority_fee_by_tx_type": dict(sorted(self.null_priority_by_type.items())),
        }


def csv_check(path: Path, observed: dict) -> dict:
    """Compare the per-outcome sums with the run's own `replay_outcome_summary.csv`."""
    if not path.exists():
        return {"path": str(path), "passed": False, "error": "file not found"}
    table = pd.read_csv(path, index_col="replay_outcome")
    mismatches = []
    for outcome in table.index.union(list(observed)):
        for column in OUTCOME_COLUMNS:
            want = int(table.loc[outcome, column]) if outcome in table.index else 0
            got = observed.get(outcome, {}).get(column, 0)
            if want != got:
                mismatches.append({"outcome": outcome, "column": column, "csv": want, "observed": got})
    return {"path": str(path), "mismatches": mismatches, "passed": not mismatches}


if __name__ == "__main__":
    sys.exit(main())
