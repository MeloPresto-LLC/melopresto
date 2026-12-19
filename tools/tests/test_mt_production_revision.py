# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

import json
import hashlib
import os
from pathlib import Path

import pytest

from tools.musicxml_to_melo.mt_production_revision import revise_score_sources


_EXTERNAL_ROOT = os.environ.get("MELO_EXTERNAL_CORPUS_ROOT")
EXECUTION = (
    Path(_EXTERNAL_ROOT) / "Music-XML-to-MeloPresto/Choral/Option3/MT-Adjudicator/Execution"
    if _EXTERNAL_ROOT
    else None
)


def test_revision_keeps_the_same_fixed_100_and_hides_source_answers() -> None:
    if EXECUTION is None or not (EXECUTION / "PRODUCTION_100_SET.json").exists():
        pytest.skip("MELO_EXTERNAL_CORPUS_ROOT is not set or execution fixtures are absent")
    parent = json.loads((EXECUTION / "PRODUCTION_100_SET.json").read_text())
    revision = json.loads((EXECUTION / "PRODUCTION_100_SET_V2.json").read_text())
    assert [item["work_id"] for item in revision["works"]] == [
        item["work_id"] for item in parent["works"]
    ]
    assert revision["work_count"] == 100
    assert revision["transition_candidate_count"] == 176
    assert all("source_outcome" not in item for item in revision["candidates"])
    assert all("source_state_change" not in item for item in revision["candidates"])
    assert {item["work_id"] for item in revision["works"]} == {
        item["work_id"] for item in parent["works"]
    }


def test_score_source_revision_preserves_work_and_candidate_identities(tmp_path: Path) -> None:
    replacement = tmp_path / "replacement.musicxml"
    replacement.write_text(
        "<score-partwise><part-list/><part id='P1'><measure number='1'/></part></score-partwise>",
        encoding="utf-8",
    )
    parent = {
        "schema": "old",
        "works": [
            {
                "work_id": "fixed-work",
                "score_path": "/old.musicxml",
                "score_sha256": "old",
                "score_source": "old-source",
                "score_features": {},
            }
        ],
        "candidates": [
            {"candidate_id": "fixed-work:transition:001", "work_id": "fixed-work", "score_path": "/old.musicxml"}
        ],
    }

    revision = revise_score_sources(
        parent,
        {
            "fixed-work": {
                "path": replacement,
                "score_source": "derived-source",
                "score_revision": "abc123",
                "rights": "CC-BY-NC-SA-4.0",
            }
        },
    )

    assert [item["work_id"] for item in revision["works"]] == ["fixed-work"]
    assert [item["candidate_id"] for item in revision["candidates"]] == ["fixed-work:transition:001"]
    assert revision["works"][0]["score_path"] == str(replacement.resolve())
    assert revision["candidates"][0]["score_path"] == str(replacement.resolve())
    assert revision["works"][0]["score_sha256"] == hashlib.sha256(replacement.read_bytes()).hexdigest()
    payload = dict(revision)
    digest = payload.pop("set_sha256")
    assert digest == hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
