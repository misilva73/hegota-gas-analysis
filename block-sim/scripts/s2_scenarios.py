"""Step 2 (PLAN.md Sections 6.1 and 8): write inputs/scenarios.json.

Schema (all scenario entries are complete: every field is given, nothing is inherited at read time):

- axes: the values of each axis of PLAN.md Section 8, and the headline value.
- headline: the headline scenario.
- k_selection_grid: the elastic grid for choosing K (PLAN.md 6.1): L x eps in {0.1, 0.2, 0.5, 1.0} x lambda x
  proof-byte pricing (P1/P2/P3), other axes at the headline, with the K values and cut-point rules to sweep.
- sensitivity: one-at-a-time runs around the headline for the tornado chart (closed form), one per non-headline
  value of each axis.
- fixed_demand_bound: the bound of PLAN.md 7.6, solved per transaction (independent of K), at each L.
- block_model_runs: block-model runs (headline, lambda = 0, fixed-demand bound), each at the chosen K and at 2K.
- run_settings: warm-up, stationarity rule, kappa sources and other settings shared by all runs.

A scenario has: id, L, eps, lam, alpha, gas_limit, K, frame_params, solver. frame_params holds the fields of
block_sim.repricing.FrameParams by name (verify_gas, proof_bytes, floor_rule, p3_floor_per_byte); pass them as
FrameParams(**frame_params). K is an integer, or "chosen" / "2*chosen": the K selected by s1f_choose_k.py
(inputs/k_selection.csv), resolved by the consumer. Each PQ scenario is compared with its baseline: the same
L, eps and gas_limit with alpha = 0 (k = 1, so lambda, K and the frame parameters do not matter).

Run from block-sim/:  ../.venv/bin/python scripts/s2_scenarios.py
"""

from __future__ import annotations

import itertools
import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "inputs" / "scenarios.json"

# PLAN.md Section 8
AXES = {
    "L": dict(values=[1.0, 1.5, 2.5], headline=1.0, demand_case={"1.0": "low", "1.5": "central", "2.5": "high"},
              note="demand level: multiple of today's trace demand at P0 (the spam analysis's demand cases)"),
    "eps": dict(values=[0.0, 0.1, 0.2, 0.5, 1.0], headline=0.2, note="price elasticity; 0 is the fixed-demand bound (PLAN.md 7.6)"),
    "lam": dict(values=[1.0, 0.0], headline=1.0, note="tip rule: 1 tip per gas unchanged, 0 tip per transaction unchanged"),
    "alpha": dict(values=[0.0, 0.25, 0.5, 0.75, 1.0], headline=1.0, note="adoption: share of each class's work moved to PQ"),
    "verify_gas": dict(values=[2000, 5000, 10000], headline=5000, note="VERIFY frame gas v"),
    "proof_bytes": dict(values=[2000, 4000, 5682, 8000], headline=5682, note="proof size in bytes (spec 5,682); the 2-8 KB sweep"),
    "floor_rule": dict(values=["P1", "P2", "P3"], headline="P1",
                       note="P1 spec: proof bytes in the 64-gas floor; P2: proof bytes out of the floor; P3: in the floor at p3_floor_per_byte"),
    "gas_limit": dict(values=[200_000_000, 300_000_000, 400_000_000], headline=200_000_000, note="target = gas limit / 2"),
    "K": dict(values=[1, "chosen"], headline="chosen", note="demand classes; 'chosen' from inputs/k_selection.csv (PLAN.md 6.1)"),
}
P3_FLOOR_PER_BYTE = 32  # FrameParams default: half the spec's 64


def frame_params(verify_gas=5000, proof_bytes=5682, floor_rule="P1") -> dict:
    fp = dict(verify_gas=int(verify_gas), proof_bytes=int(proof_bytes), floor_rule=floor_rule)
    if floor_rule == "P3":
        fp["p3_floor_per_byte"] = P3_FLOOR_PER_BYTE
    return fp


HEADLINE = dict(id="headline", L=1.0, eps=0.2, lam=1.0, alpha=1.0, gas_limit=200_000_000, K="chosen", frame_params=frame_params(),
                solver="closed_form")


def scenario(id_: str, solver: str = "closed_form", **over) -> dict:
    s = {k: v for k, v in HEADLINE.items() if k != "frame_params"}
    fp = dict(HEADLINE["frame_params"])
    for k in ("verify_gas", "proof_bytes", "floor_rule"):
        if k in over:
            fp[k] = over.pop(k)
    s.update(over)
    s["frame_params"] = frame_params(**fp)
    s["id"], s["solver"] = id_, solver
    return s


