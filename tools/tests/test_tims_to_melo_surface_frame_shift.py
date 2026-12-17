# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Red-first tests: an adopted score surface that carries a frame shift.

Two mechanisms already exist and have never been composed. A `renotated_reading`
moves the frame the chord is measured in, leaving the label's membership alone.
A `score_surface` replaces the label's membership, leaving the frame alone.
Medtner's Skazka Op. 34 No. 2 m. 24 needs both at once: the score writes the
label's own diminished triad, unaltered in shape, nineteen stack-of-fifths
positions sharpward of where the declared frame expects it. Measured where the
frame says, the triad spells D-double-flat, B-double-flat and G-flat and
crosses the note field; measured nineteen positions over, it spells C-sharp,
A-sharp and F-double-sharp, which is exactly what the staff sounds.

So `score_surface` gains an optional `shift_ngen`, used in the same sense
`renotated_reading` already uses it: the adopted membership is measured in the
shifted frame. Nineteen is not a multiple of twelve, so this is not an
enharmonic renotation of the same pitches -- it is a re-measurement, and the
test that keeps it honest is that every member must then be a note class the
score actually sounds.
"""

from __future__ import annotations

import json
from pathlib import Path

from tools.check_tims_to_melo_data import validate_adjudication_entry
from tools.tims_to_melo.dcml import interpret_harmony_row

ADJUDICATIONS = (
    Path(__file__).resolve().parents[2] / "research" / "tims_to_melopresto" / "adjudications.json"
)

LOCATION = "medtner_tales/harmonies/op34n02.harmonies.tsv:mc=24;mn=24;onset=3/8"

ROW = {
    "globalkey": "e",
    "localkey": "bIII/VI",
    "label": "viio6/iv",
    "numeral": "vii",
    "form": "o",
    "figbass": "6",
    "changes": "",
    "relativeroot": "iv",
    "chord_tones": "-6, -9, -3",
    "root": "-3",
    "bass_note": "-6",
    "quarterbeats": "187/2",
    "duration_qb": "0.5",
}

#: The three note classes the annotated span actually sounds, plus its B.
SOUNDING_IN_SPAN = {5, 7, 10, 13}

SHIFT = 19


def entry(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "adjudication_id": "adj:test",
        "source_kind": "corpus_note_table",
        "identifier": {"url": "https://example.org/notes.tsv"},
        "claim": "A test record.",
        "status": "adopted",
        "attach": {"source_location": LOCATION},
        "adopts": {
            "kind": "score_surface",
            "members_relative": [-6, -9, -3],
            "root_relative": -3,
            "bass_relative": -6,
            "shift_ngen": SHIFT,
        },
    }
    base.update(overrides)
    return base


def test_the_chord_does_not_name_in_its_declared_frame() -> None:
    result = interpret_harmony_row(dict(ROW)).normalizer_result
    assert result["kind"] == "Unparseable"
    assert result["detail"] == (
        "legacy-source-field-crossing-changes-lattice-intervals"
    )


def test_nineteen_positions_over_the_triad_is_what_the_score_sounds() -> None:
    interpretation = interpret_harmony_row(dict(ROW))
    local_tonic = interpretation.source_local_tonic_ngen
    members = {local_tonic + SHIFT + value for value in (-6, -9, -3)}
    assert members <= SOUNDING_IN_SPAN


def test_nineteen_is_the_only_shift_the_staff_confirms() -> None:
    """The fence: a shift is adoptable only where the score sounds every member."""
    interpretation = interpret_harmony_row(dict(ROW))
    local_tonic = interpretation.source_local_tonic_ngen
    confirmed = [
        shift
        for shift in range(-24, 25)
        if {local_tonic + shift + value for value in (-6, -9, -3)} <= SOUNDING_IN_SPAN
    ]
    assert confirmed == [SHIFT]


def test_the_shifted_frame_names_the_chord() -> None:
    interpretation = interpret_harmony_row(dict(ROW))
    shifted = interpret_harmony_row(
        dict(ROW),
        frame_override=(
            interpretation.source_local_tonic_ngen + SHIFT,
            interpretation.native_input["mode"],
        ),
    )
    assert shifted.normalizer_result["kind"] == "Named"
    assert shifted.normalizer_result["name"] == "Re:Ti5/3"


def test_the_validator_accepts_a_score_surface_carrying_a_frame_shift() -> None:
    errors: list[str] = []
    validate_adjudication_entry(entry(), "entry", errors)
    assert errors == []


def test_the_validator_rejects_a_zero_or_fractional_frame_shift() -> None:
    for bad in (0, 1.5, "19", True):
        errors: list[str] = []
        adopts = dict(entry()["adopts"])  # type: ignore[arg-type]
        adopts["shift_ngen"] = bad
        validate_adjudication_entry(entry(adopts=adopts), "entry", errors)
        assert errors, f"a shift_ngen of {bad!r} should be rejected"


def test_the_validator_rejects_an_absurdly_distant_frame_shift() -> None:
    errors: list[str] = []
    adopts = dict(entry()["adopts"])  # type: ignore[arg-type]
    adopts["shift_ngen"] = 96
    validate_adjudication_entry(entry(adopts=adopts), "entry", errors)
    assert errors


def note(tpc: str) -> dict[str, str]:
    return {
        "tpc": tpc,
        "quarterbeats": "187/2",
        "duration_qb": "0.5",
        "midi": "60",
        "staff": "1",
        "voice": "1",
    }


#: The span as the score writes it: C-sharp, A-sharp, F-double-sharp and a B.
SPAN_NOTES = [note("7"), note("10"), note("13"), note("5")]


def test_the_staff_test_is_taken_in_the_shifted_frame() -> None:
    """A shifted surface must be checked where it claims to live, not where the
    declared frame says, or the corpus's own staff checker calls it false."""
    from tools.tims_to_melo.arpeggiation_admission import (
        EVERY_MEMBER_IN_SPAN,
        NOT_ESTABLISHED,
        surface_warrant,
    )

    assert surface_warrant(dict(ROW), SPAN_NOTES) == NOT_ESTABLISHED
    assert (
        surface_warrant(dict(ROW), SPAN_NOTES, shift_ngen=SHIFT)
        == EVERY_MEMBER_IN_SPAN
    )


