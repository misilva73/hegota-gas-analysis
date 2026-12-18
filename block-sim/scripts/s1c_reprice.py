"""Step 1c (PLAN.md Section 12): reprice every transaction as a leanSPHINCS frame transaction and check it.

For every joined chunk data/joined/joined_{lo}_{hi}.parquet this writes
data/reprice/components_{lo}_{hi}.parquet (block_sim.repricing.components), then runs the PLAN.md
Section 4.3 checks over all chunks found and writes:

- inputs/repricing_summary.csv: counts, shares, gas and bytes by transaction type, for creations, and in total,
  baseline against PQ (default FrameParams: spec P1, v = 5,000, 5,682 proof bytes).
- inputs/repricing_checks.json: identity counts, fixture and hand checks, floor-branch consistency, creations,
  over-cap counts, totals and per-block statistics, the Section 2 sanity slice, frame_gas runtime, the chunks
  covered, and every place where the spec differs from PLAN.md.

Run from block-sim/:  ../.venv/bin/python scripts/s1c_reprice.py [--joined DIR] [--skip-existing]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from block_sim import repricing as rp  # noqa: E402

JOINED = ROOT / "data" / "joined"
REPRICE = ROOT / "data" / "reprice"
SUMMARY = ROOT / "inputs" / "repricing_summary.csv"
CHECKS = ROOT / "inputs" / "repricing_checks.json"

FULL_RANGE = (25_168_786, 25_319_985)
FULL_BLOCKS = 151_144
FULL_ROWS = 44_013_261
SANITY = (25_300_000, 25_303_999)  # PLAN.md Section 2 rough-sizing slice
CALLDATA_BINS = [-1, 0, 4, 68, 260, 1_000, 10_000, 100_000, 10**9]
CALLDATA_LABELS = ["0", "1-4", "5-68", "69-260", "261-1k", "1k-10k", "10k-100k", ">100k"]

SPEC_VS_PLAN = [
    {"topic": "Creation extra gas",
     "plan": "about 3,100 + 12w + floor(w^2/512) plus the salt's data cost, with ~100 gas of factory execution assumed",
     "spec": "The EIP-7997 factory's success path costs exactly 81 gas of static opcodes; memory covers max(w, 1) words "
             "because MSTORE writes the returned address at offset 0. Extra = 3,081 + 12w + floor(m^2/512) + 3(m - w), "
             "m = max(w, 1), plus the salt (32 zero bytes: 128 intrinsic, 2,048 floor).",
     "used": "spec"},
    {"topic": "Value-bearing creations",
     "plan": "PLAN.md's I' charges 6,000 when value > 0, but lists no value charge among the creation extras",
     "spec": "A legacy creation pays no TX_VALUE_COST (Amsterdam calculate_intrinsic_cost). As a frame transaction the "
             "SENDER frame targets the factory, an explicit address other than the sender, so value > 0 costs 6,000 "
             "(EIP-8141 value_cost; the factory forwards CALLVALUE to CREATE2).",
     "used": "spec"},
    {"topic": "Self-transfers",
     "plan": "I' charges 6,000 * [value > 0]",
     "spec": "The SENDER frame's target is null (resolves to the sender), so no TX_VALUE_COST (value_cost requires an "
             "explicit target other than tx.sender) and a warm entry of 100 gas inside the frame. Legacy charged 0.",
     "used": "spec"},
    {"topic": "Target access",
     "plan": "3,000 cold or 100 warm inside the frame, counted once",
     "spec": "Same. Frame targets that are warm at frame start are tx.sender, the coinbase and the precompiles "
             "(bogota frame_interpreter.execute_frame). Legacy charged an unconditional 3,000 for any non-self "
             "recipient. Precompile targets are charged 100; coinbase targets cannot be identified from the joined "
             "columns and are charged 3,000.",
     "used": "spec"},
    {"topic": "EIP-7702 authorizations",
     "plan": "EIP-7702 transactions keep their authorizations",
     "spec": "EIP-8141 frame transactions carry no authorization list (Rationale: No authorization list); the only "
             "delegation path is the default code's set-delegate operation, for tx.sender alone and authorised by a "
             "secp256k1 claim. Not spec: we keep each authorization as if carried, charging the legacy "
             "EXECUTION_PER_AUTH_BASE_COST (7,816) in I', its runtime and state charges in the unchanged body and "
             "s_i, and 101 bytes per authorization in size_pq. Authorization bytes are not in F' (they are not frames).",
     "used": "plan (counterfactual, recorded)"},
    {"topic": "Access lists",
     "plan": "dropped",
     "spec": "EIP-8141 has no access list. Assumed consequence: every listed address and key is accessed once by the "
             "body, which now pays the cold surcharge (2,900 per address, 2,000 per key, equal to the legacy "
             "per-entry charges); the access-list data surcharge (16 * (80 per address + 128 per key)) disappears. "
             "This is an upper bound on the body increase (an entry that was never used, or was the target or the "
             "sender, adds nothing).",
     "used": "spec"},
    {"topic": "SENDER frame encoding",
     "plan": "F' over mode, target, gas limit, value, data",
     "spec": "A frame is [mode, flags, target, [execution, state], value, data]: the state limit is encoded too. "
             "The SENDER frame's limits are its execution (tightest, = gas used) and s_i; a zero value encodes as "
             "one byte and a nonzero one as 9 bytes (8-byte amount assumed: the data only has value > 0).",
     "used": "spec"},
    {"topic": "Claim header",
     "plan": "c(proof header) at 4/16 pricing",
     "spec": "key = keccak256(pk) (32 bytes, priced nonzero: 512) and msg = 32 zero bytes, which stands for the "
             "signature hash (msg cannot hold the hash itself since it is covered by it): 128. Header = 640 gas.",
     "used": "spec"},
    {"topic": "Floor rule and settlement",
     "plan": "e' = max(I' + l_proof + v + b, F'), s' = s",
     "spec": "Same: block_execution_gas = max(gas_used_before_refund - tx_state_gas, calldata_floor_gas); state gas is "
             "never absorbed into the floor. P2/P3 are not spec (PLAN.md Section 8).",
     "used": "spec"},
    {"topic": "Proof-frame limit",
     "plan": "21,300 charged in full",
     "spec": "21,300 = LEANSPHINCS verifier 21,200 + warm entry 100 (protocol verifiers are prewarmed in the proof "
             "frame's own access sets); charged in full.",
     "used": "spec"},
]


def chunk_bounds(p: Path) -> tuple[int, int]:
    m = re.match(r"joined_(\d+)_(\d+)\.parquet$", p.name)
    return int(m.group(1)), int(m.group(2))


def shape_rows() -> pd.DataFrame:
    """The five hand-checked shapes as joined-schema rows (exec_raw etc. are illustrative)."""
    def row(n, z, x, s=0, create=False, value=False, to="0x" + "22" * 20, tx_type=2):
        tok = z + 4 * (n - z)
        if create:
            rec = 12000 + 2 * ((n + 31) // 32)
        else:
            rec = 3000 + 6000 * value
        i = 12000 + rec + 4 * tok
        f = 12000 + (12000 if create else 3000 + 6000 * value) + 64 * n
        return dict(block_number=0, tx_index=0, tx_type=tx_type, replay_outcome="simulatable", total_gas=x + s,
                    state_gas=s, exec_raw=x, floor_gas=f, intrinsic_gas=i, exec_gas=max(x, f), max_fee_per_gas=2e9,
                    max_priority_fee_per_gas=1e8, is_create=create, is_self=False, value_pos=value, n_input_bytes=n,
                    n_input_zero_bytes=z, selector="", to_address="" if create else to, n_al_addresses=0,
                    n_al_keys=0, n_auth=0, n_blobs=0, size=0)
    shapes = {
        "transfer": row(0, 0, 21_000, value=True),
        "erc20_transfer": row(68, 36, 45_000),
        "swap": row(260, 150, 150_000, s=97_920, value=True),
        "creation": row(5000, 1500, 1_200_000, s=3_000_000, create=True),
        "large_calldata": row(120_000, 20_000, 2_000_000),
    }
    df = pd.DataFrame(list(shapes.values()), index=list(shapes))
    df["intrinsic_gas"] = df["intrinsic_gas"].astype("Int64")
    for c in ("replay_outcome", "selector", "to_address"):
        df[c] = df[c].astype("category")
    return df


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--joined", type=Path, default=JOINED)
    ap.add_argument("--skip-existing", action="store_true", help="reuse components files already written")
    args = ap.parse_args()

    chunks = sorted(args.joined.glob("joined_*.parquet"), key=lambda p: chunk_bounds(p)[0])
    if not chunks:
        sys.exit(f"no joined chunks in {args.joined}")
    REPRICE.mkdir(parents=True, exist_ok=True)
    params = rp.FrameParams()

    by_type, blocks, bins_rows, ratio_parts = [], [], [], []
    ident = []
    t_comp = t_fg = 0.0
    n_rows_total = 0
    for p in chunks:
        lo, hi = chunk_bounds(p)
        out = REPRICE / f"components_{lo}_{hi}.parquet"
        df = pd.read_parquet(p)
        t0 = time.perf_counter()
        if args.skip_existing and out.exists():
            comp = pd.read_parquet(out)
        else:
            comp = rp.components(df)
            comp.to_parquet(out, index=False)
        t_comp += time.perf_counter() - t0
        t0 = time.perf_counter()
        fg = rp.frame_gas(comp, params)
        t_fg += time.perf_counter() - t0
        lg = rp.legacy_gas(comp)
        n_rows_total += len(df)

        # ---- identity, by tx_type
        has_i = df["intrinsic_gas"].notna().to_numpy()
        i_rep = df["intrinsic_gas"].fillna(-1).to_numpy(np.int64)
        d = pd.DataFrame({
            "tx_type": df["tx_type"].to_numpy(),
            "rows": 1,
            "intrinsic_null": ~has_i,
            "intrinsic_mismatch": has_i & (lg["intrinsic_legacy"].to_numpy() != i_rep),
            "floor_mismatch": lg["floor_legacy"].to_numpy() != df["floor_gas"].to_numpy(),
            "exec_raw_mismatch": lg["exec_raw_legacy"].to_numpy() != df["exec_raw"].to_numpy(),
            "exec_gas_mismatch": lg["exec_gas_legacy"].to_numpy() != df["exec_gas"].to_numpy(),
            "exec_gas_not_max": df["exec_gas"].to_numpy() != np.maximum(df["exec_raw"], df["floor_gas"]).to_numpy(),
            "negative_body": comp["body_gas"].to_numpy() < 0,
            "legacy_invalid": comp["legacy_invalid"].to_numpy(),
        })
        ident.append(d.groupby("tx_type").sum())
        bad = d.drop(columns=["tx_type", "rows", "legacy_invalid"]).any(axis=1).to_numpy()
        if bad.any():
            ex = df.loc[bad].head(5)
            print(f"  {p.name}: {bad.sum()} identity rows flagged; first: {ex[['block_number', 'tx_index', 'tx_type']].to_dict('records')}")

        # ---- per-transaction aggregates
        e = comp["exec_gas"].to_numpy(np.int64)
        s = comp["state_gas"].to_numpy(np.int64)
        e2 = fg["exec_gas_pq"].to_numpy(np.int64)
        base_floor = df["floor_gas"].to_numpy() > df["exec_raw"].to_numpy()
        t = pd.DataFrame({
            "tx_type": df["tx_type"].to_numpy(), "is_create": comp["is_create"].to_numpy(),
            "n_tx": 1, "sum_e": e, "sum_s": s, "sum_e_pq": e2, "sum_s_pq": fg["state_gas_pq"].to_numpy(),
            "floor_binds": base_floor, "floor_binds_pq": fg["floor_binds_pq"].to_numpy(),
            "over_tx_cap": fg["over_tx_cap"].to_numpy(), "sum_size": df["size"].to_numpy(np.int64),
            "sum_size_pq": fg["size_pq"].to_numpy(), "intrinsic_null": ~has_i,
            "with_access_list": (df["n_al_addresses"].to_numpy() > 0),
            "sum_create_extra": comp["create_extra"].to_numpy(), "sum_al_body_extra": comp["al_body_extra"].to_numpy(),
        })
        by_type.append(t.groupby(["tx_type", "is_create"]).sum())
        blk = pd.DataFrame({"block_number": comp["block_number"].to_numpy(), "n_tx": 1, "E": e, "S": s, "E_pq": e2,
                            "S_pq": fg["state_gas_pq"].to_numpy(), "bytes": df["size"].to_numpy(np.int64),
                            "bytes_pq": fg["size_pq"].to_numpy(), "n_floor_pq": fg["floor_binds_pq"].to_numpy(),
                            "n_floor": base_floor})
        blocks.append(blk.groupby("block_number").sum())

        # ---- floor-branch consistency: model vs a prediction from calldata length and x_i alone
        n = df["n_input_bytes"].to_numpy(np.int64)
        x = df["exec_raw"].to_numpy(np.int64)
        overhead = 36  # SENDER frame bytes besides calldata: header, mode, flags, target, limits, value, data prefix
        thresh = (rp.FRAME_BASE + rp.FLOOR_PER_BYTE * (rp.proof_frame_len(params) + rp.verify_frame_len(params) + overhead)
                  - rp.fixed_intrinsic(params) - params.proof_limit - params.verify_gas + rp.TX_BASE)
        predicted = x < thresh + rp.FLOOR_PER_BYTE * n
        bins_rows.append(pd.DataFrame({
            "calldata_bin": pd.cut(n, CALLDATA_BINS, labels=CALLDATA_LABELS), "n_tx": 1,
            "floor_binds": base_floor, "floor_binds_pq": fg["floor_binds_pq"].to_numpy(), "predicted_pq": predicted,
            "switch_to_floor": fg["floor_binds_pq"].to_numpy() & ~base_floor,
        }).groupby("calldata_bin", observed=False).sum())

        # ---- per-tx ratios (kept compact for quantiles)
        is_transfer = (n == 0) & df["value_pos"].to_numpy() & ~comp["is_create"].to_numpy() & ~comp["is_self"].to_numpy()
        ratio_parts.append(pd.DataFrame({
            "e": e.astype(np.float32), "e_pq": e2.astype(np.float32),
            "ratio": np.where(e > 0, e2 / np.maximum(e, 1), np.nan).astype(np.float32), "transfer": is_transfer,
            "in_sanity": (comp["block_number"].to_numpy() >= SANITY[0]) & (comp["block_number"].to_numpy() <= SANITY[1]),
        }))
        print(f"{p.name}: {len(df):,} rows")

    # ------------------------------------------------------------------ assemble
    ident = pd.concat(ident).groupby(level=0).sum()
    bt = pd.concat(by_type).groupby(level=[0, 1]).sum()
    blocks = pd.concat(blocks).groupby(level=0).sum()
    bins = pd.concat(bins_rows).groupby(level=0, observed=False).sum()
    ratios = pd.concat(ratio_parts, ignore_index=True)

    # Summary by type, creations, total.
    def summarise(g: pd.DataFrame, label: str) -> dict:
        s = g.sum(numeric_only=True)
        return {
            "group": label, "n_tx": int(s.n_tx), "share_tx": s.n_tx / bt["n_tx"].sum(),
            "sum_e": int(s.sum_e), "sum_s": int(s.sum_s), "sum_e_pq": int(s.sum_e_pq), "sum_s_pq": int(s.sum_s_pq),
            "share_e": s.sum_e / bt["sum_e"].sum(), "share_e_pq": s.sum_e_pq / bt["sum_e_pq"].sum(),
            "mean_e": s.sum_e / s.n_tx, "mean_e_pq": s.sum_e_pq / s.n_tx, "ratio_e": s.sum_e_pq / s.sum_e,
            "ratio_e_plus_s": (s.sum_e_pq + s.sum_s_pq) / (s.sum_e + s.sum_s),
            "floor_share": s.floor_binds / s.n_tx, "floor_share_pq": s.floor_binds_pq / s.n_tx,
            "n_over_tx_cap": int(s.over_tx_cap), "n_intrinsic_null": int(s.intrinsic_null),
            "n_with_access_list": int(s.with_access_list),
            "sum_size": int(s.sum_size), "sum_size_pq": int(s.sum_size_pq), "ratio_size": s.sum_size_pq / s.sum_size,
        }

    rows = [summarise(bt.xs(t, level=0), f"type_{t}") for t in sorted(bt.index.get_level_values(0).unique())]
    rows.append(summarise(bt.xs(True, level=1), "creations") if True in bt.index.get_level_values(1) else
                {"group": "creations", "n_tx": 0})
    rows.append(summarise(bt, "all"))
    summary = pd.DataFrame(rows)
    summary.to_csv(SUMMARY, index=False, float_format="%.6g")

    # Per-block statistics.
    def q(sr: pd.Series) -> dict:
        return {"mean": float(sr.mean()), "p50": float(sr.quantile(0.5)), "p90": float(sr.quantile(0.9)),
                "p99": float(sr.quantile(0.99)), "max": float(sr.max())}

    per_block = {k: q(blocks[k]) for k in ("n_tx", "E", "S", "E_pq", "S_pq", "bytes", "bytes_pq")}
    per_block["max_E_S"] = q(np.maximum(blocks.E, blocks.S))
    per_block["max_E_S_pq"] = q(np.maximum(blocks.E_pq, blocks.S_pq))

    # Section 2 sanity slice.
    sb = blocks.loc[(blocks.index >= SANITY[0]) & (blocks.index <= SANITY[1])]
    sanity: dict = {"blocks": [SANITY[0], SANITY[1]], "n_blocks_available": int(len(sb))}
    if len(sb):
        rs = ratios[ratios.in_sanity]
        sanity.update({
            "tx_per_block": float(sb.n_tx.mean()), "E_per_block": float(sb.E.mean()), "S_per_block": float(sb.S.mean()),
            "E_pq_per_block": float(sb.E_pq.mean()), "E_ratio": float(sb.E_pq.sum() / sb.E.sum()),
            "E_plus_S_pq_per_block": float((sb.E_pq + sb.S_pq).mean()),
            "floor_share": float(sb.n_floor.sum() / sb.n_tx.sum()), "floor_share_pq": float(sb.n_floor_pq.sum() / sb.n_tx.sum()),
            "e_pq_per_tx_p10_p50_p75": [float(v) for v in rs.e_pq.quantile([0.1, 0.5, 0.75])],
            "ratio_p10_p50_p75": [float(v) for v in rs.ratio.quantile([0.1, 0.5, 0.75])],
            "transfer_ratio_median": float(rs.ratio[rs.transfer].median()),
            "plan_section_2": {"E_per_block": 35.3e6, "E_pq_per_block": 142e6, "S_per_block": 26.0e6,
                               "floor_share": 0.028, "floor_share_pq": 0.956, "transfer_ratio": 18,
                               "e_pq_per_tx_p10_p50_p75": [393e3, 395e3, 395e3], "ratio_p10_p50_p75": [2.0, 9.8, 18.8]},
        })

    # Identity check.
    ident_out = {str(int(t)): {k: int(v) for k, v in r.items()} for t, r in ident.iterrows()}
    ident_tot = {k: int(v) for k, v in ident.sum().items()}

    # Fixture and hand checks through the vectorised code.
    p = params
    fixture_lens = [rp.proof_frame_len(p), int(rp.frame_rlp_len(0, 10000, 0, 0, 0, 3, 1)),
                    int(rp.frame_rlp_len(20, 5000, 0, 0, 0, 0, 2))]
    fixture = {"frame_lengths": fixture_lens, "floor_gas": int(rp.floor_from_bytes(sum(fixture_lens), p)),
               "expected_floor_gas": 384_672, "intrinsic_all_nonzero_key": rp.fixed_intrinsic(p),
               "expected_intrinsic": 104_977}
    fixture["pass"] = fixture["floor_gas"] == 384_672 and fixture_lens == [5781, 11, 31] and fixture["intrinsic_all_nonzero_key"] == 104_977
    sh = shape_rows()
    sc = rp.components(sh)
    sg = rp.frame_gas(sc, p)
    hand = {name: {"exec_gas": int(sh.exec_gas[name]), "intrinsic_legacy": int(sh.intrinsic_gas[name]),
                   "floor_legacy": int(sh.floor_gas[name]), "intrinsic_pq": int(sg.intrinsic_pq[name]),
                   "sender_exec": int(sc.sender_exec[name]), "sender_frame_len": int(sc.sender_frame_len[name]),
                   "floor_pq": int(sg.floor_pq[name]), "exec_gas_pq": int(sg.exec_gas_pq[name]),
                   "floor_binds_pq": bool(sg.floor_binds_pq[name]), "ratio": float(sg.exec_gas_pq[name] / sh.exec_gas[name])}
            for name in sh.index}

    # Floor branch consistency.
    nb = bins.n_tx.replace(0, np.nan)
    floor_branch = {
        "rule": "predicted: x_i < T + 64 * n_input_bytes, T = 12,000 + 64*(proof frame + VERIFY frame + 36 bytes) "
                "- fixed I' - proof limit - v + 12,000 (cold-target call, body unchanged)",
        "T": int(thresh),
        "share_floor_baseline": float(bins.floor_binds.sum() / bins.n_tx.sum()),
        "share_floor_pq": float(bins.floor_binds_pq.sum() / bins.n_tx.sum()),
        "share_predicted_pq": float(bins.predicted_pq.sum() / bins.n_tx.sum()),
        "share_switch_body_to_floor": float(bins.switch_to_floor.sum() / bins.n_tx.sum()),
        "by_calldata_bytes": {str(k): {"n_tx": int(r.n_tx), "floor_share": float(r.floor_binds / nb[k]),
                                       "floor_share_pq": float(r.floor_binds_pq / nb[k]),
                                       "predicted_pq": float(r.predicted_pq / nb[k])}
                              for k, r in bins.iterrows() if r.n_tx > 0},
    }

    # Creations.
    cr = summary.set_index("group").loc["creations"]
    creations = {k: (float(cr[k]) if isinstance(cr[k], (float, np.floating)) else int(cr[k]))
                 for k in ("n_tx", "share_tx", "sum_e", "sum_e_pq", "mean_e", "mean_e_pq", "ratio_e", "n_over_tx_cap")
                 if k in cr and pd.notna(cr[k])}
    creations["sum_create_extra"] = int(bt.xs(True, level=1).sum_create_extra.sum()) if True in bt.index.get_level_values(1) else 0

    # frame_gas runtime on all available rows at once.
    cols = ["sender_exec", "intrinsic_np", "sender_frame_len", "max_fee_per_gas", "max_priority_fee_per_gas",
            "state_gas", "size_np", "legacy_invalid"]
    allc = pd.concat([pd.read_parquet(REPRICE / f"components_{lo}_{hi}.parquet", columns=cols)
                      for lo, hi in (chunk_bounds(c) for c in chunks)], ignore_index=True)
    times = []
    for _ in range(3):
        t0 = time.perf_counter()
        rp.frame_gas(allc, params)
        times.append(time.perf_counter() - t0)
    runtime = {"rows": len(allc), "best_seconds": min(times), "seconds_per_million_rows": min(times) / len(allc) * 1e6,
               "extrapolated_seconds_44M": min(times) / len(allc) * FULL_ROWS,
               "components_seconds_total": t_comp, "frame_gas_seconds_in_loop": t_fg}
    del allc

    covered = sorted(chunk_bounds(c) for c in chunks)
    n_blocks = int(len(blocks))
    checks = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "script": "scripts/s1c_reprice.py",
        "params": {k: getattr(params, k) for k in params.__dataclass_fields__},
        "coverage": {"chunks": [f"{lo}_{hi}" for lo, hi in covered], "n_chunks": len(covered), "rows": n_rows_total,
                     "blocks": n_blocks, "complete": n_rows_total == FULL_ROWS and n_blocks == FULL_BLOCKS,
                     "expected_rows": FULL_ROWS, "expected_blocks": FULL_BLOCKS},
        "identity": {"total": ident_tot, "by_tx_type": ident_out,
                     "pass": all(ident_tot[k] == 0 for k in ("intrinsic_mismatch", "floor_mismatch", "exec_raw_mismatch",
                                                             "exec_gas_mismatch", "exec_gas_not_max")),
                     "null_intrinsic_rule": "I_i taken from the Amsterdam rule (intrinsic_rule); reported as intrinsic_null",
                     "legacy_invalid_rule": "rows whose Amsterdam intrinsic gas or floor exceeds 16,777,216 are invalid; the "
                                            "replay records zero gas (and zero floor) for them, which the reconstruction "
                                            "mirrors. They keep zero gas in the frame version and count as over_tx_cap."},
        "fixture": fixture,
        "hand_checks": hand,
        "floor_branch": floor_branch,
        "by_tx_type": summary.set_index("group").to_dict(orient="index"),
        "creations": creations,
        "over_tx_cap": {"count": int(bt.over_tx_cap.sum()), "by_tx_type": {str(int(t)): int(v) for t, v in
                                                                          bt.over_tx_cap.groupby(level=0).sum().items()}},
        "totals": {"sum_e": int(bt.sum_e.sum()), "sum_s": int(bt.sum_s.sum()), "sum_e_pq": int(bt.sum_e_pq.sum()),
                   "sum_s_pq": int(bt.sum_s_pq.sum()), "sum_size": int(bt.sum_size.sum()), "sum_size_pq": int(bt.sum_size_pq.sum()),
                   "per_block_mean": {"E": float(blocks.E.mean()), "S": float(blocks.S.mean()),
                                      "E_pq": float(blocks.E_pq.mean()), "S_pq": float(blocks.S_pq.mean())}},
        "per_block": per_block,
        "per_tx": {"e_p10_p50_p75": [float(v) for v in ratios.e.quantile([0.1, 0.5, 0.75])],
                   "e_pq_p10_p50_p75": [float(v) for v in ratios.e_pq.quantile([0.1, 0.5, 0.75])],
                   "ratio_p10_p50_p75_p90": [float(v) for v in ratios.ratio.quantile([0.1, 0.5, 0.75, 0.9])],
                   "transfer_ratio_median": float(ratios.ratio[ratios.transfer].median()),
                   "n_transfers": int(ratios.transfer.sum())},
        "sanity_section_2": sanity,
        "frame_gas_runtime": runtime,
        "spec_vs_plan": SPEC_VS_PLAN,
    }
    CHECKS.write_text(json.dumps(checks, indent=2, default=float) + "\n")
    print(f"wrote {SUMMARY.relative_to(ROOT)} and {CHECKS.relative_to(ROOT)}; identity pass={checks['identity']['pass']}, "
          f"fixture pass={fixture['pass']}, frame_gas {runtime['seconds_per_million_rows']:.3f} s per 1M rows")


if __name__ == "__main__":
    main()