def k_selection_grid() -> dict:
    cells = []
    for L, eps, lam, rule in itertools.product(AXES["L"]["values"], [0.1, 0.2, 0.5, 1.0], AXES["lam"]["values"], AXES["floor_rule"]["values"]):
        cells.append(scenario(f"ksel_L{L:g}_e{eps:g}_lam{lam:g}_{rule}", L=L, eps=eps, lam=lam, floor_rule=rule, K="swept"))
    return dict(K_values=[1, 2, 3, 4, 5, 8, 12], cut_rules=["work_quantile", "log_k_equal"], cut_rule_main="work_quantile",
                cut_rule_check_only_at_chosen_K=True, rule=dict(B_star_rel_err_max=0.02, work_included_err_pp_max=1.0, K_max=12),
                reporting_groups=["floor_bound_small", "mid_sized", "heavy"], reference="per-transaction closed form (K = N)", cells=cells)


def sensitivity() -> list[dict]:
    out = []
    for axis in ("alpha", "verify_gas", "proof_bytes", "gas_limit", "K", "eps", "lam", "floor_rule", "L"):
        for v in AXES[axis]["values"]:
            if v == AXES[axis]["headline"] or (axis == "eps" and v == 0.0) or (axis == "alpha" and v == 0.0):
                continue  # eps = 0 is the fixed-demand bound (own section); alpha = 0 is the baseline itself
            out.append(dict(scenario(f"sens_{axis}_{v}", **{axis: v}), axis=axis, value=v))
    return out


def fixed_demand_bound() -> list[dict]:
    return [dict(scenario(f"fixed_L{L:g}", solver="closed_form_fixed", L=L, eps=0.0, K="per_transaction"),
                 fee_caps="historical max_fee_per_gas per transaction (wei), held fixed") for L in AXES["L"]["values"]]


def block_model_runs() -> list[dict]:
    out = []
    for K in ("chosen", "2*chosen"):
        tag = "K" if K == "chosen" else "2K"
        out.append(scenario(f"bm_headline_{tag}", solver="block_model", K=K))
        out.append(scenario(f"bm_lam0_{tag}", solver="block_model", K=K, lam=0.0))
        out.append(dict(scenario(f"bm_fixed_{tag}", solver="block_model_fixed", K=K, eps=0.0),
                        fee_caps="absolute cap groups per class from historical max_fee_per_gas (run_settings.fixed_cap_groups_per_class)"))
    return out


RUN_SETTINGS = dict(
    warm_blocks=7200, t_switch=7200, start="calibration starting_base_fee_wei and gas_limit_start (60M ramp, +1/1024 per block)",
    base_fee_floor_wei=1, base_fee_denominator=8, target_over_limit=0.5,
    stationarity=dict(window=1000, rtol=0.01, min_blocks=2000, max_blocks=50_000, check_every=100,
                      rule="mean base fee over the last window within rtol of the mean over the window before"),
    transition=dict(frac_of_move=0.9, settle_window=1000, pre_window=1000),
    kappa_baseline="inputs/references/glamsterdam_block_calibration.json: kappa",
    kappa_pq="inputs/kappa_pq.json: kappa_pq (written by s1e_calibration.write_kappa_pq from the static check)",
    kappa_partial_adoption="linear in alpha between kappa and kappa_pq (block_sim.inputs.kappa_for_adoption)",
    bundles_rescaled="block_sim.inputs.rescale_bundles (E x E_per_multiplier / E0, S x S_per_multiplier / S0)",
    relative_fee_caps="inputs/references/glamsterdam_block_calibration.json: headroom_classes (elastic runs)",
    fixed_cap_groups_per_class=20,
    fixed_cap_groups_rule="work-weighted quantile midpoints of max_fee_per_gas within each class, equal weights",
)


def main() -> None:
    sc = dict(
        schema_version=1,
        description="Scenarios of PLAN.md Section 8 (written by scripts/s2_scenarios.py; schema in its docstring).",
        axes=AXES, headline=HEADLINE, k_selection_grid=k_selection_grid(), sensitivity=sensitivity(),
        fixed_demand_bound=fixed_demand_bound(), block_model_runs=block_model_runs(), run_settings=RUN_SETTINGS,
        generated_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    )
    OUT.write_text(json.dumps(sc, indent=2) + "\n")
    print(f"{OUT.relative_to(ROOT)}: {len(sc['k_selection_grid']['cells'])} K-selection cells, {len(sc['sensitivity'])} sensitivity runs, "
          f"{len(sc['fixed_demand_bound'])} fixed-demand bounds, {len(sc['block_model_runs'])} block-model runs")


if __name__ == "__main__":
    main()