HARMONY_COLUMNS = [
    "mc",
    "mn",
    "mc_onset",
    "quarterbeats",
    "duration_qb",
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
]


def _write_miniature_corpus(root: Path) -> str:
    """One measure of one piece: the Op. 34 No. 2 row and the notes it sounds."""
    harmonies = root / "tales" / "harmonies"
    notes = root / "tales" / "notes"
    harmonies.mkdir(parents=True)
    notes.mkdir(parents=True)
    row = dict(ROW, mc="24", mn="24", mc_onset="3/8")
    (harmonies / "piece.harmonies.tsv").write_text(
        "\t".join(HARMONY_COLUMNS)
        + "\n"
        + "\t".join(str(row.get(column, "")) for column in HARMONY_COLUMNS)
        + "\n",
        encoding="utf-8",
    )
    note_columns = ["tpc", "quarterbeats", "duration_qb", "midi", "staff", "voice"]
    lines = ["\t".join(note_columns)]
    for tpc in sorted(SOUNDING_IN_SPAN):
        lines.append("\t".join([str(tpc), "187/2", "0.5", "60", "1", "1"]))
    (notes / "piece.notes.tsv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return "tales/harmonies/piece.harmonies.tsv:mc=24;mn=24;onset=3/8"


def _run_check(root: Path, location: str, adopts: dict) -> str:
    import json as _json

    from tools.tims_to_melo.surface_check import check_adjudications

    path = root / "adjudications.json"
    path.write_text(
        _json.dumps(
            {
                "schema_version": "melo-adjudications/v1",
                "entries": [
                    {
                        "adjudication_id": "adj:test",
                        "source_kind": "corpus_note_table",
                        "identifier": {"url": "https://example.org/notes.tsv"},
                        "claim": "A test record.",
                        "status": "adopted",
                        "attach": {"source_location": location},
                        "adopts": adopts,
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    results = check_adjudications(source_root=root, adjudications=path)
    assert len(results) == 1
    return str(results[0]["verdict"])


def test_surface_check_reads_the_shift_and_clears_the_record(tmp_path: Path) -> None:
    """The plumbing, on a miniature corpus of its own making.

    Without the shift the very same membership is reported false, which is the
    bug this composition would otherwise introduce into the corpus's own
    staff checker.
    """
    location = _write_miniature_corpus(tmp_path)
    base = {
        "kind": "score_surface",
        "members_relative": [-6, -9, -3],
        "root_relative": -3,
        "bass_relative": -6,
    }
    assert (
        _run_check(tmp_path, location, dict(base, shift_ngen=SHIFT))
        == "every_member_in_span"
    )
    assert (
        _run_check(tmp_path, location, base)
        == "asserts_class_the_score_never_writes"
    )


def test_the_record_is_committed_with_its_shift() -> None:
    doc = json.loads(ADJUDICATIONS.read_text(encoding="utf-8"))
    surfaces = [
        item
        for item in doc["entries"]
        if (item.get("attach") or {}).get("source_location") == LOCATION
        and (item.get("adopts") or {}).get("kind") == "score_surface"
    ]
    assert len(surfaces) == 1
    assert surfaces[0]["adopts"]["shift_ngen"] == SHIFT
