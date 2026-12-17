# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Red-first tests: adjudication outranks inference (owner ruling 13b, 2026-08-06).

An owner-ADOPTED documented_nonfunctional adjudication at a location, with its
literature gate satisfied, OVERRIDES any machine-derived Named result at that
location: a string of non-tertian notes must not be presented as a functional
role. The override still refuses surfaces the rule-17 name cannot carry —
off-field members or an unknown bass — and never fires without the
published-literature (or literature-silence) gate at the same location.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from tools.tims_to_melo.convert_dcml import convert

LOCATION = "testcorpus/harmonies/piece1.harmonies.tsv:mc=1;mn=1;onset=0"

HARMONY_COLUMNS = [
    "mc",
    "mn",
    "mc_onset",
    "globalkey",
    "localkey",
    "label",
    "numeral",
    "form",
    "figbass",
    "changes",
    "relativeroot",
    "chord_tones",
    "root",
    "bass_note",
    "quarterbeats",
    "duration_qb",
]

# A dominant-seventh row that names functionally through the ordinary path.
FUNCTIONAL_ROW = {
    "mc": "1",
    "mn": "1",
    "mc_onset": "0",
    "globalkey": "a",
    "localkey": "i",
    "label": "V7",
    "numeral": "V",
    "form": "",
    "figbass": "",
    "changes": "",
    "relativeroot": "",
    "chord_tones": "1,4,-2,2",
    "root": "1",
    "bass_note": "1",
    "quarterbeats": "0",
    "duration_qb": "4",
}

LITERATURE_ENTRY = {
    "adjudication_id": "adj:test-literature",
    "source_kind": "published_literature",
    "identifier": {"isbn": "9781107108578"},
    "locus": {"pages": "1"},
    "claim": "Published discussion of the sonority at this location.",
    "status": "recorded",
    "attach": {"source_location": LOCATION},
}

NONFUNCTIONAL_ADOPTION = {
    "adjudication_id": "adj:test-nonfunctional-adopted",
    "source_kind": "owner_decision",
    "identifier": {"ledger_event_id": "test-event"},
    "locus": {"measures": "1"},
    "claim": "Owner adopts the documented-nonfunctional reading at this location.",
    "status": "adopted",
    "adopts": {"kind": "documented_nonfunctional"},
    "attach": {"source_location": LOCATION},
}


def _run_convert(
    tmp_path: Path,
    row: dict[str, str],
    adjudication_entries: list[dict[str, Any]],
) -> tuple[dict[str, Any], dict[str, Any]]:
    source_root = tmp_path / "source"
    harmonies = source_root / "testcorpus" / "harmonies"
    harmonies.mkdir(parents=True)
    (source_root / "distant_listening_corpus.metadata.tsv").write_text(
        "corpus\tpiece\tworkTitle\tcomposer\tannotators\n"
        "testcorpus\tpiece1\tTest Piece\tNobody\tTester\n",
        encoding="utf-8",
    )
    (harmonies / "piece1.harmonies.tsv").write_text(
        "\t".join(HARMONY_COLUMNS)
        + "\n"
        + "\t".join(row[column] for column in HARMONY_COLUMNS)
        + "\n",
        encoding="utf-8",
    )
    authority_root = tmp_path / "authority"
    (authority_root / "data").mkdir(parents=True)
    for name in ("works.json", "regions.json", "chord-tokens.json"):
        (authority_root / "data" / name).write_text(
            json.dumps({"schema_version": "melo-tims-to-melo/v1", "rows": []}), encoding="utf-8"
        )
    adjudications = tmp_path / "adjudications.json"
    adjudications.write_text(
        json.dumps({"schema_version": "test", "entries": adjudication_entries}),
        encoding="utf-8",
    )
    summary = convert(source_root, authority_root, adjudications=adjudications)
    tokens = json.loads(
        (authority_root / "data" / "chord-tokens.json").read_text(encoding="utf-8")
    )
    (token,) = tokens["rows"]
    return summary, token


def test_adopted_nonfunctional_overrides_a_machine_named_result(tmp_path) -> None:
    """Ruling 13b: the adjudication wins even where inference names the row."""
    summary, token = _run_convert(
        tmp_path, FUNCTIONAL_ROW, [LITERATURE_ENTRY, NONFUNCTIONAL_ADOPTION]
    )
    assert summary["counts"].get("documented_nonfunctional:Named", 0) == 1
    assert token["normalizer_result"] == "Named"
    assert str(token["canonical_melo_name"]).startswith("?@")


def test_the_override_never_fires_without_the_literature_gate(tmp_path) -> None:
    summary, token = _run_convert(tmp_path, FUNCTIONAL_ROW, [NONFUNCTIONAL_ADOPTION])
    assert summary["counts"].get("documented_nonfunctional:Named", 0) == 0
    assert token["normalizer_result"] == "Named"
    assert not str(token["canonical_melo_name"]).startswith("?@")


def test_the_override_still_refuses_a_bass_unknown_surface(tmp_path) -> None:
    bassless = FUNCTIONAL_ROW | {"bass_note": ""}
    summary, token = _run_convert(
        tmp_path, bassless, [LITERATURE_ENTRY, NONFUNCTIONAL_ADOPTION]
    )
    assert summary["counts"].get("documented_nonfunctional:Named", 0) == 0
    assert token["normalizer_result"] == "Named"
    assert not str(token["canonical_melo_name"]).startswith("?@")
