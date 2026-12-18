"""Step 3a (PLAN.md Section 5): static check on today's blocks.

Reprices every source block exactly as it was mined (spec FrameParams) and writes

- results/s3a_static_blocks.parquet: per source block block_number, n_tx, E, S, E_pq, S_pq, bytes, bytes_pq;
- results/s3a_static_summary.csv: baseline vs PQ distributions (median, p90, p99) of E, S, max(E, S), the share
  of blocks above the target and the limit (200M and the other gas limits of inputs/scenarios.json), the binding
  dimension, bytes against EIP-7934's MAX_RLP_BLOCK_SIZE, and the work that would wait;
- results/s3a_static_checks.json: coverage (chunks, blocks, transactions), the check that the block sums equal
  the class totals of block_sim.classes.build_classes (and the anchors E0, S0 on the full set), headline numbers;
- inputs/kappa_pq.json, through scripts.s1e_calibration.write_kappa_pq, from the per-block PQ gas (and the
  baseline per-block gas for comparison).

Run from block-sim/:  ../.venv/bin/python scripts/s3a_static.py
"""

from __future__ import annotations

import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from block_sim import classes as C  # noqa: E402
from block_sim import static as ST  # noqa: E402
from block_sim.clickhouse import PINNED_TOTALS  # noqa: E402
from block_sim.inputs import load_references, load_scenarios  # noqa: E402
from block_sim.repricing import FrameParams  # noqa: E402
from scripts.s1e_calibration import KAPPA_PQ_PATH, kappa_pq, write_kappa_pq  # noqa: E402

RESULTS = ROOT / "results"
FLOOR_RULES = ("P1", "P2", "P3")


def add_kappa_by_floor_rule(kap: dict, blocks, params: FrameParams) -> dict:
    """Add `by_floor_rule` (kappa' per proof-byte pricing rule, from per-block sums repriced under each rule)
    to inputs/kappa_pq.json. The top-level kappa_pq stays the spec (P1) value, so inputs.load_kappa_pq is unchanged.
    The other FrameParams fields keep their spec values (P3 at the default p3_floor_per_byte)."""
    by = {}
    for rule in FLOOR_RULES:
        if rule == params.floor_rule:
            b = blocks
        else:
            b = ST.block_sums(C.load_tx(FrameParams(**{**params.__dict__, "floor_rule": rule})))
        by[rule] = kappa_pq(b["E_pq"].to_numpy(), b["S_pq"].to_numpy())
    if abs(by[params.floor_rule] - kap["kappa_pq"]) > 1e-12:
        raise ValueError("kappa' of the spec rule does not match the top-level value")
    kap["by_floor_rule"] = by
    kap["by_floor_rule_note"] = ("kappa' recomputed from source blocks repriced under each proof-byte pricing rule (P3 at "
                                 f"p3_floor_per_byte = {FrameParams().p3_floor_per_byte}); s1f uses the value matching each cell's "
                                 "rule. Added by scripts/s3a_static.py after write_kappa_pq.")
    KAPPA_PQ_PATH.write_text(json.dumps(kap, indent=2) + "\n")
    return kap


def anchor_check(tx: C.TxArrays) -> dict:
    """Totals against the pinned run totals and the anchors E0, S0 (full set only); partial totals otherwise."""
    refs = load_references()
    E = int(round(float(np.sum(tx.e, dtype=np.float64))))
    S = int(round(float(np.sum(tx.s, dtype=np.float64))))
    out = dict(exec_gas_total=E, state_gas_total=S, n_tx=tx.n_tx, n_blocks=tx.n_blocks, E0_partial=E / tx.n_blocks,
               S0_partial=S / tx.n_blocks, complete=tx.complete)
    if tx.complete:
        out.update(pinned=PINNED_TOTALS, exec_eq_pinned=E == PINNED_TOTALS["execution_gas"], state_eq_pinned=S == PINNED_TOTALS["state_gas"],
                   E0_anchor=refs.anchors.E0, S0_anchor=refs.anchors.S0, E0_rel_err=abs(E / tx.n_blocks / refs.anchors.E0 - 1),
                   S0_rel_err=abs(S / tx.n_blocks / refs.anchors.S0 - 1))
        out["pass"] = bool(out["exec_eq_pinned"] and out["state_eq_pinned"])
    else:
        out["note"] = ("partial data: E0, S0 of demand_anchors.json are full-trace values and are not compared; the per-block means "
                       "above are over the chunks read only")
        out["E0_anchor_full_trace"], out["S0_anchor_full_trace"] = refs.anchors.E0, refs.anchors.S0
    return out


