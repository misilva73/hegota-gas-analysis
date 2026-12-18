"""Step 1e (PLAN.md Section 12): calibration.

Part 1, `copy_references`: copy the spam analysis's calibration inputs, byte for byte, from
eip-8483-spam-analysis at the pinned commit into inputs/references/, and record their provenance
(source repository, commit, path, sha256) in inputs/references/PROVENANCE.json.

Part 2, `kappa_pq` / `write_kappa_pq`: recompute the usage calibration factor kappa' for the PQ runs
(PLAN.md Section 7.2 step 5) from per-source-block repriced gas. It is fed by the static check
(scripts/s3a_static.py), which has the per-block sums E'_b and S'_b; this script does not compute them.

Run from block-sim/:  ../.venv/bin/python scripts/s1e_calibration.py [--spam-repo PATH]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]  # block-sim/
REF_DIR = ROOT / "inputs" / "references"
KAPPA_PQ_PATH = ROOT / "inputs" / "kappa_pq.json"

SPAM_REPO_DEFAULT = ROOT.parents[1] / "eip-8483-spam-analysis"
SPAM_REPO_NAME = "eip-8483-spam-analysis"
SPAM_REPO_URL = "https://github.com/misilva73/eip-8483-spam-analysis"
PINNED_COMMIT = "e18da5a"
REFERENCE_FILES = (  # path in the spam repository -> file name in inputs/references/
    "inputs/demand_anchors.json",
    "inputs/demand_cases.csv",
    "inputs/references/glamsterdam_block_calibration.json",
    "inputs/references/glamsterdam_tip_curve.csv",
)


# ---------------------------------------------------------------- part 1: reference files

def _git_show(repo: Path, commit: str, path: str) -> bytes:
    return subprocess.run(["git", "-C", str(repo), "show", f"{commit}:{path}"], check=True, capture_output=True).stdout


def copy_references(spam_repo: Path = SPAM_REPO_DEFAULT, commit: str = PINNED_COMMIT, out_dir: Path = REF_DIR) -> dict:
    """Copy REFERENCE_FILES at `commit` (not the working tree) into out_dir and write PROVENANCE.json."""
    full = subprocess.run(["git", "-C", str(spam_repo), "rev-parse", f"{commit}^{{commit}}"], check=True,
                          capture_output=True, text=True).stdout.strip()
    out_dir.mkdir(parents=True, exist_ok=True)
    files = []
    for src in REFERENCE_FILES:
        data = _git_show(spam_repo, full, src)
        dst = out_dir / Path(src).name
        dst.write_bytes(data)
        assert dst.read_bytes() == data
        files.append(dict(file=dst.name, source_path=src, sha256=hashlib.sha256(data).hexdigest(), bytes=len(data)))
    prov = dict(source_repository=SPAM_REPO_NAME, source_url=SPAM_REPO_URL, commit=PINNED_COMMIT, commit_full=full,
                note="Copied byte for byte with `git show <commit>:<path>`; do not edit. Rerun scripts/s1e_calibration.py to refresh.",
                files=files, script="scripts/s1e_calibration.py",
                generated_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    (out_dir / "PROVENANCE.json").write_text(json.dumps(prov, indent=2) + "\n")
    return prov


def verify_references(ref_dir: Path = REF_DIR) -> None:
    """Raise if any reference file no longer matches the sha256 recorded in PROVENANCE.json."""
    prov = json.loads((ref_dir / "PROVENANCE.json").read_text())
    for f in prov["files"]:
        h = hashlib.sha256((ref_dir / f["file"]).read_bytes()).hexdigest()
        if h != f["sha256"]:
            raise ValueError(f"{f['file']}: sha256 {h} != recorded {f['sha256']}")


# ---------------------------------------------------------------- part 2: kappa'

def kappa_pq(E_blocks, S_blocks) -> float:
    """kappa' = mean_b max(E'_b, S'_b) / mean_b E'_b over source blocks (PLAN.md 7.2 step 5).

    E_blocks, S_blocks: per-source-block execution and state gas (any array-like of equal length; empty
    blocks may be included, they add zero to both means). The same function applied to the baseline
    per-block gas gives the source-block analogue of kappa (the spam analysis's 1.058 comes instead from
    the simulator's blocks, built at a 100M target; see the report of s1e for the comparison).
    """
    E = np.asarray(E_blocks, dtype=np.float64)
    S = np.asarray(S_blocks, dtype=np.float64)
    if E.shape != S.shape or E.ndim != 1 or E.size == 0:
        raise ValueError("E_blocks and S_blocks must be non-empty 1-d arrays of equal length")
    if np.any(E < 0) or np.any(S < 0) or E.sum() <= 0:
        raise ValueError("gas must be non-negative and total execution gas positive")
    return float(np.maximum(E, S).mean() / E.mean())


def write_kappa_pq(E_pq_blocks, S_pq_blocks, path: Path = KAPPA_PQ_PATH, *, E_base_blocks=None, S_base_blocks=None,
                   provenance: dict | None = None) -> dict:
    """Compute kappa' and write it to `path` (inputs/kappa_pq.json). Optionally also the baseline
    source-block ratio, for comparison with the simulator's kappa. Returns the written dict."""
    E = np.asarray(E_pq_blocks, dtype=np.float64)
    S = np.asarray(S_pq_blocks, dtype=np.float64)
    out = dict(kappa_pq=kappa_pq(E, S), n_blocks=int(E.size), mean_exec_pq=float(E.mean()), mean_state_pq=float(S.mean()),
               mean_binding_pq=float(np.maximum(E, S).mean()), share_blocks_state_binds_pq=float(np.mean(S > E)))
    if E_base_blocks is not None:
        out["kappa_base_source_blocks"] = kappa_pq(E_base_blocks, S_base_blocks)
    out["definition"] = ("kappa_pq = mean over source blocks of max(E'_b, S'_b) / mean of E'_b, with E'_b, S'_b the "
                         "repriced (frame-transaction) execution and state gas of source block b (PLAN.md 7.2 step 5).")
    out["provenance"] = dict(provenance or {}, script="scripts/s1e_calibration.py:write_kappa_pq",
                             generated_utc=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, indent=2) + "\n")
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--spam-repo", type=Path, default=SPAM_REPO_DEFAULT)
    ap.add_argument("--commit", default=PINNED_COMMIT)
    a = ap.parse_args()
    prov = copy_references(a.spam_repo, a.commit)
    verify_references()
    for f in prov["files"]:
        print(f"{f['file']:42s} {f['sha256']}  ({f['source_path']} @ {prov['commit']})")
    print("kappa' is written later by write_kappa_pq(), fed with per-block repriced gas from the static check.")


if __name__ == "__main__":
    main()
