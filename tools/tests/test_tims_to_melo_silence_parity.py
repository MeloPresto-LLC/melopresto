# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""The two evidence paths rank equally (owner ruling, 2026-08-07).

Rule 17's `?@notelist` name has a primary meaning and two secondary ones. The
primary meaning is the analyst's own documented inability to assign a function
after a diligent search. The secondary meanings — that the published experts do
not know either, and that they agree no function applies — sharpen the primary
claim where the record supports them.

The consequence these tests lock down is that the rule's two evidence paths are
not a hierarchy of strength. A `literature_silence` record, which reports a
diligent search that found the sources silent on the chord, gates the name
exactly as a `published_literature` record does: same emission, same name, same
count. The earlier `test_tims_to_melo_silence_gate.py` pins that both kinds are
members of the gating set; these tests pin that the converter treats them
identically end to end, so that no later change can quietly demote silence to
the weaker warrant.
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

ROW = {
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

PUBLISHED = {
    "adjudication_id": "adj:test-published",
    "source_kind": "published_literature",
    "identifier": {"isbn": "9781107108578"},
    "locus": {"pages": "1"},
    "claim": "A published source states a reason for withholding a functional name here.",
    "status": "recorded",
    "attach": {"source_location": LOCATION},
}

SILENCE = {
    "adjudication_id": "adj:test-silence",
    "source_kind": "literature_silence",
    "identifier": {"isbn": "9781107108578"},
    "locus": {"pages": "whole-work check"},
    "claim": "The source was read in full under a diligent search and is silent here.",
    "status": "recorded",
    "attach": {"source_location": LOCATION},
}

ADOPTION = {
    "adjudication_id": "adj:test-nonfunctional-adopted",
    "source_kind": "owner_decision",
    "identifier": {"ledger_event_id": "test-event"},
    "locus": {"measures": "1"},
    "claim": "The owner adopts the documented-unknown reading at this location.",
    "status": "adopted",
    "adopts": {"kind": "documented_nonfunctional"},
    "attach": {"source_location": LOCATION},
}


def _run(tmp_path: Path, entries: list[dict[str, Any]]) -> tuple[dict, dict]:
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
        + "\t".join(ROW[column] for column in HARMONY_COLUMNS)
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
        json.dumps({"schema_version": "test", "entries": entries}), encoding="utf-8"
    )
    summary = convert(source_root, authority_root, adjudications=adjudications)
    tokens = json.loads(
        (authority_root / "data" / "chord-tokens.json").read_text(encoding="utf-8")
    )
    (token,) = tokens["rows"]
    return summary, token


def test_silence_alone_gates_the_documented_unknown_name(tmp_path) -> None:
    """A diligent recorded search that found silence is warrant enough on its own."""
    summary, token = _run(tmp_path / "silence", [SILENCE, ADOPTION])
    assert summary["counts"].get("documented_nonfunctional:Named", 0) == 1
    assert str(token["canonical_melo_name"]).startswith("?@")


def test_the_two_evidence_paths_produce_the_same_result(tmp_path) -> None:
    """Neither path outranks the other: same name, same count, same emission."""
    published_summary, published_token = _run(tmp_path / "published", [PUBLISHED, ADOPTION])
    silence_summary, silence_token = _run(tmp_path / "silence", [SILENCE, ADOPTION])
    assert (
        published_summary["counts"]["documented_nonfunctional:Named"]
        == silence_summary["counts"]["documented_nonfunctional:Named"]
        == 1
    )
    assert (
        published_token["canonical_melo_name"] == silence_token["canonical_melo_name"]
    )
    assert published_token["normalizer_result"] == silence_token["normalizer_result"]


def test_neither_path_alone_names_the_chord_without_the_adoption(tmp_path) -> None:
    """The last-resort gate is untouched: evidence without an adoption names nothing."""
    for index, evidence in enumerate((PUBLISHED, SILENCE)):
        summary, token = _run(tmp_path / f"bare{index}", [evidence])
        assert summary["counts"].get("documented_nonfunctional:Named", 0) == 0
        assert not str(token["canonical_melo_name"]).startswith("?@")


# --- The committed application of the ruling -------------------------------
#
# The tests above use synthetic fixtures and are green against any converter
# that ranks the two paths equally, which this one has done since 2026-08-05.
# The tests below are the red-first half: they pin the committed adjudication
# records the ruling produced, and they fail against the adjudications file as
# it stood before this change.

