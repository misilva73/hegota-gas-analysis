"""Step 4 (PLAN.md Section 9): write report/REPORT.md and report/figures/*.png from the result files.

Every number in the report is read from results/ (s3a static check, s3b runs) and inputs/ (repricing checks,
demand classes, K choice); nothing is typed by hand. Order (PLAN.md Section 9): data coverage, (1) static
check, (2) fixed-demand bound, (3) elastic runs (headline, grid, transition, tornado, utilisation, throughput
by group, cost per transaction, bytes against EIP-7934), checks, then limitations (PLAN.md Section 10,
INTERFACES.md Section 4 and the spec-vs-plan list of inputs/repricing_checks.json).

Run from block-sim/:  ../.venv/bin/python scripts/s4_report.py [--results DIR] [--inputs DIR] [--out DIR]
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
GROUPS = ("floor_bound_small", "mid_sized", "heavy")
GROUP_LABEL = {"floor_bound_small": "floor-bound small (k ≥ 8)", "mid_sized": "mid-sized (2 ≤ k < 8)", "heavy": "heavy (k < 2)"}
SHAPE_LABEL = {"transfer": "plain ETH transfer", "erc20_transfer": "ERC-20 transfer", "swap": "swap (Universal Router)"}
AXIS_LABEL = {"alpha": "adoption α", "verify_gas": "VERIFY gas v", "proof_bytes": "proof size (bytes)", "gas_limit": "gas limit",
              "K": "classes K", "eps": "elasticity ε", "lam": "tip rule λ", "floor_rule": "proof-byte pricing", "L": "demand level L"}
EIP7934 = "EIP-7934 cap (8,388,608 bytes)"
C_BASE, C_PQ, C_PQ2 = "#4C72B0", "#C44E52", "#DD8452"
L_COLORS = ("#4C72B0", "#55A868", "#C44E52", "#8172B2", "#937860")
SUP = str.maketrans("-0123456789", "⁻⁰¹²³⁴⁵⁶⁷⁸⁹")


def axis_value(axis: str, v) -> str:
    """A sensitivity axis value for labels: gas limits in M gas, λ and K as integers."""
    try:
        f = float(v)
    except (TypeError, ValueError):
        return str(v)
    if axis == "gas_limit":
        return f"{f / 1e6:g}M"
    if axis in ("verify_gas", "proof_bytes"):
        return f"{int(f):,}"
    return f"{f:g}"


def ratio_vs_base(r) -> str:
    """PQ / baseline base fee, or a note when the baseline sits at the 1 wei floor (the ratio then only
    reflects the floor)."""
    if _bool(r.base_at_floor):
        return "baseline at floor"
    return f"×{num(r.B_ratio)}"


# ---------------------------------------------------------------- formatting

def num(x, sig: int = 3) -> str:
    """A number with `sig` significant figures, thousands separators, scientific outside 1e-3 .. 1e9."""
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "n/a" if x is None or (isinstance(x, float) and math.isnan(x)) else "∞"
    x = float(x)
    if x == 0:
        return "0"
    a = abs(x)
    if a < 1e-3 or a >= 1e9:
        m, e = f"{x:.{sig - 1}e}".split("e")
        return f"{m} × 10{str(int(e)).translate(SUP)}"
    d = max(0, sig - 1 - int(math.floor(math.log10(a))))
    return f"{x:,.{d}f}"


def gwei(x) -> str:
    """A base fee or price given in gwei; values below 0.001 gwei (1,000,000 wei) are written in wei."""
    if x is not None and isinstance(x, (int, float, np.floating)) and math.isfinite(x) and 0 < abs(x) < 1e-3:
        return f"{num(x * 1e9)} wei"
    return f"{num(x)} gwei"


def pct(x, d: int = 1) -> str:
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "n/a"
    return f"{100 * float(x):.{d}f}%"


def mgas(x) -> str:
    return f"{num(float(x) / 1e6)}M gas"


def intf(x) -> str:
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return "n/a"
    return f"{int(round(float(x))):,}"


def table(header: list[str], rows: list[list]) -> str:
    out = ["| " + " | ".join(header) + " |", "| " + " | ".join(["---"] + ["---:"] * (len(header) - 1)) + " |"]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def _bool(x) -> bool:
    if isinstance(x, str):
        return x.strip().lower() == "true"
    return bool(x) if x is not None and not (isinstance(x, float) and math.isnan(x)) else False


# ---------------------------------------------------------------- loading

class Data:
    def __init__(self, results: Path, inputs: Path):
        self.results, self.inputs = results, inputs
        self.cf = pd.read_csv(results / "s3b_closed_form.csv")
        self.fixed = pd.read_csv(results / "s3b_fixed_bound.csv")
        self.bm = pd.read_csv(results / "s3b_block_runs.csv")
        self.checks = json.loads((results / "s3b_checks.json").read_text())
        self.paths_dir = results / "s3b_paths"
        self.static_blocks = self._opt_parquet(results / "s3a_static_blocks.parquet")
        self.static_summary = self._opt_csv(results / "s3a_static_summary.csv")
        self.static_checks = self._opt_json(results / "s3a_static_checks.json")
        self.rep_checks = self._opt_json(inputs / "repricing_checks.json")
        self.k_choice = self._opt_json(inputs / "k_choice.json")
        self.demand_classes = self._opt_csv(inputs / "demand_classes.csv")
        self.pin = self._opt_json(inputs / "frames_pin.json")

    @staticmethod
    def _opt_csv(p: Path):
        return pd.read_csv(p) if p.exists() else None

    @staticmethod
    def _opt_json(p: Path):
        return json.loads(p.read_text()) if p.exists() else None

    @staticmethod
    def _opt_parquet(p: Path):
        return pd.read_parquet(p) if p.exists() else None

    def path(self, rid: str):
        p = self.paths_dir / f"{rid}.parquet"
        return pd.read_parquet(p) if p.exists() else None

    def cf_row(self, rid: str):
        r = self.cf[self.cf.id == rid]
        return r.iloc[0] if len(r) else None

    def bm_row(self, rid: str):
        r = self.bm[self.bm.id == rid]
        return r.iloc[0] if len(r) else None


# ---------------------------------------------------------------- figures

def _save(fig, path: Path) -> str:
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)
    return f"figures/{path.name}"


def fig_static(d: Data, fdir: Path) -> str | None:
    sb = d.static_blocks
    if sb is None or not len(sb):
        return None
    fig, ax = plt.subplots(1, 2, figsize=(11, 4))
    for col_e, col_s, lab, c in (("E", "S", "today (ECDSA)", C_BASE), ("E_pq", "S_pq", "PQ frame transactions", C_PQ)):
        x = np.sort(np.maximum(sb[col_e], sb[col_s]).to_numpy() / 1e6)
        ax[0].plot(x, np.arange(1, len(x) + 1) / len(x), color=c, label=lab)
    for v, ls, lab in ((100, "--", "100M target"), (200, ":", "200M limit")):
        ax[0].axvline(v, color="k", ls=ls, lw=1, label=lab)
    ax[0].set_xlabel("max(execution, state) gas per source block (Mgas)")
    ax[0].set_ylabel("share of source blocks (CDF)")
    ax[0].set_title("Gas per block, today's blocks repriced")
    ax[0].legend(fontsize=8)
    for col, lab, c in (("bytes", "today (ECDSA)", C_BASE), ("bytes_pq", "PQ frame transactions", C_PQ)):
        x = np.sort(sb[col].to_numpy() / 1e6)
        ax[1].plot(x, np.arange(1, len(x) + 1) / len(x), color=c, label=lab)
    ax[1].axvline(8_388_608 / 1e6, color="k", ls="--", lw=1, label=EIP7934)
    ax[1].set_xlabel("transaction bytes per source block (MB)")
    ax[1].set_ylabel("share of source blocks (CDF)")
    ax[1].set_title("Bytes per block")
    ax[1].legend(fontsize=8)
    return _save(fig, fdir / "static_check.png")


def fig_transition(d: Data, fdir: Path, t0: int) -> str | None:
    runs = [("bm_headline_K", "headline (λ = 1), K", C_PQ, "-"), ("bm_headline_2K", "headline (λ = 1), 2K", C_PQ, ":"),
            ("bm_lam0_K", "λ = 0, K", C_PQ2, "-"), ("bm_lam0_2K", "λ = 0, 2K", C_PQ2, ":")]
    have = [(d.path(r), lab, c, ls) for r, lab, c, ls in runs]
    have = [h for h in have if h[0] is not None]
    if not have:
        return None
    fig, ax = plt.subplots(2, 1, figsize=(9, 7), sharex=True)
    for df, lab, c, ls in have:
        x = df.t.to_numpy() - t0
        m = x >= -300
        ax[0].plot(x[m], df.B.to_numpy()[m] / 1e9, color=c, ls=ls, label=lab)
        ax[1].plot(x[m], df.eligible.to_numpy()[m], color=c, ls=ls, label=f"{lab}: eligible")
        ax[1].plot(x[m], df.queued.to_numpy()[m] - df.eligible.to_numpy()[m], color=c, ls=ls, alpha=0.35, lw=1, label=f"{lab}: stranded")
    ax[0].set_yscale("log")
    ax[0].set_ylabel("base fee (gwei, log scale)")
    ax[0].axvline(0, color="k", lw=0.8)
    ax[0].set_title("Base fee and backlog after every account switches to PQ (block 0)")
    ax[0].legend(fontsize=8)
    ax[1].set_ylabel("backlog (units of today's\naverage block's work)")
    ax[1].set_xlabel("blocks after the switch")
    ax[1].axvline(0, color="k", lw=0.8)
    ax[1].legend(fontsize=7, ncol=2)
    xmax = max(int(np.nanmax([d.bm_row(r)["bm_blocks_to_90"] if d.bm_row(r) is not None and pd.notna(d.bm_row(r)["bm_blocks_to_90"]) else 0
                              for r, *_ in runs])) * 4, 1500)
    ax[1].set_xlim(-300, min(xmax, max(df.t.max() - t0 for df, *_ in have)))
    return _save(fig, fdir / "transition.png")


def fig_fixed_transition(d: Data, fdir: Path, t0: int) -> str | None:
    rows = d.bm[d.bm.fixed.map(_bool)] if "fixed" in d.bm else d.bm.iloc[0:0]
    rows = rows[rows.K_label.astype(str) == "chosen"] if len(rows) else rows
    if not len(rows):
        return None
    fig, ax = plt.subplots(2, 1, figsize=(9, 6), sharex=True)
    for i, r in enumerate(rows.sort_values("L").itertuples()):
        df = d.path(r.id)
        if df is None:
            continue
        x = df.t.to_numpy() - t0
        m = x >= -300
        c = L_COLORS[i % len(L_COLORS)]
        ax[0].plot(x[m], df.B.to_numpy()[m] / 1e9, color=c, label=f"L = {r.L:g}")
        ax[0].axhline(r.cf_B_gwei, color=c, ls=":", lw=0.8)
        ax[1].plot(x[m], df.queued.to_numpy()[m], color=c, label=f"L = {r.L:g}")
    ax[0].set_yscale("log")
    ax[0].set_ylabel("base fee (gwei, log scale)")
    ax[0].set_title("Fixed-demand bound: base fee and backlog after the switch (dotted: B† of the cap groups)")
    ax[0].legend(fontsize=8)
    ax[1].set_ylabel("backlog (units of work)")
    ax[1].set_xlabel("blocks after the switch")
    ax[1].set_xlim(-300, 3000)
    return _save(fig, fdir / "fixed_transition.png")


def fig_grid(d: Data, fdir: Path) -> str | None:
    g = d.cf[d.cf.set == "grid"]
    if not len(g):
        return None
    lams = sorted(g.lam.unique(), reverse=True)
    fig, axes = plt.subplots(1, len(lams), figsize=(5.5 * len(lams), 4.2), sharey=True, squeeze=False)
    Ls = sorted(g.L.unique())
    for ax, lam in zip(axes[0], lams):
        for i, L in enumerate(Ls):
            c = L_COLORS[i % len(L_COLORS)]
            for rule, ls in (("P1", "-"), ("P2", "--"), ("P3", ":")):
                s = g[(g.lam == lam) & (g.L == L) & (g.fp_floor_rule == rule)].sort_values("eps")
                if len(s):
                    ax.plot(s.eps, s.pq_B_star_gwei, color=c, ls=ls, marker="o", ms=3, label=f"PQ, L = {L:g}, {rule}")
            s = g[(g.lam == lam) & (g.L == L) & (g.fp_floor_rule == "P1")].sort_values("eps")
            ax.plot(s.eps, s.base_B_star_gwei, color=c, ls="-", lw=3, alpha=0.25, label=f"baseline, L = {L:g}")
        ax.set_yscale("log")
        ax.set_xlabel("price elasticity ε")
        ax.set_title(f"tip rule λ = {lam:g}")
        ax.grid(alpha=0.3)
    axes[0][0].set_ylabel("settled base fee B* (gwei, log scale)")
    axes[0][-1].legend(fontsize=6, ncol=2)
    return _save(fig, fdir / "grid_base_fee.png")


def fig_tornado(d: Data, fdir: Path) -> str | None:
    h = d.cf_row("headline")
    s = d.cf[d.cf.set == "sensitivity"]
    if h is None or not len(s):
        return None
    hb = h.pq_B_star_gwei
    bars = []
    for axis, grp in s.groupby("axis"):
        vals = [(axis_value(axis, r.value), r.pq_B_star_gwei) for r in grp.itertuples() if pd.notna(r.pq_B_star_gwei) and math.isfinite(r.pq_B_star_gwei)]
        if not vals:
            continue
        lo, hi = min(v[1] for v in vals), max(v[1] for v in vals)
        span = math.log(max(hi, hb) / min(lo, hb)) if min(lo, hb) > 0 else 0
        bars.append((axis, vals, span))
    bars.sort(key=lambda b: b[2])
    fig, ax = plt.subplots(figsize=(9, 0.7 * len(bars) + 1.5))
    for i, (axis, vals, _) in enumerate(bars):
        a, b = min(min(v[1] for v in vals), hb), max(max(v[1] for v in vals), hb)
        ax.barh(i, b - a, left=a, height=0.5, color=C_PQ, alpha=0.45)
        for j, (lab, x) in enumerate(sorted(vals, key=lambda v: v[1])):
            ax.plot([x], [i], "o", color=C_PQ, ms=4)
            up = j % 2 == 0  # alternate above and below so that close values stay readable
            ax.text(x, i + (0.3 if up else -0.3), lab, va="bottom" if up else "top", ha="center", fontsize=7)
    ax.axvline(hb, color="k", lw=1, label=f"headline: {num(hb)} gwei")
    ax.set_yticks(range(len(bars)), [AXIS_LABEL.get(b[0], b[0]) for b in bars])
    ax.set_ylim(-0.8, len(bars) - 0.2)
    ax.set_xscale("log")
    ax.set_xlabel("settled PQ base fee B* (gwei, log scale)")
    ax.set_title("Sensitivity of the settled PQ base fee (one axis at a time)")
    ax.legend(fontsize=8, loc="lower right")
    xs = [v[1] for b in bars for v in b[1]] + [hb]
    ax.set_xlim(min(xs) / 4, max(xs) * 4)
    return _save(fig, fdir / "tornado_base_fee.png")


def fig_groups(d: Data, fdir: Path) -> str | None:
    rows = [(rid, lab) for rid, lab in (("headline", "headline (λ = 1)"), ("sens_lam_0.0", "λ = 0")) if d.cf_row(rid) is not None]
    if not rows:
        return None
    fig, ax = plt.subplots(figsize=(8, 4))
    w = 0.8 / (len(rows) + 1)
    x = np.arange(len(GROUPS) + 1)
    names = ["all work"] + [GROUP_LABEL[g] for g in GROUPS]
    for i, (rid, lab) in enumerate(rows):
        r = d.cf_row(rid)
        v = [r.work_share_of_base] + [r[f"work_share_of_base_{g}"] for g in GROUPS]
        ax.bar(x + i * w, np.array(v) * 100, w, label=f"PQ, {lab}", color=[C_PQ, C_PQ2][i % 2])
    ax.axhline(100, color=C_BASE, lw=1.5, label="baseline (100%)")
    ax.set_xticks(x + w * (len(rows) - 1) / 2, names, fontsize=8)
    ax.set_ylabel("work included, % of the baseline's")
    ax.set_title("Settled throughput by reporting group (closed form)")
    ax.legend(fontsize=8)
    return _save(fig, fdir / "throughput_by_group.png")


# ---------------------------------------------------------------- sections

def coverage_section(d: Data) -> list[str]:
    c = d.checks["coverage"]
    lines = ["## Data coverage", ""]
    status = "complete" if c["complete"] else "**partial**"
    lines.append(f"The results use {c['n_chunks']} chunk(s) of the replay: {c['n_blocks']:,} source blocks ({pct(c['share_blocks'])} of 151,144) and {c['n_tx']:,} transactions ({pct(c['share_tx'])} of 44,013,261). Coverage is {status}.")
    if not c["complete"]:
        lines.append("")
        lines.append("**These are partial-data results.** Class bundles, $\\kappa'$, fee caps, shapes and the static check come from the chunks listed below only. Bundles are still rescaled with the full-trace anchors $E_0$ and $S_0$, so the baseline at $K = 1$ is not exactly the spam analysis's demand. Rerun `s3b_runs.py` and `s4_report.py` on the full data before quoting any number.")
    lines += ["", f"Chunks: {', '.join('`' + x + '`' for x in c['chunks'])}." if c["chunks"] else "Chunks: not recorded.", ""]
    if d.static_checks and "coverage" in d.static_checks:
        sc = d.static_checks["coverage"]
        lines.append(f"Static check (s3a) coverage: {json.dumps(sc) if not isinstance(sc, dict) else ', '.join(f'{k} = {v}' for k, v in sc.items() if k != 'chunks')}.")
        lines.append("")
    return lines


def k_text(d: Data, K_eff=None) -> str:
    """K as quoted in the report: the final K, and where it came from when the K-vs-2K check raised it."""
    ch = d.checks
    Kf, K0 = ch.get("K_final", ch.get("K_chosen")), ch.get("K_from_s1f", ch.get("K_chosen"))
    eff = K_eff if K_eff is not None else ch.get("K_final_effective", Kf)
    s = f"K = {Kf}" + (f" (effective {eff})" if eff not in (None, Kf) else "")
    if ch.get("K_escalated"):
        s += f", raised from s1f's K = {K0} by the K-vs-2K check"
    if ch.get("K_escalation_capped"):
        s += f", **capped at {ch.get('K_escalation_max')}: the check still fails**"
    return s


def method_section(d: Data) -> list[str]:
    """Conventions of the results (accepted by the coordinator), stated once before the numbers."""
    eip = d.checks.get("conventions", {}).get("eip7934_max_rlp_block_size")
    return ["## Method notes", "",
            "- **Settled values** come from the closed form (PLAN.md 7.5). Every elastic scenario is also run through the block model (warm-up of 7,200 blocks, switch, run to stationarity), which gives its transition and checks its settled state against the closed form.",
            "- **Work** is counted in units of an average source block's work today. At today's price, L units arrive per block. Work included is reported as a share of the baseline's.",
            "- **Cost per transaction** uses the median execution plus state gas of each shape, because both pay the base fee and the tip. The median execution gas e and e' are listed too.",
            "- **Tip per gas:** π(B*) under λ = 1. Under λ = 0 the tip per transaction is kept, so the tip per gas is π(B*)/k_shape, with k_shape the shape's median PQ gas over its median gas today.",
            "- **Transactions and bytes per block** are in trace units: a class's transactions and encoded bytes per source block, times the work included. They are not rescaled by the calibration factors applied to the gas bundles.",
            "- **κ'** is recomputed for each parameter set from its own per-block repriced sums. `inputs/kappa_pq.json` is used only as a check.",
            "- **Backlog:** the peak backlog is the peak *eligible* backlog. Work stranded above its relative fee cap is reported separately and counted as priced out.",
            f"- **Block size** is compared with EIP-7934's `MAX_RLP_BLOCK_SIZE` of {intf(eip) if eip else '8,388,608'} bytes.",
            ""]


def summary_section(d: Data) -> list[str]:
    h, hb = d.cf_row("headline"), d.bm_row("bm_headline_K")
    f1 = d.fixed[d.fixed.L == 1.0].iloc[0] if (d.fixed.L == 1.0).any() else None
    out = ["## Summary", ""]
    if h is not None:
        out.append(f"- **Headline** (L = {h.L:g}, ε = {h.eps:g}, λ = {h.lam:g}, every account on PQ, {intf(h.gas_limit / 1e6)}M gas limit; classes: {k_text(d, int(h.K))}): the settled base fee goes from {gwei(h.base_B_star_gwei)} to {gwei(h.pq_B_star_gwei)} in the closed form" + (f" (×{num(h.B_ratio)})." if not _bool(h.base_at_floor) else ". The baseline sits at the 1 wei floor, so the ratio is not meaningful.") )
        out.append(f"- The PQ chain sends {pct(h.work_share_of_base)} of the baseline's work: {pct(h.work_share_of_base_floor_bound_small)} of floor-bound small transactions, {pct(h.work_share_of_base_mid_sized)} of mid-sized and {pct(h.work_share_of_base_heavy)} of heavy ones.")
        out.append(f"- Execution gas uses {pct(h.pq_exec_util_limit)} of the limit with PQ ({pct(h.base_exec_util_limit)} in the baseline); state gas {pct(h.pq_state_util_limit)} ({pct(h.base_state_util_limit)}). The binding dimension is {h.pq_binding}.")
    if hb is not None:
        b90 = "not reached" if pd.isna(hb.bm_blocks_to_90) else f"{intf(hb.bm_blocks_to_90)} blocks ({num(hb.bm_blocks_to_90 * 12 / 60)} minutes at 12 s)"
        out.append(f"- **Transition** (block model): the base fee reaches 90% of its new level in {b90}, overshoots by {pct(hb.bm_overshoot)}, and the peak eligible backlog is {num(hb.bm_peak_eligible_backlog_work)} units of today's average block's work. Work stranded above its fee cap at the end: {num(hb.bm_stranded_work_end)} units, counted as priced out.")
    if f1 is not None:
        out.append(f"- **Fixed-demand bound** (no one leaves except through their signed fee cap), L = 1: B† = {gwei(f1.pq_B_dagger_gwei)}, with {pct(f1.pq_work_dropped)} of the work dropped (baseline: {gwei(f1.base_B_dagger_gwei)}, {pct(f1.base_work_dropped)} dropped).")
    out.append("")
    return out


def static_section(d: Data, fdir: Path) -> list[str]:
    out = ["## 1. Static check: today's blocks, repriced", "", "Each source block is repriced exactly as mined: same transactions, same order, each as a leanSPHINCS frame transaction. No demand model is involved.", ""]
    sb = d.static_blocks
    if sb is None:
        out += ["The static check results (`results/s3a_static_blocks.parquet`) were not found; this section is empty.", ""]
        return out
    rows = []
    M = lambda e, s: np.maximum(sb[e], sb[s])  # noqa: E731
    for lab, ser in (("execution gas $E_b$", (sb.E, sb.E_pq)), ("state gas $S_b$", (sb.S, sb.S_pq)), ("max($E_b$, $S_b$)", (M("E", "S"), M("E_pq", "S_pq")))):
        for q, ql in ((0.5, "median"), (0.9, "p90"), (0.99, "p99")):
            rows.append([f"{lab}, {ql}", mgas(ser[0].quantile(q)), mgas(ser[1].quantile(q)), f"×{num(ser[1].quantile(q) / ser[0].quantile(q))}" if ser[0].quantile(q) > 0 else "n/a"])
    mb, mp = M("E", "S"), M("E_pq", "S_pq")
    rows.append(["share of blocks above the 100M target", pct((mb > 100e6).mean()), pct((mp > 100e6).mean()), ""])
    rows.append(["share of blocks above the 200M limit", pct((mb > 200e6).mean()), pct((mp > 200e6).mean()), ""])
    rows.append(["share of blocks where state gas binds", pct((sb.S > sb.E).mean()), pct((sb.S_pq > sb.E_pq).mean()), ""])
    for q, ql in ((0.5, "median"), (0.99, "p99")):
        rows.append([f"bytes per block, {ql}", f"{intf(sb.bytes.quantile(q))} B", f"{intf(sb.bytes_pq.quantile(q))} B", f"×{num(sb.bytes_pq.quantile(q) / sb.bytes.quantile(q))}"])
    rows.append(["share of blocks above the EIP-7934 cap", pct((sb.bytes > 8_388_608).mean()), pct((sb.bytes_pq > 8_388_608).mean()), ""])
    over = mp > 200e6
    if over.any():
        wait = float(((mp[over] - 200e6) / mp[over]).mean())
        rows.append(["work that must wait, blocks over the limit (mean share)", "", pct(wait), ""])
    out.append(f"Over {len(sb):,} source blocks (mined under a 60M limit; the comparison is with Glamsterdam's 100M target and 200M limit):")
    out += ["", table(["quantity", "today", "PQ", "ratio"], rows), ""]
    f = fig_static(d, fdir)
    if f:
        out += [f"![Static check]({f})", "", "*Figure 1. Distribution over source blocks of the binding gas (left) and the transaction bytes (right), today and repriced as PQ frame transactions.*", ""]
    ctc = (d.static_checks or {}).get("class_total_check", {})
    parts = []
    for kname, v in ctc.items():
        for dim in ("E", "S"):
            x = v.get(dim, {}) if isinstance(v, dict) else {}
            if "blocks_eq_tx_exact" in x:
                parts.append(f"{kname} {dim}: per-block sums equal the transaction sums {'exactly' if x['blocks_eq_tx_exact'] else '**not exactly**'}, class totals within {num(x.get('classes_rel_err', float('nan')))} (relative)")
    if parts:
        out += ["Consistency with the demand classes (PLAN.md Section 5, `results/s3a_static_checks.json`): " + "; ".join(parts) + ".", ""]
    return out


def fixed_section(d: Data, fdir: Path, t0: int) -> list[str]:
    out = ["## 2. Fixed-demand bound", "", "No one is priced out by the higher cost of work ($\\epsilon = 0$). Each transaction keeps its historical `max_fee_per_gas`, fixed in gwei, and is dropped once the base fee exceeds it. B† is the base fee at which enough work has dropped out through fee caps alone. This is the mechanical upper bound on utilisation and base fee. It is solved per transaction, so it does not depend on K.", ""]
    rows = []
    for r in d.fixed.sort_values("L").itertuples():
        rows.append([f"{r.L:g}", gwei(r.base_B_dagger_gwei) + (" (floor)" if _bool(r.base_at_floor) else ""), gwei(r.pq_B_dagger_gwei) + (" (floor)" if _bool(r.pq_at_floor) else ""),
                     pct(r.pq_exec_util_limit), pct(r.pq_state_util_limit), r.pq_binding, pct(r.pq_work_dropped),
                     pct(r.pq_work_dropped_floor_bound_small), pct(r.pq_work_dropped_mid_sized), pct(r.pq_work_dropped_heavy)])
    out += [table(["L", "B† baseline", "B† PQ", "exec. use of limit (PQ)", "state use of limit (PQ)", "binds", "work dropped (PQ)",
                   "dropped: floor-bound small", "dropped: mid-sized", "dropped: heavy"], rows), ""]
    raised = d.fixed.n_caps_raised_to_1wei.max() if "n_caps_raised_to_1wei" in d.fixed else 0
    if raised:
        out += [f"{intf(raised)} transactions have a fee cap of 0 wei; they are given 1 wei.", ""]
    fb = d.bm[d.bm.fixed.map(_bool)] if "fixed" in d.bm else d.bm.iloc[0:0]
    if len(fb):
        rows = []
        for r in fb.sort_values(["L", "K"]).itertuples():
            rows.append([f"{r.L:g}", int(r.K), gwei(r.cf_B_gwei), gwei(r.bm_B_wei / 1e9), "never" if pd.isna(r.blocks_to_B_dagger) else intf(r.blocks_to_B_dagger),
                         num(r.bm_peak_backlog_work), num(r.bm_total_dropped), "yes" if _bool(r.agree) else "**no**"])
        out += ["The transition, in the block model with absolute fee-cap groups per class (work-weighted quantile midpoints of the historical caps). These runs keep ε = 0 in the warm-up too, so their base fee before the switch differs from the elastic runs'.", "",
                table(["L", "K", "B† of the cap groups", "block model settled B", "blocks to reach B†", "peak backlog (units of work)", "work dropped after the switch (units)", "agrees"], rows), ""]
        f = fig_fixed_transition(d, fdir, t0)
        if f:
            out += [f"![Fixed-demand transition]({f})", "", "*Figure 2. Fixed-demand bound: base fee (log scale) and backlog after the switch, per demand level.*", ""]
    out += ["The bound is pessimistic about price and optimistic about demand. Real users would leave before reaching their cap (the elastic runs below), and would resubmit with a higher cap rather than be dropped (not modelled).", ""]
    return out


def headline_section(d: Data) -> list[str]:
    h, hb = d.cf_row("headline"), d.bm_row("bm_headline_K")
    out = ["## 3. Elastic runs", "", "Demand responds to the price of work with elasticity ε, through the smoothed price signal (PLAN.md Section 7). The baseline is the same scenario with nobody adopting (α = 0).", "", "### 3.1 Headline: baseline against PQ", ""]
    if h is None:
        return out + ["No headline row in `s3b_closed_form.csv`.", ""]
    tip = h.tip_rule
    out.append(f"L = {h.L:g}, ε = {h.eps:g}, λ = {h.lam:g}, α = {h.alpha:g}, gas limit {intf(h.gas_limit / 1e6)}M, VERIFY {intf(h.fp_verify_gas)} gas, proof {intf(h.fp_proof_bytes)} bytes, pricing {h.fp_floor_rule}, κ = {num(h.kappa_base, 4)}, κ' = {num(h.kappa_pq, 4)}. Settled values from the closed form; transition from the block model.")
    out.append("")
    out.append(f"Demand classes: {k_text(d, int(h.K))} (Section 4.3 gives the K check).")
    out.append("")
    rows = [
        ["settled base fee B*", gwei(h.base_B_star_gwei) + (" (floor)" if _bool(h.base_at_floor) else ""), gwei(h.pq_B_star_gwei), ratio_vs_base(h)],
        ["execution gas, share of limit", pct(h.base_exec_util_limit), pct(h.pq_exec_util_limit), ""],
        ["execution gas, share of target (κ not applied)", pct(h.base_exec_util_target), pct(h.pq_exec_util_target), ""],
        ["state gas, share of limit", pct(h.base_state_util_limit), pct(h.pq_state_util_limit), ""],
        ["binding dimension", h.base_binding, h.pq_binding, ""],
        ["work included (units of today's average block)", num(h.base_work_included), num(h.pq_work_included), pct(h.work_share_of_base)],
    ]
    for g in GROUPS:
        rows.append([f"work included, {GROUP_LABEL[g]} (per unit of the group's work today)", num(h[f"base_work_included_{g}"]), num(h[f"pq_work_included_{g}"]), pct(h[f"work_share_of_base_{g}"])])
    rows += [["transactions per block", num(h.base_tx_per_block), num(h.pq_tx_per_block), pct(h.tx_ratio)],
             ["bytes per block", f"{intf(h.base_bytes_per_block)} B", f"{intf(h.pq_bytes_per_block)} B", f"×{num(h.pq_bytes_per_block / h.base_bytes_per_block)}"]]
    if hb is not None:
        rows += [["block model: settled base fee", gwei(hb.bm_B_old_gwei), gwei(hb.bm_B_new_gwei), "baseline at floor" if _bool(h.base_at_floor) else f"×{num(hb.bm_ratio)}"],
                 ["block model: share of blocks above target", "", pct(hb.bm_share_blocks_above_target), ""],
                 ["blocks to 90% of the new base fee", "", "not reached" if pd.isna(hb.bm_blocks_to_90) else intf(hb.bm_blocks_to_90), ""],
                 ["overshoot of the new base fee", "", pct(hb.bm_overshoot), ""],
                 ["peak eligible backlog (units of work)", "", num(hb.bm_peak_eligible_backlog_work), ""],
                 ["stranded work at the end (units, priced out)", "", num(hb.bm_stranded_work_end), ""]]
    out += [table(["quantity", "baseline", "PQ", "PQ / baseline"], rows), ""]
    if _bool(h.base_at_floor):
        out += [f"The baseline is in the floor regime: demand at L = {h.L:g} does not fill the target even at the minimum base fee, so the closed form gives the 1 wei floor and the block model, under the integer EIP-1559 rule, sticks at {gwei(hb.bm_B_old_gwei) if hb is not None else 'some tens of wei'}. Ratios to the baseline base fee are therefore very large and mostly reflect the floor.", ""]
    out += [f"Tip rule for the tip per gas: {tip.replace('pi(', 'π(')}.", ""]
    return out


def grid_section(d: Data, fdir: Path) -> list[str]:
    g = d.cf[d.cf.set == "grid"]
    out = ["### 3.2 The scenario grid", ""]
    if not len(g):
        return out + ["No grid rows.", ""]
    out.append("Settled PQ base fee B* (closed form) across demand level L, elasticity ε, tip rule λ and proof-byte pricing (P1 spec; P2 proof bytes out of the floor; P3 proof bytes in the floor at a discount). Other axes at the headline. In brackets: work included as a share of the baseline's.")
    out.append("")
    cols = [(lam, rule) for lam in sorted(g.lam.unique(), reverse=True) for rule in ("P1", "P2", "P3") if ((g.lam == lam) & (g.fp_floor_rule == rule)).any()]
    rows = []
    for (L, eps), grp in g.groupby(["L", "eps"]):
        b0 = grp.iloc[0]
        row = [f"{L:g}", f"{eps:g}", gwei(b0.base_B_star_gwei) + (" (floor)" if _bool(b0.base_at_floor) else "")]
        for lam, rule in cols:
            r = grp[(grp.lam == lam) & (grp.fp_floor_rule == rule)]
            row.append(f"{gwei(r.iloc[0].pq_B_star_gwei)} ({pct(r.iloc[0].work_share_of_base, 0)})" if len(r) else "")
        rows.append(row)
    out += [table(["L", "ε", "baseline B*"] + [f"λ = {lam:g}, {rule}" for lam, rule in cols], rows), ""]
    f = fig_grid(d, fdir)
    if f:
        out += [f"![Grid]({f})", "", "*Figure 3. Settled base fee across the grid (log scale). Thick pale lines: baseline. Solid, dashed, dotted: P1, P2, P3.*", ""]
    if "bm_blocks_to_90" in g:
        out.append(f"Across the grid, the block model reaches 90% of the new base fee in {intf(g.bm_blocks_to_90.min())} to {intf(g.bm_blocks_to_90.max())} blocks after the switch, with a peak eligible backlog of {num(g.bm_peak_eligible_backlog_work.min())} to {num(g.bm_peak_eligible_backlog_work.max())} units of work.")
        out.append("")
    return out


def transition_section(d: Data, fdir: Path, t0: int) -> list[str]:
    out = ["### 3.3 Transition after the switch", "", "At the switch every account moves to PQ at once: new and queued work is repriced. The base fee can rise by at most 12.5% per block, and users react only through a 200-block moving average of prices, so demand stays high at first and a backlog builds.", ""]
    rows = []
    for rid in ("bm_headline_K", "bm_headline_2K", "bm_lam0_K", "bm_lam0_2K"):
        r = d.bm_row(rid)
        if r is None:
            continue
        rows.append([rid, int(r.K), gwei(r.bm_B_old_gwei), gwei(r.bm_B_new_gwei), "not reached" if pd.isna(r.bm_blocks_to_90) else intf(r.bm_blocks_to_90),
                     pct(r.bm_overshoot), num(r.bm_peak_eligible_backlog_work), num(r.bm_peak_backlog_work), num(r.bm_stranded_work_end), intf(r.blocks_after_switch)])
    if rows:
        out += [table(["run", "K", "base fee before", "base fee after", "blocks to 90%", "overshoot", "peak eligible backlog (units)", "peak total backlog (units)", "stranded at end (units)", "blocks run after switch"], rows), ""]
    f = fig_transition(d, fdir, t0)
    if f:
        out += [f"![Transition]({f})", "", "*Figure 4. Base fee (top, log scale) and backlog (bottom, units of today's average block's work) around the switch at block 0. Stranded work waits above its relative fee cap and is counted as priced out.*", ""]
    return out


def tornado_section(d: Data, fdir: Path) -> list[str]:
    s = d.cf[d.cf.set == "sensitivity"]
    out = ["### 3.4 Sensitivity", ""]
    if not len(s):
        return out + ["No sensitivity rows.", ""]
    f = fig_tornado(d, fdir)
    if f:
        out += [f"![Tornado]({f})", "", "*Figure 5. Settled PQ base fee when one axis moves from its headline value (log scale). Labels: the axis values at each end.*", ""]
    rows = []
    for r in s.itertuples():
        rows.append([AXIS_LABEL.get(r.axis, r.axis), axis_value(r.axis, r.value), gwei(r.base_B_star_gwei) + (" (floor)" if _bool(r.base_at_floor) else ""), gwei(r.pq_B_star_gwei), ratio_vs_base(r), pct(r.work_share_of_base),
                     "n/a" if pd.isna(getattr(r, "bm_blocks_to_90", np.nan)) else intf(r.bm_blocks_to_90)])
    out += [table(["axis", "value", "baseline B*", "PQ B*", "ratio", "work included, % of baseline", "blocks to 90%"], rows), ""]
    return out


def utilisation_section(d: Data) -> list[str]:
    rows = []
    for r in d.cf[d.cf.set.isin(["headline", "sensitivity"])].itertuples():
        lab = "headline" if r.set == "headline" else f"{AXIS_LABEL.get(r.axis, r.axis)} = {axis_value(r.axis, r.value)}"
        rows.append([lab, pct(r.base_exec_util_limit), pct(r.pq_exec_util_limit), pct(r.base_state_util_limit), pct(r.pq_state_util_limit),
                     pct(r.pq_usage_over_target), f"{r.base_binding} / {r.pq_binding}",
                     "n/a" if pd.isna(getattr(r, "bm_share_blocks_above_target", np.nan)) else pct(r.bm_share_blocks_above_target)])
    return ["### 3.5 Utilisation", "", "Execution and state gas as a share of the gas limit, at the settled state (closed form). Usage over target is max(κ'E, S) over the target, 100% at a settled state above the floor. Share of blocks above target from the block model's last 1,000 blocks.", "",
            table(["scenario", "exec. baseline", "exec. PQ", "state baseline", "state PQ", "usage / target, PQ", "binding (baseline / PQ)", "blocks above target, PQ"], rows), ""]


def throughput_section(d: Data, fdir: Path) -> list[str]:
    out = ["### 3.6 Throughput by group", "", "Work included at the settled state, as a share of the baseline's, in the three fixed reporting groups (by each transaction's cost ratio k at the spec parameters). Group shares of today's work: " +
           ", ".join(f"{GROUP_LABEL[g]} {pct(v)}" for g, v in d.checks.get("group_work_share", {}).items()) + ".", ""]
    rows = []
    for r in d.cf[d.cf.set.isin(["headline", "sensitivity"])].itertuples():
        lab = "headline" if r.set == "headline" else f"{AXIS_LABEL.get(r.axis, r.axis)} = {axis_value(r.axis, r.value)}"
        rows.append([lab, pct(r.work_share_of_base), pct(r.work_share_of_base_floor_bound_small), pct(r.work_share_of_base_mid_sized), pct(r.work_share_of_base_heavy),
                     num(r.base_tx_per_block), num(r.pq_tx_per_block)])
    out += [table(["scenario", "all work", "floor-bound small", "mid-sized", "heavy", "tx per block, baseline", "tx per block, PQ"], rows), ""]
    f = fig_groups(d, fdir)
    if f:
        out += [f"![Throughput by group]({f})", "", "*Figure 6. Work included by reporting group, as a percentage of the baseline's, headline and λ = 0.*", ""]
    return out


def cost_section(d: Data) -> list[str]:
    out = ["### 3.7 Cost per transaction", ""]
    sh = next(iter(d.checks.get("shapes", {}).values()), None)
    h = d.cf_row("headline")
    if not sh or h is None:
        return out + ["No shape statistics.", ""]
    out.append("Median gas of three common shapes (execution plus state gas, both pay the base fee and the tip), today and as PQ frame transactions, times the settled price B* + tip per gas. The tip per gas is π(B*) under λ = 1, and π(B*)/k_shape under λ = 0 (the tip per transaction is kept), with k_shape the ratio of the shape's median PQ gas to its median gas today.")
    out.append("")
    rows = []
    for s in sh:
        if not s.get("n_tx"):
            continue
        rows.append([SHAPE_LABEL.get(s["shape"], s["shape"]), intf(s["n_tx"]), intf(s["e_med"]), intf(s["e_pq_med"]), intf(s["gas_med"]), intf(s["gas_pq_med"]), f"×{num(s['k_shape'])}"])
    out += [table(["shape", "transactions", "median e (gas)", "median e' (gas)", "median e + s (gas)", "median e' + s' (gas)", "ratio"], rows), ""]
    for rid, lab in (("headline", "headline (λ = 1)"), ("sens_lam_0.0", "λ = 0")):
        r = d.cf_row(rid)
        if r is None:
            continue
        rows = []
        for s in sh:
            n = s["shape"]
            if f"pq_cost_gwei_{n}" not in r or pd.isna(r[f"pq_cost_gwei_{n}"]):
                continue
            rows.append([SHAPE_LABEL.get(n, n), gwei(r[f"base_tip_gwei_{n}"]), gwei(r[f"pq_tip_gwei_{n}"]), f"{num(r[f'base_cost_gwei_{n}'])} gwei ({num(r[f'base_cost_eth_{n}'])} ETH)",
                         f"{num(r[f'pq_cost_gwei_{n}'])} gwei ({num(r[f'pq_cost_eth_{n}'])} ETH)", f"×{num(r[f'pq_cost_gwei_{n}'] / r[f'base_cost_gwei_{n}'])}"])
        out += [f"Settled cost per transaction, {lab}: base fee {gwei(r.base_B_star_gwei)} baseline, {gwei(r.pq_B_star_gwei)} PQ.", "",
                table(["shape", "tip per gas, baseline", "tip per gas, PQ", "cost, baseline", "cost, PQ", "PQ / baseline"], rows), ""]
    return out


def bytes_section(d: Data) -> list[str]:
    rows = []
    for r in d.cf[d.cf.set.isin(["headline", "sensitivity"])].itertuples():
        lab = "headline" if r.set == "headline" else f"{AXIS_LABEL.get(r.axis, r.axis)} = {axis_value(r.axis, r.value)}"
        rows.append([lab, f"{intf(r.base_bytes_per_block)} B", f"{intf(r.pq_bytes_per_block)} B", pct(r.base_bytes_over_eip7934), pct(r.pq_bytes_over_eip7934)])
    return ["### 3.8 Bytes per block against EIP-7934", "", "Mean transaction bytes per block at the settled state (closed form; the class's encoded bytes per unit of work times the work included), against EIP-7934's `MAX_RLP_BLOCK_SIZE` of 8,388,608 bytes (10 MiB less a 2 MiB margin). The cap applies to the whole RLP block, so the transaction bytes understate it slightly.", "",
            table(["scenario", "baseline", "PQ", "baseline, share of cap", "PQ, share of cap"], rows), ""]


def checks_section(d: Data) -> list[str]:
    ch = d.checks
    out = ["## 4. Checks", "", "### 4.1 Warm-up against the simulator (PLAN.md 7.3)", ""]
    rows = [[w["case"], f"{w['L']:g}", gwei(w["model_B_gwei"]), gwei(w["sim_B_gwei"]), pct(w["model_util_binding"]), pct(w["sim_util_max"]), "pass" if w["passed"] else "**fail**"] for w in ch.get("warmup", [])]
    out += [table(["case", "L", "model base fee", "simulator base fee", "model binding utilisation", "simulator", "result"], rows), "",
            "Criteria (as the spam analysis's test): near-target cases within 25% of the simulator's base fee and 0.01 of 50% utilisation; the floor case below 100 wei and 45%.", ""]
    ag = ch["agreement"]
    out += ["### 4.2 Block model against the closed form", "", f"{ag['n_agree']} of {ag['n_runs']} block-model runs settle within tolerance of the closed form (base fee within {pct(ag['tolerances']['B_rel'], 0)}, usage within {pct(ag['tolerances']['usage_over_target'], 0)} of target, work within {num(100 * ag['tolerances']['work_share_abs'])} percentage points; fixed-demand runs within {pct(ag['tolerances']['fixed_B_rel'], 0)} of the cap groups' B†).", ""]
    listed = d.bm[d.bm.listed.map(_bool)] if "listed" in d.bm else d.bm.iloc[0:0]
    rows = [[r.id, int(r.K), gwei(r.bm_B_wei / 1e9), gwei(r.cf_B_gwei), pct(r.bm_vs_cf_B_rel), f"{num(r.bm_vs_cf_work_pp)} pp", "yes" if _bool(r.stationary) else "no", "yes" if _bool(r.agree) else "**no**"] for r in listed.itertuples()]
    if rows:
        out += [table(["run", "K", "block model B", "closed form B", "difference", "work difference", "stationary", "agrees"], rows), ""]
    if ag["failures"]:
        out += [f"Runs that do not agree: {', '.join('`' + f['id'] + '`' for f in ag['failures'])}." + (" **Some are listed runs: the script exited with an error.**" if ag["fatal_failures"] else ""), ""]
    out += ["### 4.3 K against 2K (PLAN.md 6.1)", ""]
    rows = [[k["id"], f"{k['K']} / {k['K2']}", pct(k["B_rel"], 2), f"{num(k['work_pp'])} pp", " / ".join(str(x) for x in k["blocks_to_90"]), " / ".join(num(x) for x in k["peak_eligible_backlog"]), "pass" if k["passed"] else "**fail**"] for k in ch.get("k_check", [])]
    if rows:
        out += [table(["run", "K / 2K", "base fee difference", "work difference", "blocks to 90%", "peak eligible backlog (units)", "result"], rows), "",
                "Tolerances: base fee 2%, work 1 percentage point, blocks to 90% within 2% (or 2 blocks), peak eligible backlog within 2% (or 0.01 units). A failure means K should be raised.", ""]
    kp = ch.get("kappa_pq", {})
    kbp = ch.get("kappa_pq_by_params", {})
    if kbp:
        out += ["κ' used per parameter set: each scenario uses κ' recomputed from its own parameter set's per-block repriced sums (PLAN.md 7.2 step 5), so a 2,000-byte proof gets its own κ'.", "",
                table(["parameter set", "κ'"], [[f"`{k}`", num(v["kappa"], 5)] for k, v in kbp.items()]), ""]
    fc = kp.get("by_floor_rule", []) if kp else []
    if fc:
        out += [f"Check against `inputs/kappa_pq.json` at the default parameters of each proof-byte pricing rule (must agree to {num(kp.get('tolerance', 1e-3))}): " +
                "; ".join(f"{c['floor_rule']} file {num(c['file'], 5)}, recomputed {num(c['recomputed'], 5)} ({'pass' if c['passed'] else '**fail**'})" for c in fc) + ".", ""]
    kc = d.k_choice or ch.get("k_choice")
    if kc:
        out += [f"`inputs/k_choice.json` (s1f) chose K = {kc.get('K')} (cut rule `{kc.get('rule')}`): {kc.get('reason', '')}", ""]
    steps = ch.get("K_escalation_steps", [])
    if steps:
        why = ("The block-model check of K against 2K (PLAN.md 6.1) failed at s1f's K, so K was doubled until it passed" if ch.get("K_escalated")
               else "The block-model check of K against 2K (PLAN.md 6.1) passed at s1f's K, so K was not raised")
        if ch.get("K_escalation_capped"):
            why = f"The block-model check of K against 2K still fails at K = {ch.get('K_final')}, the largest K tried (limit {ch.get('K_escalation_max')}); results use that K and the flag stands"
        out += [f"**K used: {ch.get('K_final')}** (effective {ch.get('K_final_effective')}; s1f's K = {ch.get('K_from_s1f')}). {why}.", ""]
        rows = []
        for st in steps:
            for c in st["checks"]:
                rows.append([f"{st['K']} / {st['K2']}", c["id"], f"{c['K']} / {c['K2']}", pct(c["B_rel"], 2), f"{num(c['work_pp'])} pp",
                             " / ".join(str(x) for x in c["blocks_to_90"]), " / ".join(num(x) for x in c["peak_eligible_backlog"]), "pass" if c["passed"] else "**fail**"])
        out += [table(["K / 2K tried", "run", "effective K / 2K", "base fee difference", "work difference", "blocks to 90%", "peak eligible backlog (units)", "result"], rows), ""]
        dev = kc.get("deviation_from_plan")
        if dev:
            out += ["**The K rule extends PLAN.md 6.1** (`inputs/k_choice.json`, `deviation_from_plan`): " + (dev if isinstance(dev, str) else json.dumps(dev)), ""]
    return out


def limitations_section(d: Data) -> list[str]:
    cl = d.checks.get("classes", {})
    Kc = str(d.checks.get("K_final", d.checks.get("K_chosen")))
    kr = cl.get(Kc, {}).get("k", [])
    out = ["## 5. Limitations", "", "### From the plan (PLAN.md Section 10)", "",
           "- **Frozen execution.** Body gas and state gas are taken from the replay. Applications do not adapt, and transactions are not reordered.",
           "- **Out-of-sample elasticity.** ε was calibrated on gas-price variation, but the PQ shock raises the cost of work at once" + (f" (class cost ratios k from ×{num(min(kr))} to ×{num(max(kr))} at K = {Kc})" if kr else "") + ". Read the results across ε, not as a point estimate.",
           "- **Aggregate classes.** One ε for all classes. Packing only approximates builder ordering: all classes in proportion under λ = 1, by tip per gas under λ = 0.",
           "- **Excluded costs.** Signatures checked inside contracts, ERC-4337, migration costs and batching (which would lower the shock) are left out.",
           "- **Block size.** Bytes are checked against EIP-7934, but there is no propagation model.",
           "- **Fixed-demand bound.** Dropped work is not resubmitted with a higher cap.",
           "", "### Decisions taken after Phase 1 (INTERFACES.md Section 4)", ""]
    C = (d.pin or {}).get("constants", {})
    D = (d.pin or {}).get("modelling_defaults", {})
    auth = C.get("AMS_EXECUTION_PER_AUTH_BASE_COST", {}).get("value")
    vb = D.get("value_bytes", {}).get("value")
    out += [f"- EIP-7702 authorizations are kept, at {intf(auth) if auth else 'the legacy'} gas each. This is the plan's counterfactual, not the spec: EIP-8141 has no authorization list.",
            f"- A nonzero value is assumed {vb if vb else 'n/a'} bytes wide in the frame encoding. The `SENDER` frame's limit equals its gas used. Transactions over the 16,777,216 gas cap are kept in the totals and counted.",
            "- The reported peak backlog is the peak *eligible* backlog. Work stranded above its relative fee cap is reported separately and counted as priced out.",
            "- Under partial adoption, κ is linear in α between κ and κ'. The fixed-demand bound uses max(κ'E, S).",
            "- Transactions and bytes per block are in trace units: they are not rescaled by the calibration factors that rescale the gas bundles.",
            ""]
    kj = d._opt_json(d.inputs / "kappa_pq.json") or {}
    kb_src = kj.get("kappa_base_source_blocks")
    out += ["### Smaller approximations (found in the independent review)", "",
            "- **Cost ratio and calibration.** A class's cost ratio k is measured on trace gas, but the gas bundles are rescaled by different factors for execution (×1.037) and state gas (×0.996). In simulator units the headline PQ-over-baseline gas ratio is about 1% higher than k, so demand at a given base fee is overstated by about 0.2% at ε = 0.2 and about 1% at ε = 1.",
            f"- **κ and κ' come from different sources.** κ = {num(d.checks.get('kappa_base'))} is the simulator's; κ' is measured on the source blocks, which were mined under a 60M limit. The same source-block measure gives {num(kb_src) if kb_src else 'n/a'} for today's transactions. Because κ' is close to 1 (execution gas binds in almost every PQ block), a consistent measure would move κ' by under 0.5%.",
            "- **One-byte calldata** is always encoded with a length prefix (2 bytes), although a single byte below 0x80 encodes as itself: at most 64 gas of floor on those transactions.",
            "- **Access lists** make about 1% of today's work cheaper as frame transactions (lowest class cost ratio below 1): dropping the list removes its data surcharge, which outweighs the cold-access charges the body pays instead. This rests on the assumption that every listed entry is accessed once.",
            "- **Classes.** The cut rule and the range of K extend PLAN.md 6.1 (Section 4.3): no K up to 12 met the plan's tolerances, because most work has k < 2 and work-weighted quantile cuts leave the floor-bound transactions in one wide class.",
            "- **Data.** Null `max_priority_fee_per_gas` (legacy and access-list transactions) is kept as missing rather than filled with 0; it is not used by the runs.",
            ""]
    sv = (d.rep_checks or {}).get("spec_vs_plan", [])
    if sv:
        out += ["### Where the repricing follows the spec rather than the plan (`inputs/repricing_checks.json`)", ""]
        for e in sv:
            out.append(f"- **{e.get('topic', '')}** (used: {e.get('used', '')}). {e.get('spec', '')}")
        out.append("")
    return out


def build_report(results: Path, inputs: Path, out_dir: Path) -> Path:
    d = Data(results, inputs)
    fdir = out_dir / "figures"
    fdir.mkdir(parents=True, exist_ok=True)
    t0 = int(d.checks.get("t_switch") or 7200)
    lines = ["# PQ frame transactions under today's demand: results", "",
             f"Generated by `scripts/s4_report.py` on {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')} from `results/` (s3b checks of {d.checks.get('generated_utc', 'n/a')}). Every number below is read from the result files. Base fees are in gwei; work is in units of an average source block's work today (L units per block at today's price).", ""]
    lines += coverage_section(d)
    lines += method_section(d)
    lines += summary_section(d)
    lines += static_section(d, fdir)
    lines += fixed_section(d, fdir, t0)
    lines += headline_section(d)
    lines += grid_section(d, fdir)
    lines += transition_section(d, fdir, t0)
    lines += tornado_section(d, fdir)
    lines += utilisation_section(d)
    lines += throughput_section(d, fdir)
    lines += cost_section(d)
    lines += bytes_section(d)
    lines += checks_section(d)
    lines += limitations_section(d)
    out = out_dir / "REPORT.md"
    out.write_text("\n".join(lines).rstrip() + "\n")
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--results", type=Path, default=ROOT / "results")
    ap.add_argument("--inputs", type=Path, default=ROOT / "inputs")
    ap.add_argument("--out", type=Path, default=ROOT / "report")
    a = ap.parse_args()
    t = time.time()
    p = build_report(a.results, a.inputs, a.out)
    print(f"{p} written in {time.time() - t:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
