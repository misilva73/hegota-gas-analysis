"""Step 1d (PLAN.md Section 6): demand classes at the headline FrameParams.

Writes inputs/demand_classes.csv: one row per (K, rule, class) for K = 1 (the comparison run), the chosen K of
inputs/k_choice.json (s1f; K = 3, the plan's prior, if s1f has not run) and 2 x chosen K (the block-model check
of PLAN.md 6.1), all with the chosen cut rule (k_choice.json `rule`). Columns (INTERFACES.md Section 5): k_lo, k_hi, k_c, E_base, S_base,
E_pq, S_pq (gas per source block, trace units), work_share, tx_per_block, bytes_per_block, bytes_per_block_pq,
and per reporting group the work share inside the class; plus name, cuts, n_tx and the coverage columns.

Checks that the class sums equal the anchors: on the full set, sum_c E_base = E0 and sum_c S_base = S0 of
inputs/references/demand_anchors.json (and the exact pinned gas totals); on partial data, against the totals read
independently from the components files (int64 sums), and says so. The checks and the coverage go to
inputs/demand_classes.json.

Run from block-sim/:  ../.venv/bin/python scripts/s1d_demand_classes.py
"""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from block_sim import classes as C  # noqa: E402
from block_sim.clickhouse import PINNED_TOTALS  # noqa: E402
from block_sim.inputs import INPUTS_DIR, load_references  # noqa: E402
from block_sim.repricing import FrameParams  # noqa: E402

OUT_CSV = INPUTS_DIR / "demand_classes.csv"
OUT_JSON = INPUTS_DIR / "demand_classes.json"
K_CHOICE = INPUTS_DIR / "k_choice.json"
RULES = ("work_quantile", "log_equal")
COLS = ["K", "rule", "class", "name", "k_lo", "k_hi", "k_c", "E_base", "S_base", "E_pq", "S_pq", "work_share", "n_tx", "tx_per_block",
        "bytes_per_block", "bytes_per_block_pq", *[f"work_share_{g}" for g in C.GROUP_NAMES], "cuts"]


def independent_totals(files) -> tuple[int, int, int]:
    """(rows, exec gas, state gas) summed in int64 straight from the components files."""
    n = E = S = 0
    for f in files:
        t = pq.read_table(f, columns=["exec_gas", "state_gas"])
        n += t.num_rows
        E += int(np.sum(t.column("exec_gas").to_numpy(), dtype=np.int64))
        S += int(np.sum(t.column("state_gas").to_numpy(), dtype=np.int64))
    return n, E, S


def main() -> None:
    if K_CHOICE.exists():
        choice = json.loads(K_CHOICE.read_text())
        K_star, rule_star, K_src = int(choice["K"]), C._RULE_ALIASES.get(choice["rule"], choice["rule"]), "inputs/k_choice.json"
    else:
        K_star, rule_star, K_src = 3, "work_quantile", "PLAN.md prior (inputs/k_choice.json missing: run scripts/s1f_choose_k.py)"
    Ks = sorted({1, K_star, 2 * K_star})
    rules = (rule_star,)
    params = FrameParams()
    tx = C.load_tx(params)
    cov = tx.coverage()
    NB = tx.n_blocks

    frames = []
    checks = {}
    n_ind, E_ind, S_ind = independent_totals(tx.chunks)
    refs = load_references()
    for K in Ks:
        for rule in rules:
            dc = C.build_classes(tx, K, rule)
            t = dc.table.copy()
            t.insert(0, "rule", rule)
            t.insert(0, "K", K)
            t["cuts"] = ";".join(f"{c:.6g}" for c in dc.cuts)
            frames.append(t[COLS])
            Eb, Sb = float(dc.E_base.sum()), float(dc.S_base.sum())
            c = dict(sum_E_base=Eb, sum_S_base=Sb, sum_E_pq=float(dc.E_pq.sum()), sum_S_pq=float(dc.S_pq.sum()),
                     n_tx=int(t.n_tx.sum()), work_share_sum=float(t.work_share.sum()))
            if tx.complete:
                c.update(against="anchors E0, S0 (demand_anchors.json) and the pinned run totals",
                         E0=refs.anchors.E0, S0=refs.anchors.S0, E_rel_err=abs(Eb / refs.anchors.E0 - 1), S_rel_err=abs(Sb / refs.anchors.S0 - 1),
                         E_x_NB_minus_pinned=Eb * NB - PINNED_TOTALS["execution_gas"], S_x_NB_minus_pinned=Sb * NB - PINNED_TOTALS["state_gas"])
                c["pass"] = bool(c["E_rel_err"] < 1e-12 and c["S_rel_err"] < 1e-12 and c["n_tx"] == PINNED_TOTALS["tx_count"])
            else:
                c.update(against="partial data: totals of the chunks read (int64 sums from the components files), not the full-trace anchors",
                         E_partial=E_ind / NB, S_partial=S_ind / NB, E_rel_err=abs(Eb * NB / E_ind - 1), S_rel_err=abs(Sb * NB / S_ind - 1))
                c["pass"] = bool(c["E_rel_err"] < 1e-12 and c["S_rel_err"] < 1e-12 and c["n_tx"] == n_ind)
            checks[f"K{K}_{rule}"] = c
    df = pd.concat(frames, ignore_index=True)
    for k_, v in (("n_blocks", NB), ("n_tx_total", tx.n_tx), ("n_chunks", cov["n_chunks"]), ("complete", tx.complete)):
        df[k_] = v
    df.to_csv(OUT_CSV, index=False)
    ok = all(c["pass"] for c in checks.values())
    meta = dict(generated_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), script="scripts/s1d_demand_classes.py",
                frame_params=params.__dict__, K_chosen=K_star, rule_chosen=rule_star, K_chosen_source=K_src, K_values=Ks, rules=list(rules), coverage=cov,
                units="gas per source block (trace units, before inputs.rescale_bundles); N_B = coverage.n_blocks",
                reporting_groups=dict(heavy="k < 2", mid_sized="2 <= k < 8", floor_bound_small="k >= 8", note="k at the spec FrameParams"),
                anchor_checks=checks, all_pass=ok)
    OUT_JSON.write_text(json.dumps(meta, indent=2, default=float) + "\n")
    show = df[["K", "name", "k_c", "E_base", "S_base", "E_pq", "S_pq", "work_share", "tx_per_block",
                                           "bytes_per_block_pq", *[f"work_share_{g}" for g in C.GROUP_NAMES]]]
    with pd.option_context("display.width", 250, "display.float_format", "{:,.3f}".format):
        print(show.to_string(index=False))
    print(f"chosen K = {K_star}, rule {rule_star} ({K_src}); coverage {cov['n_chunks']} chunks, {tx.n_tx:,} tx, {NB:,} blocks; complete={tx.complete}")
    print(f"anchor checks {'PASS' if ok else 'FAIL'} ({'full-trace anchors' if tx.complete else 'partial totals'})")
    if not ok:
        raise SystemExit("class sums do not match the totals")


if __name__ == "__main__":
    main()