ADJUDICATIONS = (
    Path(__file__).resolve().parents[2] / "research" / "tims_to_melopresto" / "adjudications.json"
)

LA_MALINCONIA = "ABC/harmonies/n06op18-6_04.harmonies.tsv:mc=24;mn=24;onset=1/4"

#: Beethoven, Quartet Op. 18 No. 6, fourth movement, m. 24, second half: the
#: source row verbatim. The chord tones 11, 15 and 12 are D-sharp,
#: F-double-sharp and A-sharp measured on the stack of fifths from the B-flat
#: global tonic, which is what the staff sounds and what this audit's
#: verified-exact verdict recorded.
LA_MALINCONIA_ROW = {
    "globalkey": "Bb",
    "localkey": "I",
    "label": "I.#III",
    "numeral": "#III",
    "form": "",
    "figbass": "",
    "changes": "",
    "relativeroot": "",
    "chord_tones": "11, 15, 12",
    "root": "11",
    "bass_note": "11",
    "quarterbeats": "47",
    "duration_qb": "1.0",
}

#: The 23 chords the ruling examined and left open, each of which must carry a
#: record saying which of the three conditions it failed.
#: The two Op. 48 No. 1 chords that were on this list on 2026-08-07 are no
#: longer open. The Op. 48 and quartet literature sweep of that date
#: (`op48-and-quartet-literature.md`) supplied the diligent recorded search
#: they were the only thing waiting on, and both now emit `?@DoReFiLa`. They
#: move to NAMED_AFTER_THE_SWEEP below, which locks the outcome so a later
#: change cannot quietly undo it, exactly as this list locks the converse.
NAMED_AFTER_THE_SWEEP = (
    "medtner_tales/harmonies/op48n01.harmonies.tsv:mc=151;mn=150;onset=1/4",
    "medtner_tales/harmonies/op48n01.harmonies.tsv:mc=429;mn=428;onset=1/4",
)

OPEN_LOCATIONS = (
    "ABC/harmonies/n07op59-1_01.harmonies.tsv:mc=163;mn=163;onset=1/2",
    "ABC/harmonies/n11op95_04.harmonies.tsv:mc=105;mn=104;onset=0",
    "ABC/harmonies/n14op131_01.harmonies.tsv:mc=61;mn=60;onset=3/4",
    "bach_solo/harmonies/BWV1003_03_Andante.harmonies.tsv:mc=21;mn=20;onset=0",
    "bartok_bagatelles/harmonies/op06n01.harmonies.tsv:mc=6;mn=6;onset=1/2",
    "chopin_mazurkas/harmonies/BI153-3op56-3.harmonies.tsv:mc=187;mn=186;onset=1/4",
    "grieg_lyric_pieces/harmonies/op47n07.harmonies.tsv:mc=7;mn=7;onset=0",
    "grieg_lyric_pieces/harmonies/op47n07.harmonies.tsv:mc=15;mn=15;onset=0",
    "grieg_lyric_pieces/harmonies/op47n07.harmonies.tsv:mc=45;mn=45;onset=0",
    "grieg_lyric_pieces/harmonies/op47n07.harmonies.tsv:mc=53;mn=53;onset=0",
    "grieg_lyric_pieces/harmonies/op47n07.harmonies.tsv:mc=84;mn=84;onset=0",
    "grieg_lyric_pieces/harmonies/op47n07.harmonies.tsv:mc=92;mn=92;onset=0",
    "medtner_tales/harmonies/op26n03.harmonies.tsv:mc=48;mn=48;onset=0",
    "medtner_tales/harmonies/op26n03.harmonies.tsv:mc=48;mn=48;onset=1/4",
    "medtner_tales/harmonies/op26n03.harmonies.tsv:mc=48;mn=48;onset=1/2",
    "medtner_tales/harmonies/op26n03.harmonies.tsv:mc=52;mn=52;onset=0",
    "medtner_tales/harmonies/op26n03.harmonies.tsv:mc=52;mn=52;onset=1/4",
    "medtner_tales/harmonies/op26n03.harmonies.tsv:mc=52;mn=52;onset=1/2",
    "medtner_tales/harmonies/op34n02.harmonies.tsv:mc=24;mn=24;onset=3/8",
    "medtner_tales/harmonies/op48n02.harmonies.tsv:mc=117;mn=116;onset=0",
    "wf_bach_sonatas/harmonies/F001_n08b.harmonies.tsv:mc=29;mn=27;onset=0",
)


