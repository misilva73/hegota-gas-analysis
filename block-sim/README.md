# block-sim: PQ frame transactions under today's demand

Implements [PLAN.md](PLAN.md). The results are in [report/REPORT.md](report/REPORT.md). The contract between the steps, and the decisions taken while building them, are in [INTERFACES.md](INTERFACES.md). The input files are described in [inputs/README.md](inputs/README.md).

## Run

From `block-sim/`, with the repository's venv (Python 3.12):

```sh
P=../.venv/bin/python
$P scripts/s1a_pin_protocol.py          # inputs/frames_pin.json (reads local EIPs and execution-specs repos)
$P scripts/s1b_fetch_data.py            # ClickHouse -> data/ (needs secrets.json and network; cached after the first run)
$P scripts/s1c_reprice.py --skip-existing
$P scripts/s1e_calibration.py           # copies the spam analysis's references (e18da5a)
$P scripts/s2_scenarios.py              # inputs/scenarios.json
$P scripts/s3a_static.py                # static check and kappa'
$P scripts/s1f_choose_k.py              # K selection (about 7 minutes)
$P scripts/s1d_demand_classes.py
$P scripts/s3b_runs.py                  # closed form, fixed-demand bound, block-model runs (about 3 minutes)
$P scripts/s4_report.py                 # report/REPORT.md and figures
$P -m pytest -q                         # 137 tests
```

`s3a_static.py` must run before `s1f_choose_k.py`, because K selection uses $\kappa'$. The order of the s1 scripts therefore differs from their numbering.

## Data

`data/` (about 12 GB, gitignored) holds the cached ClickHouse chunks with their provenance, the joined per-transaction rows (`data/joined/`, with `MANIFEST.json` recording the checks) and the repricing components (`data/reprice/`). `data/trial_*` is a one-chunk trial and can be deleted.

The fetch checks the replay against the pinned run totals: 44,013,261 transactions, 151,144 blocks, 5,440,027,227,711 execution gas and 3,830,377,616,460 state gas. It also checks that every replay row joins exactly one Xatu row.
