# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Red-first tests: the narrow dropped-member score surface (owner ruling 4a, 2026-08-06).

Every score-surface adjudication before this ruling respelled the label's
members and kept all of them. Chopin's Mazurka Op. 24 No. 4 m. 4 is the case the
ruling was written for: the label states three members, and the engraving of the
French first edition shows only two of them sounding at the labelled onset. The
ruling permits a score-surface record to DROP a labelled member, but only where
an authoritative-engraving adjudication exists at that same location, so that a
human has actually looked at the printed page. The drop is marked explicitly in
the record and in the emitted evidence.
"""

from __future__ import annotations

from collections import Counter
import json
from pathlib import Path

from tools.tims_to_melo import convert_dcml
from tools.tims_to_melo.convert_dcml import adjudicated_surface_row
from tools.tims_to_melo.naming_pipeline import (
    build_adopted_evidence,
    documented_nonfunctional_result,
    dropped_member_surface_is_authorized,
)
from tools.tims_to_melo.dcml import interpret_harmony_row

ADJUDICATIONS = (
    Path(__file__).resolve().parents[2] / "research" / "tims_to_melopresto" / "adjudications.json"
)

CHOPIN_LOCATION = (
    "chopin_mazurkas/harmonies/BI89-4op24-4.harmonies.tsv:mc=5;mn=4;onset=3/8"
)

CHOPIN_ROW = {
    "globalkey": "bb",
    "localkey": "i",
    "label": "##vio}",
    "numeral": "##vi",
    "form": "o",
    "figbass": "",
    "changes": "",
    "relativeroot": "",
    "chord_tones": "10, 7, 4",
    "root": "10",
    "bass_note": "10",
    "quarterbeats": "23/2",
    "duration_qb": "1.5",
}

CHOPIN_ADOPTS = {
    "kind": "score_surface",
    "members_relative": [10, 4],
    "root_relative": 10,
    "bass_relative": 10,
    "dropped_members_relative": [7],
}


def _adjudication(
    adjudication_id: str,
    *,
    source_kind: str = "published_literature",
    location: str = CHOPIN_LOCATION,
    adopts: dict | None = None,
) -> dict:
    entry = {
        "adjudication_id": adjudication_id,
        "source_kind": source_kind,
        "identifier": {"ledger_event_id": f"test:{adjudication_id}"},
        "status": "adopted" if adopts is not None else "recorded",
        "claim": "Test evidence for dropped-member authorization.",
        "attach": {"source_location": location},
    }
    if adopts is not None:
        entry["adopts"] = adopts
    return entry


def test_v35_unauthorized_dropped_member_surface_refused_without_engraving() -> None:
    payload = {
        "entries": [
            _adjudication("unauthorized-drop", adopts=dict(CHOPIN_ADOPTS)),
        ]
    }

    evidence = build_adopted_evidence(payload)

    assert CHOPIN_LOCATION not in evidence.surfaces


def test_v35_supplied_counter_increments_once_for_unauthorized_drop() -> None:
    counts: Counter[str] = Counter()
    payload = {
        "entries": [
            _adjudication("unauthorized-drop-counted", adopts=dict(CHOPIN_ADOPTS)),
        ]
    }

    evidence = build_adopted_evidence(payload, counts=counts)

    assert CHOPIN_LOCATION not in evidence.surfaces
    assert counts == {"dropped_member_surface_refused_without_engraving": 1}


def test_v35_converter_passes_its_existing_counter(monkeypatch, tmp_path) -> None:
    def counted_evidence(payload, *, counts):
        counts["dropped_member_surface_refused_without_engraving"] += 1
        return build_adopted_evidence(None)

    monkeypatch.setattr(convert_dcml, "_metadata", lambda source_root: {})
    monkeypatch.setattr(
        convert_dcml.naming_pipeline, "build_adopted_evidence", counted_evidence
    )

    summary = convert_dcml.convert(tmp_path / "source", tmp_path / "authority")

    assert summary["counts"] == {
        "dropped_member_surface_refused_without_engraving": 1
    }


def test_v35_engraving_authorized_drop_remains_adopted() -> None:
    counts: Counter[str] = Counter()
    payload = {
        "entries": [
            _adjudication(
                "engraving-witness",
                source_kind="authoritative_engraving",
            ),
            _adjudication("engraving-authorized-drop", adopts=dict(CHOPIN_ADOPTS)),
        ]
    }

    evidence = build_adopted_evidence(payload, counts=counts)

    assert evidence.surfaces[CHOPIN_LOCATION] == CHOPIN_ADOPTS
    assert counts == {}


def test_v35_owner_decreed_drop_remains_adopted() -> None:
    counts: Counter[str] = Counter()
    payload = {
        "entries": [
            _adjudication(
                "owner-decreed-drop",
                source_kind="owner_decision",
                adopts=dict(CHOPIN_ADOPTS),
            ),
        ]
    }

    evidence = build_adopted_evidence(payload, counts=counts)

    assert evidence.surfaces[CHOPIN_LOCATION] == CHOPIN_ADOPTS
    assert counts == {}


def test_v35_ordinary_surface_remains_adopted_without_telemetry() -> None:
    counts: Counter[str] = Counter()
    ordinary = {
        "kind": "score_surface",
        "members_relative": [10, 7, 4],
        "root_relative": 10,
        "bass_relative": 10,
    }
    payload = {
        "entries": [
            _adjudication("ordinary-surface", adopts=ordinary),
        ]
    }

    evidence = build_adopted_evidence(payload, counts=counts)

    assert evidence.surfaces[CHOPIN_LOCATION] == ordinary
    assert counts == {}


def test_the_label_states_a_member_the_engraving_does_not_sound() -> None:
    declared = interpret_harmony_row(CHOPIN_ROW)
    assert declared.normalizer_result["kind"] != "Named"
    # The third member of the label's expansion is the one the engraving denies.
    assert 7 in [int(part) for part in CHOPIN_ROW["chord_tones"].split(",")]


def test_dropping_a_member_is_refused_without_an_engraving_record() -> None:
    assert not dropped_member_surface_is_authorized(
        CHOPIN_LOCATION, CHOPIN_ADOPTS, engraving_locations=set()
    )


def test_dropping_a_member_is_authorized_by_an_engraving_record() -> None:
    assert dropped_member_surface_is_authorized(
        CHOPIN_LOCATION, CHOPIN_ADOPTS, engraving_locations={CHOPIN_LOCATION}
    )


def test_an_ordinary_surface_never_needs_engraving_authorization() -> None:
    ordinary = {"kind": "score_surface", "members_relative": [10, 7, 4]}
    assert dropped_member_surface_is_authorized(
        CHOPIN_LOCATION, ordinary, engraving_locations=set()
    )


def test_the_dropped_member_is_marked_in_the_emitted_row() -> None:
    corrected = adjudicated_surface_row(CHOPIN_ROW, CHOPIN_ADOPTS)
    assert corrected["_melo_dropped_members"] == "7"
    assert corrected["_melo_membership_evidence"] == (
        "adjudicated_score_surface_with_dropped_member"
    )
    assert corrected["chord_tones"] == "10,4"


def test_the_two_engraved_members_carry_a_documented_unknown_name() -> None:
    adopted = interpret_harmony_row(adjudicated_surface_row(CHOPIN_ROW, CHOPIN_ADOPTS))
    nonfunctional = documented_nonfunctional_result(adopted)
    assert nonfunctional is not None
    assert nonfunctional["name"] == "?@FyDi"


def test_the_chopin_record_is_committed_with_its_engraving_witness() -> None:
    doc = json.loads(ADJUDICATIONS.read_text(encoding="utf-8"))
    at_location = [
        entry
        for entry in doc["entries"]
        if (entry.get("attach") or {}).get("source_location") == CHOPIN_LOCATION
    ]
    surfaces = [
        entry
        for entry in at_location
        if (entry.get("adopts") or {}).get("kind") == "score_surface"
    ]
    assert len(surfaces) == 1
    assert surfaces[0]["adopts"]["dropped_members_relative"] == [7]
    assert any(
        entry["source_kind"] == "authoritative_engraving" for entry in at_location
    )