def main() -> None:
    t0 = time.perf_counter()
    params = FrameParams()
    tx, t_load = C.timed_load(params)
    cov = tx.coverage()
    print(f"loaded {tx.n_tx:,} transactions in {tx.n_blocks:,} blocks from {cov['n_chunks']} chunks in {t_load:.1f} s "
          f"({t_load / tx.n_tx * 1e6:.3f} s per million rows); complete={tx.complete}")

    blocks = ST.block_sums(tx)
    RESULTS.mkdir(exist_ok=True)
    blocks.to_parquet(RESULTS / "s3a_static_blocks.parquet", index=False)

    sc = load_scenarios()
    limits = tuple(int(g) for g in sc["axes"]["gas_limit"]["values"])
    summ = ST.summarise(blocks, gas_limits=limits)
    for k_, v in (("n_blocks", tx.n_blocks), ("n_tx", tx.n_tx), ("n_chunks", cov["n_chunks"]), ("complete", tx.complete)):
        summ[k_] = v
    summ.to_csv(RESULTS / "s3a_static_summary.csv", index=False)

    # Block sums against the class totals (any K: the totals do not depend on it), and the anchors.
    class_checks = {}
    for K in (1, 3):
        dc = C.build_classes(tx, K)
        class_checks[f"K{K}"] = ST.class_total_check(blocks, tx, dc)
    anchors = anchor_check(tx)

    prov = dict(coverage=cov, frame_params=params.__dict__, source="scripts/s3a_static.py (results/s3a_static_blocks.parquet)")
    kap = write_kappa_pq(blocks["E_pq"].to_numpy(), blocks["S_pq"].to_numpy(), E_base_blocks=blocks["E"].to_numpy(),
                         S_base_blocks=blocks["S"].to_numpy(), provenance=prov)
    kap = add_kappa_by_floor_rule(kap, blocks, params)

    s = summ.set_index(["regime", "metric", "stat"])["value"]
    head = {}
    for r in ("baseline", "pq"):
        head[r] = {m: {q: s[(r, m, q)] for q in ("median", "p90", "p99")} for m in ("E", "S", "max_E_S", "bytes")}
        head[r].update(share_above_target=s[(r, "above_target_G200M", "share_blocks")], share_above_limit=s[(r, "above_limit_G200M", "share_blocks")],
                       share_exec_binds=s[(r, "binding", "share_exec_binds")],
                       wait_share_of_work_in_over_limit_blocks=s[(r, "wait_G200M", "share_of_work_in_over_limit_blocks")],
                       wait_share_of_all_work=s[(r, "wait_G200M", "share_of_all_work")],
                       share_blocks_above_byte_cap_with_allowance=s[(r, "bytes_vs_cap", "share_blocks_above_cap_with_allowance")])
    checks = dict(
        generated_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), script="scripts/s3a_static.py", coverage=cov,
        n_empty_block_numbers_in_chunks=int(sum(int(c.split("_")[1]) - int(c.split("_")[0]) + 1 for c in cov["chunks"]) - tx.n_blocks),
        frame_params=params.__dict__, gas_limit=ST.GAS_LIMIT, target=ST.TARGET,
        block_size_cap=dict(constant="MAX_RLP_BLOCK_SIZE", value=ST.MAX_RLP_BLOCK_SIZE, source="EIP-7934 (Final), ethereum/EIPs master eip-7934.md: "
                            "MAX_RLP_BLOCK_SIZE = MAX_BLOCK_SIZE - SAFETY_MARGIN = 10,485,760 - 2,097,152",
                            compared="sum of the block's encoded transaction sizes (bytes), and the same plus an allowance of "
                                     f"{ST.BLOCK_OVERHEAD_BYTES} bytes per block and {ST.TX_WRAPPER_BYTES} bytes per transaction for the header, "
                                     "withdrawals, ommers, list prefixes and typed-transaction wrappers; the EIP-7928 block access list is "
                                     "not part of the RLP block"),
        class_total_check=class_checks, anchor_check=anchors, kappa_pq=kap, headline=head,
        load_tx_seconds=t_load, load_tx_seconds_per_million_rows=t_load / tx.n_tx * 1e6, runtime_seconds=time.perf_counter() - t0)
    (RESULTS / "s3a_static_checks.json").write_text(json.dumps(checks, indent=2, default=float) + "\n")

    for r in ("baseline", "pq"):
        h = head[r]
        print(f"{r:8s} E median/p90/p99 {h['E']['median'] / 1e6:6.1f}/{h['E']['p90'] / 1e6:6.1f}/{h['E']['p99'] / 1e6:6.1f}M  "
              f"S {h['S']['median'] / 1e6:5.1f}/{h['S']['p90'] / 1e6:5.1f}/{h['S']['p99'] / 1e6:5.1f}M  above target {h['share_above_target']:.3f}  "
              f"above limit {h['share_above_limit']:.4f}  exec binds {h['share_exec_binds']:.3f}  bytes median {h['bytes']['median'] / 1e3:.0f} KB")
    print(f"kappa' = {kap['kappa_pq']:.4f} (baseline source blocks {kap['kappa_base_source_blocks']:.4f}); by floor rule "
          + ", ".join(f"{r} {v:.4f}" for r, v in kap["by_floor_rule"].items()))
    ok = all(c["pass"] for c in class_checks.values()) and anchors.get("pass", True)
    print(f"class totals check {'PASS' if ok else 'FAIL'}; anchors {'compared' if tx.complete else 'not compared (partial data)'}")
    if not ok:
        raise SystemExit("static check: block sums do not match the class totals")


if __name__ == "__main__":
    main()
