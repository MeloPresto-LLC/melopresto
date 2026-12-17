# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from tools.musicxml_to_melo.run_mt_production_conversion import _verify_frozen_inputs, _verify_set_digest


def test_frozen_input_hashes_are_enforced(tmp_path: Path) -> None:
    score = tmp_path / "score.mxl"
    analysis = tmp_path / "analysis.txt"
    score.write_bytes(b"score-v1")
    analysis.write_bytes(b"analysis-v1")
    production = {
        "works": [
            {
                "work_id": "fixed-work",
                "score_path": str(score),
                "score_sha256": hashlib.sha256(b"score-v1").hexdigest(),
                "analysis_path": str(analysis),
                "analysis_sha256": hashlib.sha256(b"analysis-v1").hexdigest(),
            }
        ]
    }
    _verify_frozen_inputs(production)
    analysis.write_bytes(b"analysis-v2")
    with pytest.raises(ValueError, match="frozen analysis hash mismatch"):
        _verify_frozen_inputs(production)


def test_production_set_digest_is_enforced() -> None:
    production = {"works": [], "candidates": []}
    encoded = __import__("json").dumps(production, sort_keys=True, separators=(",", ":")).encode()
    production["set_sha256"] = hashlib.sha256(encoded).hexdigest()
    _verify_set_digest(production)
    production["candidates"].append({"candidate_id": "tampered"})
    with pytest.raises(ValueError, match="production-set digest mismatch"):
        _verify_set_digest(production)