def _entries() -> list[dict[str, Any]]:
    return json.loads(ADJUDICATIONS.read_text(encoding="utf-8"))["entries"]


def _at(location: str) -> list[dict[str, Any]]:
    return [
        entry
        for entry in _entries()
        if (entry.get("attach") or {}).get("source_location") == location
    ]


def test_the_la_malinconia_adoption_is_committed_with_its_silence_companions() -> None:
    """The chord that prompted the ruling carries the adoption and its evidence."""
    records = _at(LA_MALINCONIA)
    adopted = [
        entry
        for entry in records
        if entry.get("status") == "adopted"
        and (entry.get("adopts") or {}).get("kind") == "documented_nonfunctional"
    ]
    assert len(adopted) == 1
    silences = [
        entry for entry in records if entry.get("source_kind") == "literature_silence"
    ]
    assert len(silences) >= 7


def test_the_la_malinconia_chord_writes_its_documented_unknown_name() -> None:
    """The staff's own spelling, read as a note list, is `?@MySyTy`."""
    from tools.tims_to_melo.naming_pipeline import documented_nonfunctional_result
    from tools.tims_to_melo.dcml import interpret_harmony_row

    interpretation = interpret_harmony_row(LA_MALINCONIA_ROW)
    assert interpretation.normalizer_result["kind"] != "Named"
    result = documented_nonfunctional_result(interpretation)
    assert result is not None
    assert result["name"] == "?@MySyTy"


def test_every_chord_left_open_records_the_condition_it_failed() -> None:
    """A later session inherits the finding instead of re-deriving it."""
    for location in OPEN_LOCATIONS:
        reasons = [
            entry
            for entry in _at(location)
            if "qmark-primary" in entry["adjudication_id"]
        ]
        assert len(reasons) == 1, location
        assert reasons[0]["status"] == "recorded", location
        assert "condition" in reasons[0]["claim"], location


def test_no_chord_left_open_was_quietly_adopted() -> None:
    """The ruling is a last resort, so the 23 must carry no adoption."""
    for location in OPEN_LOCATIONS:
        adopted = [
            entry
            for entry in _at(location)
            if (entry.get("adopts") or {}).get("kind") == "documented_nonfunctional"
        ]
        assert adopted == [], location


def test_the_op48_chords_carry_their_adoption_and_their_search() -> None:
    """The sweep of 2026-08-07 closed the one condition these two failed.

    Each carries exactly one adopted documented-nonfunctional record, and the
    diligent search that warrants it: eight per-source silence records naming
    the sources read and found silent on the measure, and the genus-level
    published testimony recorded beside them.
    """
    for location in NAMED_AFTER_THE_SWEEP:
        records = _at(location)
        adopted = [
            entry
            for entry in records
            if entry.get("status") == "adopted"
            and (entry.get("adopts") or {}).get("kind") == "documented_nonfunctional"
        ]
        assert len(adopted) == 1, location
        silences = [
            entry
            for entry in records
            if entry.get("source_kind") == "literature_silence"
        ]
        assert len(silences) >= 6, location
        published = [
            entry
            for entry in records
            if entry.get("source_kind") == "published_literature"
        ]
        assert published, location


def test_the_withheld_chords_record_why_the_name_was_not_adopted() -> None:
    """Three chords had their search closed and were still not named.

    At each of them the score surface adopted under owner ruling 8a of
    2026-08-06 asserts note classes the score never writes, and the notes it
    does write name functionally. Rule 17 is a last resort that never displaces
    an available functional name, so the name is withheld and the finding is
    recorded rather than the adoption made.
    """
    withheld = (
        "ABC/harmonies/n11op95_04.harmonies.tsv:mc=105;mn=104;onset=0",
        "ABC/harmonies/n14op131_01.harmonies.tsv:mc=61;mn=60;onset=3/4",
        "medtner_tales/harmonies/op48n02.harmonies.tsv:mc=117;mn=116;onset=0",
    )
    for location in withheld:
        records = _at(location)
        findings = [
            entry
            for entry in records
            if entry["adjudication_id"].endswith(":surface-contradicts-staff")
        ]
        assert len(findings) == 1, location
        assert findings[0]["status"] == "recorded", location
        assert findings[0]["source_kind"] == "corpus_note_table", location
        adopted = [
            entry
            for entry in records
            if (entry.get("adopts") or {}).get("kind") == "documented_nonfunctional"
        ]
        assert adopted == [], location
