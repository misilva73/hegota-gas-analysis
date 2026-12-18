# Interfaces between the PLAN.md steps

Working contract for the code that implements [PLAN.md](PLAN.md). Each producer owns its files; consumers rely only on what is written here. Change this file before changing an interface.

## Layout

- `block-sim/block_sim/`: the package (`clickhouse.py`, `repricing.py`, `classes.py`, `block_model.py`, `static.py`, `equilibrium.py`, `inputs.py`, `protocol.py` optional).
- `block-sim/scripts/`: the step scripts of PLAN.md Section 12, run from `block-sim/` as `../.venv/bin/python scripts/<name>.py`.
- `block-sim/tests/`: pytest, run from `block-sim/` as `../.venv/bin/python -m pytest -q`.
- `block-sim/inputs/`: small committed inputs (JSON, CSV), with `inputs/README.md` describing each file and how it was made.
- `block-sim/inputs/references/`: files copied from `eip-8483-spam-analysis` at `e18da5a`, unchanged, with `inputs/references/PROVENANCE.json` recording source path, commit and sha256.
- `block-sim/data/`: fetched and derived per-transaction data, gitignored, never committed.
- `block-sim/results/`, `block-sim/report/`: outputs of Steps 3 and 4.
- Python 3.12 in `../.venv` (repository root). numpy, pandas, pyarrow, scipy, matplotlib, pytest, clickhouse-connect are installed. Do not install other packages without saying so in your report.

## 1. Joined per-transaction data (producer: `s1b_fetch_data.py`)

`data/joined/joined_{lo}_{hi}.parquet`, one file per 5,000-block chunk ($lo$ to $hi$ inclusive) of blocks 25,168,786–25,319,985, sorted by `block_number`, `tx_index`. One row per replay row (44,013,261 in total). `data/joined/MANIFEST.json` lists the chunk files, row counts and the checks passed.

| Column | Type | Meaning |
| --- | --- | --- |
| `block_number` | int64 | |
| `tx_index` | int32 | |
| `tx_type` | int8 | |
| `replay_outcome` | string (category) | the simulator's outcome class (`simulatable`, `baseline_only_failure`, ...), derived as in the simulator at `5f520ed` |
| `total_gas` | int64 | the schedule's total gas, pre-refund, as the simulator uses it for execution gas |
| `state_gas` | int64 | $s_i$, `schedule_state_gas_spent` |
| `exec_raw` | int64 | $x_i$ = `total_gas - state_gas` |
| `floor_gas` | int64 | $f_i$, `schedule_floor_gas` |
| `intrinsic_gas` | Int64 (nullable) | $I_i$, `schedule_intrinsic_gas` |
| `exec_gas` | int64 | $e_i = \max(x_i, f_i)$ |
| `max_fee_per_gas` | float64 | wei |
| `max_priority_fee_per_gas` | float64 | wei, NaN when null |
| `is_create` | bool | `to` is null |
| `is_self` | bool | `from == to` (case-insensitive) |
| `value_pos` | bool | `value > 0` |
| `n_input_bytes`, `n_input_zero_bytes` | int32 | calldata (init code for creations) |
| `selector` | string (category) | first 4 calldata bytes as `0x` + 8 hex chars, empty when calldata is shorter |
| `to_address` | string (category) | lowercase, empty for creations |
| `n_al_addresses`, `n_al_keys` | int32 | access-list entries |
| `n_auth` | int16 | EIP-7702 authorizations |
| `n_blobs` | int16 | blob versioned hashes |
| `size` | int32 | encoded transaction size in bytes, Xatu `execution_transaction.size` |

## 2. Repricing (producer: `repricing.py`, `s1c_reprice.py`)

`block_sim.repricing` exposes:

