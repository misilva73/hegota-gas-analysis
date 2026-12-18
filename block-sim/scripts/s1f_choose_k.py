"""Step 1f (PLAN.md Section 6.1): choose the number of demand classes K with the closed form.

Reference (K = N): `equilibrium.solve_elastic` with every transaction as its own item, using its own k_i, e'_i
and s'_i. Items follow the solver's convention (equilibrium.py docstring): E_i = e'_i / N_B and S_i = s'_i / N_B,
rescaled with `inputs.rescale_bundles`, so that sum_i E_i is the PQ bundle of all demand; work weights
w_i = e_i + s_i (baseline gas, today's work). The proof-byte pricing axis (P1, P2, P3) changes FrameParams and so
every k_i, e'_i: transactions are repriced (`classes.load_tx(params)`) once per pricing rule.

Sweep: K in k_selection_grid.K_values with both cut rules (`classes.build_classes`; classes rescaled the same way,
w = class share of baseline gas), solved in every cell of inputs/scenarios.json's k_selection_grid (L, eps, lam,
pricing). Errors against the reference: B* (relative), work included overall and in the three reporting groups
(percentage points), execution utilisation (exec gas over the gas limit, percentage points).

Rule (PLAN.md 6.1, extended by coordinator decision): a (K, rule) passes when |B* error| <= 2% and every work
error (overall and each reporting group) <= 1 pp in every cell. K is swept over EXTENDED_K = {1, 2, 3, 4, 5, 8, 12,
16, 20, 24} (the plan's set up to 12, plus 16, 20, 24). Choose the smallest passing K under work_quantile; if none,
the smallest passing K under log_equal; if none, K = 24 with log_equal and the worst cells reported. The plan's
literal rule (K up to 12, work_quantile, fallback K = 12) is recorded next to it. kappa' comes from
inputs/kappa_pq.json, `by_floor_rule`, matching each cell's proof-byte pricing rule (run s3a_static first).

Writes inputs/k_selection.csv and inputs/k_choice.json.
Run from block-sim/:  ../.venv/bin/python scripts/s1f_choose_k.py
"""

from __future__ import annotations

import json
import math
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from block_sim import classes as C  # noqa: E402
from block_sim.equilibrium import solve_elastic  # noqa: E402
from block_sim.inputs import INPUTS_DIR, load_kappa_pq, load_references, load_scenarios, rescale_bundles  # noqa: E402
from block_sim.repricing import FrameParams  # noqa: E402

OUT_CSV = INPUTS_DIR / "k_selection.csv"
OUT_JSON = INPUTS_DIR / "k_choice.json"
G = C.GROUP_NAMES
EXTENDED_K = [1, 2, 3, 4, 5, 8, 12, 16, 20, 24]
LOG_RULE = "log_k_equal"  # scenarios.json's name for classes' "log_equal"
DEVIATION = ("Extends PLAN.md 6.1 (coordinator decision): K swept over {1, 2, 3, 4, 5, 8, 12, 16, 20, 24} instead of up to 12; "
             "choose the smallest K passing under work_quantile, else the smallest K passing under log_equal, else K = 24 with "
             "log_equal and the worst cells reported (the plan: K = 12, work_quantile). kappa' per proof-byte pricing rule "
             "(kappa_pq.json by_floor_rule) instead of one value.")
SELECTION_RULE = ("smallest K with |B* rel err| <= 2% and work included (overall and each reporting group) within 1 pp in every cell: "
                  "first under work_quantile, then under log_equal; else K = 24, log_equal")


def _rel_err(b, r) -> float:
    if math.isinf(b) and math.isinf(r):
        return 0.0
    if math.isinf(b) or math.isinf(r):
        return math.inf
    return abs(b / r - 1.0)


def _solve(E, S, k, w, cell, refs, kappa):
    a = refs.anchors
    return solve_elastic(E, S, k, L=cell["L"], eps=cell["eps"], lam=cell["lam"], tips=refs.tips, P0_wei=a.P0_wei, r_min=a.r_min,
                         r_max=a.r_max, kappa=kappa, target=cell["gas_limit"] / 2, w=w)


def _metrics(res, group_work_incl, cell) -> dict:
    out = dict(B_star_wei=res["B_star_wei"], at_floor=res["at_floor"], diverged=res["diverged"], work_included=res["work_included"],
               util_exec=res["exec_gas"] / cell["gas_limit"], util_state=res["state_usage"] / cell["gas_limit"], binding=res["binding"])
    for g, v in zip(G, group_work_incl):
        out[f"work_{g}"] = v
    return out


