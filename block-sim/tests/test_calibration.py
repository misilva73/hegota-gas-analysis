"""Calibration (scripts/s1e_calibration.py) and the input loader (block_sim/inputs.py)."""

import importlib.util
import json
import shutil
from pathlib import Path

import numpy as np
import pytest

from block_sim.inputs import REF_DIR, kappa_for_adoption, load_references, load_scenarios

_spec = importlib.util.spec_from_file_location("s1e", Path(__file__).resolve().parents[1] / "scripts" / "s1e_calibration.py")
s1e = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(s1e)


def test_kappa_pq_on_synthetic_blocks(tmp_path):
    E = np.array([100.0, 200.0, 300.0, 400.0])
    S = np.array([150.0, 50.0, 300.0, 100.0])
    # max: 150, 200, 300, 400 -> mean 262.5; mean E 250
    assert s1e.kappa_pq(E, S) == pytest.approx(262.5 / 250)
    assert s1e.kappa_pq(E, np.zeros(4)) == 1.0  # execution always binds
    rng = np.random.default_rng(0)
    Eb, Sb = rng.gamma(4, 9e6, 5000), rng.gamma(4, 6.3e6, 5000)
    out = s1e.write_kappa_pq(4 * Eb, Sb, tmp_path / "kappa_pq.json", E_base_blocks=Eb, S_base_blocks=Sb, provenance={"source": "synthetic"})
    disk = json.loads((tmp_path / "kappa_pq.json").read_text())
    assert disk["kappa_pq"] == out["kappa_pq"] and disk["provenance"]["source"] == "synthetic"
    assert 1.0 <= out["kappa_pq"] < 1.01  # execution dominates after repricing
    assert out["kappa_base_source_blocks"] > out["kappa_pq"]
    with pytest.raises(ValueError):
        s1e.kappa_pq(E, S[:3])


def test_references_match_provenance():
    s1e.verify_references(REF_DIR)
    prov = json.loads((REF_DIR / "PROVENANCE.json").read_text())
    assert prov["commit"] == "e18da5a" and len(prov["files"]) == 4


def test_loader_values_and_missing_keys(tmp_path):
    refs = load_references()
    assert refs.anchors.E0 == pytest.approx(35_992_346.555, rel=1e-9)
    assert refs.calibration.gas_limit_start == 60_000_000 and len(refs.calibration.headroom) == 5
    assert set(refs.demand_cases) == {"low", "central", "high"} and refs.demand_cases["high"].L == 2.5
    lo, hi = refs.tips.B_range_wei
    assert refs.tips.pi(0.5) == refs.tips.pi(lo) and refs.tips.pi(1e20) == refs.tips.pi(hi)  # clamped at the ends
    d = tmp_path / "refs"
    shutil.copytree(REF_DIR, d)
    cal = json.loads((d / "glamsterdam_block_calibration.json").read_text())
    del cal["kappa"]
    (d / "glamsterdam_block_calibration.json").write_text(json.dumps(cal))
    with pytest.raises(KeyError):
        load_references(d)


def test_scenarios_file():
    sc = load_scenarios()
    assert len(sc["k_selection_grid"]["cells"]) == 3 * 4 * 2 * 3
    assert sc["headline"]["frame_params"] == {"verify_gas": 5000, "proof_bytes": 5682, "floor_rule": "P1"}
    assert {s["axis"] for s in sc["sensitivity"]} == {"alpha", "verify_gas", "proof_bytes", "gas_limit", "K", "eps", "lam", "floor_rule", "L"}
    assert {s["id"] for s in sc["block_model_runs"]} >= {"bm_headline_K", "bm_headline_2K", "bm_lam0_K", "bm_fixed_K"}


def test_kappa_for_adoption():
    assert kappa_for_adoption(0, 1.06, 1.0) == 1.06 and kappa_for_adoption(1, 1.06, 1.0) == 1.0