- `FrameParams` (frozen dataclass): `verify_gas` (default 5,000), `proof_bytes` (default 5,682, the bytes after the 64-byte claim header), `floor_rule` (`"P1"` spec, `"P2"` proof bytes out of the floor, `"P3"` proof bytes in the floor at `p3_floor_per_byte`), `p3_floor_per_byte` (default 32 gas, half the spec's 64), and anything else needed, all defaulted to the spec values of `inputs/frames_pin.json`.
- `components(df) -> DataFrame`: per-transaction, parameter-free quantities from a joined chunk (body gas $b_i$, the non-proof parts of $I'_i$ and of the frame bytes, creation extras, target access, and so on), with `block_number`, `state_gas`, `exec_gas`, `max_fee_per_gas` carried through.
- `frame_gas(comp, params) -> DataFrame` with columns `exec_gas_pq` ($e'_i$), `state_gas_pq` ($s'_i$), `intrinsic_pq`, `floor_pq`, `floor_binds_pq` (bool), `size_pq` (bytes), `over_tx_cap` (bool). Vectorised; must run on 44M rows in seconds, because the scenario sweeps call it with different `FrameParams`.
- `legacy_gas(comp) -> DataFrame`: the identity reconstruction ($I_i$, $f_i$, $e_i$ with legacy rules) for the Section 4.3 check.

`data/reprice/components_{lo}_{hi}.parquet`: `components(...)` of each joined chunk, so later steps do not reread the joined data.

## 3. Block model and solvers (producer: `block_model.py`, `equilibrium.py`, `inputs.py`)

Demand items are given as arrays of equal length $n$ (a class, or a single transaction for the $K = N$ reference). For item $j$: `E[j]`, `S[j]` execution and state gas per unit of work in the regime being run (already rescaled by the calibration factors), `k[j]` its cost ratio ($1$ for baseline or non-adopting work), `w[j]` share of work (sums to 1 over items when they are transactions; for classes the bundles already carry the weight and `w` may be all ones: document which convention you use).

`block_sim.equilibrium`:

- `solve_elastic(E, S, k, *, L, eps, lam, tips, P0_wei, r_min, r_max, kappa, target) -> dict` with `B_star_wei`, `at_floor` (bool), `m` (per-item multipliers divided by $L$), `exec_usage`, `state_usage`, `binding` (`"exec"`/`"state"`), `work_included` (share of the work at $\tilde P = P_0$, i.e. $\sum m_j w_j$ normalised).
- `solve_fixed(E, S, fee_cap_wei, *, L, kappa, target) -> dict` for the fixed-demand bound (Section 7.6), items carrying their own absolute fee caps; returns `B_dagger_wei`, the work share kept, by item.

`block_sim.block_model`: the spam model's block model (pinned `e18da5a`) without the attacker, with $K$ classes, separate EMAs of $B$ and $\pi$, tip rule $\lambda$, adoption by splitting each class into an adopting and a non-adopting part, a switch at block $t_0$ that reprices new and queued work, relative fee-cap groups (elastic runs) or absolute fee-cap groups that drop work (fixed-demand bound), configurable gas limit and target, and per-block records.

## 4. Decisions taken after Phase 1 (coordinator)

- Repricing defaults stand: EIP-7702 authorizations kept at 7,816 each (PLAN, not spec: EIP-8141 has no authorization list), value assumed 8 bytes wide, `SENDER` limit equal to gas used, transactions over the cap kept in the totals and counted. All go into the report's limitations.
- Backlog: "peak backlog" in the report is the peak **eligible** backlog. Work stranded above its relative fee cap is reported separately and counted as priced out.
- $\kappa$ under partial adoption is linear between $\kappa$ and $\kappa'$ (`inputs.kappa_for_adoption`). The fixed-demand bound uses $\max(\kappa' E, S)$.
- The model agent's extensions of `solve_elastic` and `solve_fixed` (optional `w`, `floor_wei`, extra outputs `diverged`, `keep`, `work_kept`, ...) are adopted; the code docstrings are the reference.

## 5. Per-transaction arrays and classes (producer: `classes.py`, `static.py`)

`block_sim.classes` exposes:

- `load_tx(params: FrameParams = FrameParams()) -> TxArrays`: reads every `data/reprice/components_*.parquet`, applies `repricing.frame_gas(comp, params)` per chunk, and returns one frozen dataclass of numpy arrays over all transactions: `block_number` (int32 offset or int64), `e`, `s`, `e_pq`, `s_pq` (float64 or float32: document), `k` ($(e'+s')/(e+s)$, with $k = 1$ where $e + s = 0$), `fee_cap_wei` (float64), `size`, `size_pq`, `group` (int8: 0 floor-bound small, 1 mid-sized, 2 heavy; see below), `shape` (int8: 0 other, 1 plain transfer, 2 ERC-20 transfer, 3 swap; see below), plus `n_blocks` ($N_B$ = 151,144 for the full set, else the number of source blocks with rows in the chunks read) and `chunks` (the chunk files read). Memory must stay below ~4 GB for 44M rows. Cache the parameter-free part in memory or on disk as you see fit.
- Reporting groups (fixed, independent of $K$ and of the scenario), by each transaction's $k_i$ at the **spec** `FrameParams()`: heavy $k_i < 2$, mid-sized $2 \le k_i < 8$, floor-bound small $k_i \ge 8$.
- Shapes for the cost-per-transaction outputs: plain transfer = not a creation, no calldata, `value_pos`; ERC-20 transfer = selector `0xa9059cbb`; swap = selector `0x3593564c` (Uniswap Universal Router `execute`). The report quotes the median $e$ and $e'$ of each shape.
- `cut_points(k, work, K, rule) -> np.ndarray` with `rule` in `{"work_quantile", "log_equal"}`: $K - 1$ cut points on $k_i$, work-weighted quantiles (work $= e_i + s_i$) or equal spacing in $\log k_i$ between the work-weighted 0.1% and 99.9% points.
- `build_classes(tx: TxArrays, K: int, rule: str = "work_quantile") -> block_model.DemandClasses`: bundles in trace units per source block (sums divided by `tx.n_blocks`), `k` the class's work-weighted ratio, `names` like `"c1[1.00,1.87)"`. Summed over classes, `E_base` and `S_base` equal $\sum e / N_B$ and $\sum s / N_B$ exactly (to float rounding).
- `class_fee_caps(tx, classes_cuts, n_groups=20) -> list[list[tuple[cap_wei, weight]]]`: absolute fee-cap groups per class for the block model's fixed-demand mode (work-weighted quantile midpoints of `fee_cap_wei`).

`inputs/demand_classes.csv` (headline parameters, chosen $K$ and the $K = 1$ comparison, both cut rules): one row per (`K`, `rule`, `class`) with `k_lo`, `k_hi`, `k_c`, `E_base`, `S_base`, `E_pq`, `S_pq` (gas per source block, trace units), `work_share`, `tx_per_block`, `bytes_per_block`, `bytes_per_block_pq`, and per reporting group the work share inside the class.

`inputs/k_selection.csv`: PLAN.md 6.1 output. `inputs/k_choice.json`: `{"K": <chosen>, "rule": "work_quantile", "reason": ...}`. `inputs/kappa_pq.json`: written by `scripts.s1e_calibration.write_kappa_pq` from the static check's per-block arrays.

`block_sim.static` and `scripts/s3a_static.py`: PLAN.md Section 5, writing `results/s3a_static_blocks.parquet` (per source block: `block_number`, `n_tx`, `E`, `S`, `E_pq`, `S_pq`, `bytes`, `bytes_pq`) and `results/s3a_static_summary.csv`, `results/s3a_static_checks.json`.

## 6. Final decisions (coordinator, after the full-data run)

- K selection extends PLAN.md 6.1: K is swept up to 24 under both cut rules; the smallest K passing under work quantiles is used, else the smallest passing under log-equal cuts. On the full data this gives K = 24 with log-equal cuts (work quantiles fail 12 of 72 cells at K = 24).
- The block-model check of K against 2K raises K by doubling while it fails, up to 192 (`s3b_runs.py`). On the full data it passes at K = 24, so K is not raised.
- $\kappa'$ is recomputed from each parameter set's own repriced blocks. `inputs/kappa_pq.json` (with `by_floor_rule`) is only a check.