def main() -> None:
    t_all = time.perf_counter()
    refs = load_references()
    sc = load_scenarios()
    kj = json.loads((INPUTS_DIR / "kappa_pq.json").read_text())
    if "by_floor_rule" not in kj:
        raise KeyError("inputs/kappa_pq.json has no by_floor_rule: rerun scripts/s3a_static.py")
    kappa_by_rule = {r: float(v) for r, v in kj["by_floor_rule"].items()}
    if abs(kappa_by_rule["P1"] - load_kappa_pq()) > 1e-12:
        raise ValueError("kappa_pq.json: by_floor_rule P1 differs from kappa_pq")
    grid = sc["k_selection_grid"]
    Ks_plan = [int(x) for x in grid["K_values"]]
    Ks = sorted(set(EXTENDED_K) | set(Ks_plan))
    rules = list(grid["cut_rules"])
    tol_B = grid["rule"]["B_star_rel_err_max"]
    tol_w = grid["rule"]["work_included_err_pp_max"]
    K_max = grid["rule"]["K_max"]

    by_params: dict = {}
    for cell in grid["cells"]:
        by_params.setdefault(json.dumps(cell["frame_params"], sort_keys=True), []).append(cell)

    rows = []
    timing = dict(load_tx={}, reference_solve_seconds=[], class_solve_seconds=0.0)
    coverage = None
    for key, cells in by_params.items():
        params = FrameParams(**json.loads(key))
        kappa = kappa_by_rule[params.floor_rule]
        t = time.perf_counter()
        tx = C.load_tx(params)
        timing["load_tx"][params.floor_rule] = time.perf_counter() - t
        coverage = tx.coverage()
        NB = tx.n_blocks
        E_ref, S_ref = rescale_bundles(tx.e_pq / NB, tx.s_pq / NB, refs)
        w_ref = tx.work
        gw_ref = np.bincount(tx.group, weights=w_ref, minlength=3)
        # Classes for every (K, rule): rescaled bundles, class work shares, group work per class.
        cls = {}
        for K in Ks:
            for rule in rules:
                dc = C.build_classes(tx, K, rule)
                Ec, Sc = rescale_bundles(dc.E_pq, dc.S_pq, refs)
                gwc = dc.table[[f"work_{g}" for g in G]].to_numpy()  # K x 3, shares of all work
                cls[(K, rule)] = (Ec, Sc, dc.k, dc.w, gwc, dc.cuts)
        print(f"{params.floor_rule}: {tx.n_tx:,} tx, {NB:,} blocks, load {timing['load_tx'][params.floor_rule]:.1f} s", flush=True)
        for cell in cells:
            t = time.perf_counter()
            ref = _solve(E_ref, S_ref, tx.k, w_ref, cell, refs, kappa)
            dt = time.perf_counter() - t
            timing["reference_solve_seconds"].append(dt)
            g_ref = np.bincount(tx.group, weights=ref["m"] * w_ref, minlength=3) / gw_ref
            mref = _metrics(ref, g_ref, cell)
            del ref
            t = time.perf_counter()
            for (K, rule), (Ec, Sc, kc, wc, gwc, cuts) in cls.items():
                res = _solve(Ec, Sc, kc, wc, cell, refs, kappa)
                g_c = (res["m"][:, None] * gwc).sum(0) / gwc.sum(0)
                mk = _metrics(res, g_c, cell)
                row = dict(cell=cell["id"], L=cell["L"], eps=cell["eps"], lam=cell["lam"], floor_rule=params.floor_rule,
                           gas_limit=cell["gas_limit"], kappa_pq=kappa, K=K, rule=rule, cuts=";".join(f"{c:.4f}" for c in cuts))
                row.update({f"ref_{a}": b for a, b in mref.items()})
                row.update({f"K_{a}": b for a, b in mk.items()})
                row["B_rel_err"] = _rel_err(mk["B_star_wei"], mref["B_star_wei"])
                row["work_err_pp"] = 100 * abs(mk["work_included"] - mref["work_included"])
                for g in G:
                    row[f"work_{g}_err_pp"] = 100 * abs(mk[f"work_{g}"] - mref[f"work_{g}"])
                row["util_exec_err_pp"] = 100 * abs(mk["util_exec"] - mref["util_exec"])
                row["max_work_err_pp"] = max(row["work_err_pp"], *(row[f"work_{g}_err_pp"] for g in G))
                row["passes"] = row["B_rel_err"] <= tol_B and row["max_work_err_pp"] <= tol_w
                row["passes_overall_only"] = row["B_rel_err"] <= tol_B and row["work_err_pp"] <= tol_w
                rows.append(row)
            timing["class_solve_seconds"] += time.perf_counter() - t
            print(f"  {cell['id']:28s} B*_ref {mref['B_star_wei'] / 1e9:9.4f} gwei  work {mref['work_included']:.3f}  ref solve {dt:.1f} s", flush=True)
        del tx, E_ref, S_ref, w_ref

    df = pd.DataFrame(rows)

    main_rule = grid["cut_rule_main"]
    per_K = []
    for rule in rules:
        for K in Ks:
            d = df[(df.K == K) & (df.rule == rule)]
            worst_B = d.loc[d.B_rel_err.idxmax()]
            worst_w = d.loc[d.max_work_err_pp.idxmax()]
            per_K.append(dict(K=K, rule=rule, all_cells_pass=bool(d.passes.all()), all_cells_pass_overall_only=bool(d.passes_overall_only.all()),
                              n_cells_fail=int((~d.passes).sum()), max_B_rel_err=float(d.B_rel_err.max()), worst_B_cell=worst_B.cell,
                              max_work_err_pp=float(d.work_err_pp.max()),
                              **{f"max_work_{g}_err_pp": float(d[f"work_{g}_err_pp"].max()) for g in G},
                              max_any_work_err_pp=float(d.max_work_err_pp.max()), worst_work_cell=worst_w.cell,
                              max_util_exec_err_pp=float(d.util_exec_err_pp.max())))
    pk = pd.DataFrame(per_K)

    def smallest_passing(rule, K_list):
        x = pk[(pk.rule == rule) & pk.K.isin(K_list) & pk.all_cells_pass]
        return int(x.K.min()) if len(x) else None

    def worst_cells(K, rule):
        d = df[(df.K == K) & (df.rule == rule)]
        cols = ["cell", "B_rel_err", "work_err_pp", "max_work_err_pp"]
        return (d.sort_values("max_work_err_pp", ascending=False).head(5)[cols].to_dict("records")
                + d.sort_values("B_rel_err", ascending=False).head(5)[cols].to_dict("records"))

    K_wq, K_log = smallest_passing(main_rule, Ks), smallest_passing(LOG_RULE, Ks)
    n_cells = df.cell.nunique()
    worst = []
    if K_wq is not None:
        K_star, rule_star = K_wq, main_rule
        reason = f"smallest K passing the rule under {main_rule} in all {n_cells} cells"
    elif K_log is not None:
        K_star, rule_star = K_log, LOG_RULE
        reason = f"no K up to {max(Ks)} passes under {main_rule}; smallest K passing under log_equal in all {n_cells} cells"
    else:
        K_star, rule_star = max(Ks), LOG_RULE
        reason = f"no K up to {max(Ks)} passes under either cut rule; K = {K_star} with log_equal, worst cells reported"
        worst = worst_cells(K_star, rule_star)
    K_plan = smallest_passing(main_rule, Ks_plan)
    plan_literal = dict(K=K_plan if K_plan is not None else int(K_max), rule=main_rule, passes=K_plan is not None,
                        worst_cells=[] if K_plan is not None else worst_cells(int(K_max), main_rule))
    rule_star_classes = C._RULE_ALIASES.get(rule_star, rule_star)

    df["selection_rule"] = SELECTION_RULE
    df["deviation_from_plan"] = DEVIATION
    df["chosen"] = (df.K == K_star) & (df.rule == rule_star)
    df.to_csv(OUT_CSV, index=False)
    passing_o = pk[(pk.rule == main_rule) & pk.all_cells_pass_overall_only]
    K_overall = int(passing_o.K.min()) if len(passing_o) else None
    chk = pk[(pk.K == K_star) & (pk.rule != rule_star)].to_dict("records")
    out = dict(K=K_star, rule=rule_star_classes, rule_in_k_selection_csv=rule_star, reason=reason,
               selection_rule=SELECTION_RULE, deviation_from_plan=DEVIATION, plan_literal_choice=plan_literal,
               smallest_passing_K=dict(work_quantile=K_wq, log_equal=K_log),
               K_if_overall_work_only_work_quantile=K_overall,
               criteria=dict(B_star_rel_err_max=tol_B, work_included_err_pp_max=tol_w, work_errors_checked=["overall", *G],
                             cells=int(n_cells), K_values=Ks),
               per_K=per_K, other_cut_rule_at_chosen_K=chk, worst_cells_if_none_passes=worst, kappa_pq_by_floor_rule=kappa_by_rule,
               coverage=coverage,
               note=("partial data: rerun s1c, s3a_static and this script on the full set" if not coverage["complete"] else "full set"),
               timing=dict(load_tx_seconds=timing["load_tx"], reference_solve_seconds_mean=float(np.mean(timing["reference_solve_seconds"])),
                           reference_solve_seconds_total=float(np.sum(timing["reference_solve_seconds"])),
                           class_solve_seconds_total=timing["class_solve_seconds"], total_seconds=time.perf_counter() - t_all),
               generated_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), script="scripts/s1f_choose_k.py")
    OUT_JSON.write_text(json.dumps(out, indent=2, default=float) + "\n")
    print(pk.to_string(index=False, columns=["K", "rule", "all_cells_pass", "n_cells_fail", "max_B_rel_err", "max_work_err_pp",
                                             *[f"max_work_{g}_err_pp" for g in G], "max_util_exec_err_pp"]))
    print(f"chosen K = {K_star} ({rule_star}); smallest passing: work_quantile {K_wq}, log_equal {K_log}; "
          f"plan's literal rule K = {plan_literal['K']}; total {out['timing']['total_seconds']:.0f} s")


if __name__ == "__main__":
    main()
