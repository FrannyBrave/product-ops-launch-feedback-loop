"""Verify that every preserved Stage 4 evidence artifact is byte-identical to its recorded SHA-256.

Usage:
    python -m evals.verify_frozen_artifacts
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
HASHES_PATH = ROOT_DIR / "evals" / "frozen_artifact_hashes.json"


def verify_frozen_artifacts() -> dict[str, Any]:
    recorded = json.loads(HASHES_PATH.read_text(encoding="utf-8"))
    mismatched, missing = [], []
    for rel, expected in recorded["files"].items():
        path = ROOT_DIR / rel
        if not path.exists():
            missing.append(rel)
        elif hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            mismatched.append(rel)
    return {
        "git_ref": recorded["git_ref"],
        "files_checked": len(recorded["files"]),
        "mismatched": mismatched,
        "missing": missing,
        "all_frozen_artifacts_intact": not mismatched and not missing,
    }


if __name__ == "__main__":
    res = verify_frozen_artifacts()
    print(json.dumps(res, indent=2))
    if not res["all_frozen_artifacts_intact"]:
        raise SystemExit(1)
