"""Load the pinned references (inputs/references/, copied by scripts/s1e_calibration.py) and the scenario
file inputs/scenarios.json (written by scripts/s2_scenarios.py). A missing file, key or column raises.

Also holds the two small pieces of calibration logic that the block model and the closed form must share:
`TipCurve.pi` (the mean tip at base fee B) and `rescale_bundles` (trace units -> simulator units).
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]  # block-sim/
INPUTS_DIR = ROOT / "inputs"
REF_DIR = INPUTS_DIR / "references"
WEI_PER_GWEI = 10**9


@dataclass(frozen=True)
class TipCurve:
    """Mean tip per gas pi(B) paid by today's users when the base fee is B (wei), on a log grid of B.

    Interpolation is linear in log B (`np.interp` on log B), with B below 1 wei treated as 1 wei.
    Outside the curve's range, 1 wei to 1e13 wei (10,000 gwei), pi is clamped to the end values:
    about 0.037 gwei at the low end and about 0.673 gwei at the high end. So a base fee above 10,000 gwei
    sees a constant tip; at such a base fee the tip is below 0.01% of the price, so the clamp has no
    practical effect on the price signal. Below 1 wei cannot happen (MIN_BASE_FEE = 1 wei).
    """

    logB: np.ndarray
    mean_tip: np.ndarray

    def pi(self, B: float) -> float:
        """Scalar version (as the pinned model's TipCurve.pi)."""
        return float(np.interp(math.log(max(B, 1.0)), self.logB, self.mean_tip))

    def pi_array(self, B) -> np.ndarray:
        """Vectorised version."""
        return np.interp(np.log(np.maximum(np.asarray(B, dtype=np.float64), 1.0)), self.logB, self.mean_tip)

    @property
    def B_range_wei(self) -> tuple[float, float]:
        return float(math.exp(self.logB[0])), float(math.exp(self.logB[-1]))


@dataclass(frozen=True)
class Anchors:
    """inputs/references/demand_anchors.json (trace anchors of the spam analysis)."""

    E0: float  # trace execution gas per source block (Glamsterdam schedule)
    S0: float  # trace state gas per source block
    P0_wei: float  # gas-weighted mean of base fee + tip over the trace
    P0_tip_wei: float  # tip part of P0
    P0_base_fee_wei: float  # base-fee part of P0
    N_B: int
    r_min: float
    r_max: float
    H_blocks: int
    starting_base_fee_wei: int


@dataclass(frozen=True)
class Calibration:
    """inputs/references/glamsterdam_block_calibration.json (the spam analysis's fit to the simulator)."""

    E_per_multiplier: float  # simulator execution gas arriving per unit of demand multiplier
    S_per_multiplier: float
    kappa: float  # simulator mean max(E, S) / mean E
    H_blocks: int
    headroom: tuple  # ((h, weight), ...): relative fee-cap groups
    reference_tip_wei: float  # starting tip of the pinned model's price signal
    starting_base_fee_wei: int
    gas_limit_start: int


@dataclass(frozen=True)
class DemandCase:
    """One row of inputs/references/demand_cases.csv (the simulator's settled values)."""

    name: str
    L: float
    epsilon: float
    regime: str
    B0_wei: int  # settled median base fee, rounded to an integer wei, at least 1
    B0_gwei: float
    util_exec: float
    util_state: float
    util_max: float


@dataclass(frozen=True)
class References:
    anchors: Anchors
    calibration: Calibration
    demand_cases: dict  # name -> DemandCase
    tips: TipCurve


DEMAND_CASE_COLUMNS = ("case", "L", "epsilon", "regime", "B0_gwei", "util_exec", "util_state", "util_max")


def load_tip_curve(path: Path) -> TipCurve:
    tc = pd.read_csv(path)
    for c in ("B_wei", "mean_tip_wei"):
        if c not in tc.columns:
            raise KeyError(f"{path.name}: missing column {c}")
    B = tc["B_wei"].to_numpy(float)
    if np.any(np.diff(B) <= 0):
        raise ValueError(f"{path.name}: B_wei must be strictly increasing")
    return TipCurve(np.log(B), tc["mean_tip_wei"].to_numpy(float))


def load_references(ref_dir: str | Path = REF_DIR) -> References:
    d = Path(ref_dir)
    anc = json.loads((d / "demand_anchors.json").read_text())
    cal = json.loads((d / "glamsterdam_block_calibration.json").read_text())
    anchors = Anchors(E0=float(anc["E0"]), S0=float(anc["S0"]), P0_wei=anc["P0_gwei"] * WEI_PER_GWEI,
                      P0_tip_wei=anc["P0_tip_gwei"] * WEI_PER_GWEI, P0_base_fee_wei=anc["P0_base_fee_gwei"] * WEI_PER_GWEI,
                      N_B=int(anc["N_B"]), r_min=float(anc["r_min"]), r_max=float(anc["r_max"]), H_blocks=int(anc["H_blocks"]),
                      starting_base_fee_wei=round(anc["starting_base_fee_gwei"] * WEI_PER_GWEI))
    calib = Calibration(E_per_multiplier=float(cal["E_per_multiplier"]), S_per_multiplier=float(cal["S_per_multiplier"]),
                        kappa=float(cal["kappa"]), H_blocks=int(cal["H_blocks"]),
                        headroom=tuple((float(h), float(w)) for h, w in cal["headroom_classes"]),
                        reference_tip_wei=float(cal["reference_tip_wei"]), starting_base_fee_wei=int(cal["starting_base_fee_wei"]),
                        gas_limit_start=int(cal["gas_limit_start"]))
    if abs(sum(w for _, w in calib.headroom) - 1) > 1e-9:
        raise ValueError("headroom weights must sum to 1")
    dc = pd.read_csv(d / "demand_cases.csv")
    missing = [c for c in DEMAND_CASE_COLUMNS if c not in dc.columns]
    if missing:
        raise KeyError(f"demand_cases.csv: missing columns {missing}")
    cases = {r.case: DemandCase(name=r.case, L=float(r.L), epsilon=float(r.epsilon), regime=str(r.regime),
                                B0_wei=max(1, round(r.B0_gwei * WEI_PER_GWEI)), B0_gwei=float(r.B0_gwei), util_exec=float(r.util_exec),
                                util_state=float(r.util_state), util_max=float(r.util_max)) for r in dc.itertuples()}
    return References(anchors, calib, cases, load_tip_curve(d / "glamsterdam_tip_curve.csv"))


def rescale_bundles(E, S, refs: References):
    """Rescale execution and state gas per unit of work from trace units to the simulator's units.

    The class bundles of Step 3 are measured on the trace, whose average source block carries
    E0 = 36.0M execution and S0 = 25.3M state gas (demand_anchors.json). The spam analysis calibrated its
    block model to the Glamsterdam simulator, whose sampler delivers E_per_multiplier = 37.3M and
    S_per_multiplier = 25.2M per unit of demand multiplier (glamsterdam_block_calibration.json). Every
    bundle, baseline or PQ, is multiplied by the same two factors,

        E -> E * E_per_multiplier / E0,    S -> S * S_per_multiplier / S0,

    so that with K = 1 and today's bundles the model is exactly the spam analysis's (E0 -> E_per_multiplier).
    Use this one function for both the block model and the closed form (INTERFACES.md Section 3 expects
    already-rescaled E, S). Works on scalars and arrays; returns float64.
    """
    fE = refs.calibration.E_per_multiplier / refs.anchors.E0
    fS = refs.calibration.S_per_multiplier / refs.anchors.S0
    return np.asarray(E, dtype=np.float64) * fE, np.asarray(S, dtype=np.float64) * fS


def kappa_for_adoption(alpha: float, kappa_base: float, kappa_pq: float) -> float:
    """Usage calibration factor for adoption alpha: linear between kappa (alpha = 0) and kappa' (alpha = 1).

    An approximation: kappa' is measured with every transaction repriced. For 0 < alpha < 1 it could be
    recomputed from blocks with an alpha share repriced; the linear rule is the placeholder until then.
    """
    if not 0 <= alpha <= 1:
        raise ValueError("alpha must be in [0, 1]")
    return (1 - alpha) * kappa_base + alpha * kappa_pq


def load_kappa_pq(path: str | Path = INPUTS_DIR / "kappa_pq.json") -> float:
    return float(json.loads(Path(path).read_text())["kappa_pq"])


SCENARIO_KEYS = ("axes", "headline", "k_selection_grid", "sensitivity", "fixed_demand_bound", "block_model_runs", "run_settings")


def load_scenarios(path: str | Path = INPUTS_DIR / "scenarios.json") -> dict:
    """inputs/scenarios.json as a dict; raises if a top-level key is missing (schema in s2_scenarios.py)."""
    sc = json.loads(Path(path).read_text())
    for k in SCENARIO_KEYS:
        if k not in sc:
            raise KeyError(f"scenarios.json: missing key {k}")
    return sc
