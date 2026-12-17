# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Red-first tests: typed, identifier-first adjudication records.

Owner decision 1a of 2026-08-05 (refined): analyses of a composition, of a
section, or of a specific chord are attributed to well-defined sources by a
structured identifier — DOI (Digital Object Identifier) preferred, ISBN for
books, URN or repository URL for pre-ISBN scans, ProQuest publication number
for dissertations, ledger event id for owner decisions — plus a structured
locus. Human-readable citation text is derivable from the identifier and is
never the primary key. Entries live in a committed evidence file the
converter merges onto work and chord records, so reruns preserve them.
"""

from __future__ import annotations

import pytest

from tools.check_tims_to_melo_data import validate_adjudication_entry
from tools.tims_to_melo.canonical_records import attach_adjudications


def entry(**overrides):
    base = {
        "adjudication_id": "adj:chopin-op24-4-mm69-88:witkowska",
        "source_kind": "published_literature",
        "identifier": {"url": "https://polishmusic.usc.edu/research/publications/polish-music-journal/vol3no1/chopin-mazurkas/"},
        "locus": {"measures": "61-94"},
        "claim": "The span oscillates among D-flat major, D-flat minor notated as C-sharp minor, and E major; the sharp-side spellings are notational.",
        "status": "recorded",
        "attach": {"source_location": "chopin_mazurkas/harmonies/BI89-4op24-4.harmonies.tsv:mc=69;mn=69;onset=0"},
    }
    return base | overrides


def test_wellformed_entries_validate() -> None:
    errors: list[str] = []
    validate_adjudication_entry(entry(), "e1", errors)
    validate_adjudication_entry(
        entry(
            adjudication_id="adj:doi",
            identifier={"doi": "10.1111/musa.12165"},
        ),
        "e2",
        errors,
    )
    validate_adjudication_entry(
        entry(
            adjudication_id="adj:isbn",
            identifier={"isbn": "9781107108578"},
            locus={"pages": "9-10", "example": "1.6", "measures": "1-4"},
        ),
        "e3",
        errors,
    )
    validate_adjudication_entry(
        entry(
            adjudication_id="adj:owner",
            source_kind="owner_decision",
            identifier={"ledger_event_id": "TiMS_to_JiMS-20260805-m2-declined"},
            attach={"work_id": "dcml:medtner_tales:op42n01"},
        ),
        "e4",
        errors,
    )
    assert errors == []


@pytest.mark.parametrize(
    "broken, fragment",
    [
        ({"identifier": {}}, "identifier"),
        ({"identifier": {"doi": "10.1/x", "isbn": "9781107108578"}}, "exactly one"),
        ({"identifier": {"doi": "not-a-doi"}}, "doi"),
        ({"identifier": {"isbn": "12345"}}, "isbn"),
        ({"source_kind": "vibes"}, "source_kind"),
        ({"status": "maybe"}, "status"),
        ({"claim": ""}, "claim"),
        ({"attach": {}}, "attach"),
        ({"attach": {"work_id": "w", "source_location": "s"}}, "attach"),
    ],
)
def test_malformed_entries_are_rejected(broken, fragment) -> None:
    errors: list[str] = []
    validate_adjudication_entry(entry(**broken), "bad", errors)
    assert errors, f"expected an error for {broken}"
    assert any(fragment in error for error in errors)


def test_converter_attaches_at_both_grains() -> None:
    work_entry = entry(
        adjudication_id="adj:w",
        attach={"work_id": "dcml:test:piece"},
    )
    chord_entry = entry(
        adjudication_id="adj:c",
        attach={"source_location": "test/harmonies/piece.harmonies.tsv:mc=4;mn=4;onset=0"},
    )
    works = [{"work_id": "dcml:test:piece"}, {"work_id": "dcml:test:other"}]
    chords = [
        {"source_location": "test/harmonies/piece.harmonies.tsv:mc=4;mn=4;onset=0"},
        {"source_location": "test/harmonies/piece.harmonies.tsv:mc=5;mn=5;onset=0"},
    ]
    attach_adjudications([work_entry, chord_entry], works, chords)
    assert [e["adjudication_id"] for e in works[0]["adjudications"]] == ["adj:w"]
    assert "adjudications" not in works[1]
    assert [e["adjudication_id"] for e in chords[0]["adjudications"]] == ["adj:c"]
    assert "adjudications" not in chords[1]


def test_adopted_entries_may_carry_machine_actionable_adopts() -> None:
    errors: list[str] = []
    validate_adjudication_entry(
        entry(
            adjudication_id="adj:event",
            status="adopted",
            adopts={"kind": "tonal_event_tonicization"},
        ),
        "a1",
        errors,
    )
    validate_adjudication_entry(
        entry(
            adjudication_id="adj:surface",
            status="adopted",
            source_kind="corpus_note_table",
            adopts={
                "kind": "score_surface",
                "members_relative": [5, 2, 6],
                "root_relative": 5,
            },
        ),
        "a2",
        errors,
    )
    assert errors == []


def test_rock_evidence_kinds_and_actions_validate() -> None:
    errors: list[str] = []
    validate_adjudication_entry(
        entry(
            adjudication_id="adj:rock-surface",
            source_kind="source_recording",
            identifier={"url": "https://example.test/recording"},
            status="adopted",
            adopts={
                "kind": "source_surface",
                "members_relative": [6, 13],
                "root_relative": 6,
                "bass_relative": 6,
            },
        ),
        "rock-surface",
        errors,
    )
    validate_adjudication_entry(
        entry(
            adjudication_id="adj:rock-shape",
            source_kind="independent_expert_analysis",
            identifier={"doi": "10.4324/9780203940044"},
            status="adopted",
            adopts={"kind": "functional_shape", "shape_root": "So"},
        ),
        "rock-shape",
        errors,
    )
    validate_adjudication_entry(
        entry(
            adjudication_id="adj:rock-mode",
            source_kind="corpus_documentation",
            identifier={"url": "https://rockcorpus.midside.com/harmonic_analyses.html"},
            status="adopted",
            adopts={"kind": "mode", "mode": "La-mode"},
        ),
        "rock-mode",
        errors,
    )
    assert errors == []


def test_malformed_adopts_are_rejected() -> None:
    errors: list[str] = []
    validate_adjudication_entry(
        entry(adjudication_id="bad1", adopts={"kind": "vibes"}), "b1", errors
    )
    validate_adjudication_entry(
        entry(
            adjudication_id="bad2",
            adopts={"kind": "score_surface", "members_relative": ["x"]},
        ),
        "b2",
        errors,
    )
    validate_adjudication_entry(
        entry(adjudication_id="bad3", status="recorded", adopts={"kind": "tonal_event_tonicization"}),
        "b3",
        errors,
    )
    assert len(errors) >= 3


def test_adjudicated_surface_override_rewrites_the_row() -> None:
    from tools.tims_to_melo.convert_dcml import adjudicated_surface_row

    row = {
        "chord_tones": "12, 9, 13",
        "root": "12",
        "bass_note": "12",
    }
    adopted = adjudicated_surface_row(
        row, {"kind": "score_surface", "members_relative": [5, 2, 6], "root_relative": 5}
    )
    assert adopted["chord_tones"] == "5,2,6"
    assert adopted["root"] == "5"
    assert adopted["_melo_published_chord_tones"] == "12, 9, 13"
    assert adopted["_melo_membership_evidence"] == "adjudicated_score_surface"
    assert adopted["_melo_analytical_root_evidence"] == "adjudicated_score_surface"


def test_documented_nonfunctional_builds_a_rule17_name() -> None:
    from tools.tims_to_melo.naming_pipeline import documented_nonfunctional_result

    class FakeInterp:
        native_input = {
            "notes_ngen": [-1, 3, 0],  # So, Ti, Re
            "bass_ngen": -1,
            "mode": "Do-mode",
        }

    result = documented_nonfunctional_result(FakeInterp())
    assert result is not None
    assert result["kind"] == "Named"
    assert result["name"] == "?@SoTiRe"


def test_documented_nonfunctional_refuses_offfield_surfaces() -> None:
    # The owner ruling of 2026-08-05 widened the `?@` gate to the extended
    # 35-class namespace (nGen -17..+17), so the refusal boundary sits beyond
    # the double accidentals now, not at the old 21-class edge.
    from tools.tims_to_melo.naming_pipeline import documented_nonfunctional_result

    class FakeInterp:
        native_input = {"notes_ngen": [18, 8, 5], "bass_ngen": 5, "mode": "La-mode"}

    assert documented_nonfunctional_result(FakeInterp()) is None
