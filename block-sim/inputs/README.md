# inputs/

Small committed inputs. Each entry says what the file holds and how it was made. Other steps add their own entries.

## frames_pin.json (Step 1a)

Every protocol constant the repricing uses, each with its value and its sources (repository, full commit, path, line and the cited text). Made by `../.venv/bin/python scripts/s1a_pin_protocol.py`, which reads EIP-8141 and EIP-7997 at `2a8d5a4662` (ethereum/EIPs), the frame-transaction implementation on execution-specs `forks/bogota` at `10b6ce9c6`, and the Amsterdam intrinsic rules and `GasCosts` at `168980009`, all with `git show`. Values are parsed from the sources where practical; derived values (for example the EIP-7997 factory's 81 gas of static opcodes, computed from its bytecode, or `EXECUTION_PER_AUTH_BASE_COST` = 7,816) are computed from cited lines that the script asserts. `modelling_defaults` holds the parameter defaults of `block_sim.repricing.FrameParams` and the encoding assumptions (value width, nonce width, salt).

## repricing_summary.csv (Step 1c)

One row per transaction type (`type_0` … `type_4`), one for creations and one for all transactions: counts and shares, baseline and PQ execution and state gas (sums, means, ratios), floor-binding shares, transactions over the EIP-7825 cap, access-list and null-intrinsic counts, and encoded bytes before and after. PQ values use the default `FrameParams` (spec P1 floor, `VERIFY` 5,000 gas, 5,682 proof bytes). Made by `../.venv/bin/python scripts/s1c_reprice.py` from `data/joined/joined_*.parquet`, which also writes `data/reprice/components_{lo}_{hi}.parquet`.

## repricing_checks.json (Step 1c)

The PLAN.md Section 4.3 checks from the same run: chunks covered, the identity check by transaction type, the fixture and the five hand-checked shapes, floor-branch consistency against a prediction from calldata length, creations, over-cap counts, totals and per-block distributions, the Section 2 sanity slice (when its blocks are present), `frame_gas` runtime, and `spec_vs_plan`, the list of places where the spec differs from PLAN.md and which one the code follows.

## references/ (Step 1e)

Byte-for-byte copies of four files from `eip-8483-spam-analysis` at commit `e18da5a`, taken with `git show e18da5a:<path>`: `demand_anchors.json` (trace anchors $E_0$, $S_0$, $P_0$, $r_{\min}$, $r_{\max}$, $H$), `demand_cases.csv` (the simulator's settled values for the low, central and high demand cases), `glamsterdam_block_calibration.json` (arrivals per unit multiplier, $\kappa$, fee-cap headroom groups, starting base fee and the 60M gas-limit start) and `glamsterdam_tip_curve.csv` (mean tip $\pi(B)$). `PROVENANCE.json` records the source repository, commit, source path and sha256 of each. Made by `../.venv/bin/python scripts/s1e_calibration.py`; do not edit the copies. `block_sim/inputs.py` loads them.

## kappa_pq.json (Step 1e, fed by Step 3a)

$\kappa'$, the mean over source blocks of $\max(E'_b, S'_b)$ over the mean of $E'_b$ (PLAN.md 7.2 step 5), with the per-block means behind it and, optionally, the same ratio on the baseline source blocks. Written by `write_kappa_pq` in `scripts/s1e_calibration.py`, called with the per-block repriced gas of the static check. Not yet written.

## scenarios.json (Step 2)

The scenario axes and headline of PLAN.md Section 8, the 72-cell elastic grid for choosing $K$ (Section 6.1), 19 one-at-a-time sensitivity runs around the headline, the fixed-demand bound at each $L$, the six block-model runs (headline, $\lambda = 0$ and the fixed-demand bound at the chosen $K$ and at $2K$), and shared run settings (warm-up, stationarity rule, $\kappa$ sources). Every scenario is complete; `frame_params` holds `block_sim.repricing.FrameParams` fields by name, and `K` is an integer, `"chosen"` or `"2*chosen"` (resolved from `k_selection.csv`). Made by `../.venv/bin/python scripts/s2_scenarios.py`; its docstring gives the schema.

## kappa_pq.json (written by Step 3a)

Now written: `../.venv/bin/python scripts/s3a_static.py` calls `write_kappa_pq` with the per-source-block PQ gas $E'_b$, $S'_b$ of the static check (spec `FrameParams`), and with the baseline per-block gas for the source-block analogue of $\kappa$ (`kappa_base_source_blocks`). `provenance.coverage` records the chunks, blocks and transactions it covers; rerun s3a on the full set. `by_floor_rule` holds $\kappa'$ for each proof-byte pricing rule (P1, P2, P3), from source blocks repriced under each; the top-level `kappa_pq` is the P1 (spec) value, and s1f uses the value matching each cell's rule.

## demand_classes.csv, demand_classes.json (Step 1d)

Demand classes at the headline `FrameParams` (P1, `VERIFY` 5,000 gas, 5,682 proof bytes): one row per (`K`, `rule`, `class`) for $K = 1$, the chosen $K$ of `k_choice.json` and $2K$, all with the chosen cut rule (`k_choice.json` `rule`). Columns as INTERFACES.md Section 5: `k_lo`, `k_hi` (observed range of $k_i$ in the class), `k_c` (work-weighted ratio, $(E'+S')/(E+S)$ of the class), `E_base`, `S_base`, `E_pq`, `S_pq` (gas per source block, trace units, before `inputs.rescale_bundles`), `work_share`, `n_tx`, `tx_per_block`, `bytes_per_block`, `bytes_per_block_pq`, `work_share_<group>` (share of the class's work in each reporting group: heavy $k < 2$, mid-sized $2 \le k < 8$, floor-bound small $k \ge 8$, at the spec parameters), `cuts`, and coverage columns (`n_blocks`, `n_tx_total`, `n_chunks`, `complete`). `demand_classes.json` holds the coverage and the anchor checks: on the full set the class sums must equal $E_0$, $S_0$ of `references/demand_anchors.json` and the pinned gas totals; on partial data they are checked against the totals of the chunks read (int64 sums straight from the components files). Made by `../.venv/bin/python scripts/s1d_demand_classes.py` (after s1f).

## k_selection.csv, k_choice.json (Step 1f)

PLAN.md 6.1: one row per (`cell`, `K`, `rule`) over the 72 cells of `scenarios.json`'s `k_selection_grid` ($L$, $\epsilon$, $\lambda$, proof-byte pricing P1/P2/P3), $K \in \{1, 2, 3, 4, 5, 8, 12, 16, 20, 24\}$ (extended beyond PLAN.md 6.1 by coordinator decision) and both cut rules (`work_quantile`, `log_k_equal`, the latter the same as `log_equal` in `block_sim.classes`). Each row holds the per-transaction reference (`ref_*`: `solve_elastic` with every transaction as an item, $E_i = e'_i / N_B$, $S_i = s'_i / N_B$ rescaled with `inputs.rescale_bundles`, $w_i = e_i + s_i$; transactions repriced per pricing rule), the classed solution (`K_*`), and the errors: `B_rel_err` (relative), `work_err_pp` and `work_<group>_err_pp` (percentage points), `util_exec_err_pp` (execution gas over the gas limit, pp), `max_work_err_pp`, `passes`. $\kappa'$ from `kappa_pq.json` `by_floor_rule`, matching each cell's pricing rule. Columns `selection_rule`, `deviation_from_plan` and `chosen` record the rule applied: the smallest passing $K$ under `work_quantile`, else under `log_equal`, else $K = 24$ with `log_equal` (an extension of PLAN.md 6.1). `k_choice.json`: the chosen `K` and `rule` with the reason, `selection_rule`, `deviation_from_plan`, the plan's literal choice, the per-$K$ worst-cell errors for both rules, the log-equal check at the chosen $K$, the worst cells if no $K$ passes, coverage and timings. Made by `../.venv/bin/python scripts/s1f_choose_k.py` (after s3a).
