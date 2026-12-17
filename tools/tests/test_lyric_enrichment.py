# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Red/green tests for the SATB lyric-enrichment layer (SATB_100_LYRIC_RESTORATION_FINAL.md Phase 0.3)."""

from __future__ import annotations

from fractions import Fraction
import hashlib
from pathlib import Path

from lxml import etree
import pytest

from tools.musicxml_to_melo.lyric_enrichment import (
    DEFAULT_TEXT_THRESHOLDS,
    LyricRefusal,
    align_events,
    align_text,
    enrich_part_lyrics,
    enrich_score_lyrics,
    text_lyrics,
    part_events,
    read_mscx_donor,
    syllabify_stanza,
    transfer_lyrics,
    verify_source_hash,
)
from tools.musicxml_to_melo.preanalyzed_satb import _semantic_fingerprint


# --- synthetic score builders -------------------------------------------------

STEP_TO_MIDI = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
TPC = {"F": 13, "C": 14, "G": 15, "D": 16, "A": 17, "E": 18, "B": 19}
DURATION_TYPE = {Fraction(4): "whole", Fraction(2): "half", Fraction(1): "quarter", Fraction(1, 2): "eighth"}
MUSICXML_TYPE = {Fraction(4): "whole", Fraction(2): "half", Fraction(1): "quarter", Fraction(1, 2): "eighth"}


def _midi(name: str) -> int:
    step, octave = name[0], int(name[-1])
    alter = name.count("#") - name.count("b")
    return 12 * (octave + 1) + STEP_TO_MIDI[step] + alter


def _mscx_voice(events, lyric_verses=()):
    """events: list of (pitch or None, quarterLength, lyrics) where lyrics is list of (verse, text, syllabic, ticks)."""
    out = ["<voice>"]
    for pitch, quarter, lyrics in events:
        quarter = Fraction(quarter)
        if pitch is None:
            out.append(f"<Rest><durationType>{DURATION_TYPE[quarter]}</durationType></Rest>")
            continue
        out.append(f"<Chord><durationType>{DURATION_TYPE[quarter]}</durationType>")
        for verse, text, syllabic, ticks in lyrics:
            out.append("<Lyrics>")
            if verse > 1:
                out.append(f"<no>{verse - 1}</no>")
            if syllabic != "single":
                out.append(f"<syllabic>{syllabic}</syllabic>")
            if ticks:
                out.append(f"<ticks>{ticks}</ticks>")
            out.append(f"<text>{text}</text></Lyrics>")
        tie = pitch.endswith("~")
        name = pitch.rstrip("~").lstrip("+")
        out.append(f"<Note><pitch>{_midi(name)}</pitch><tpc>{TPC[name[0]]}</tpc>")
        if tie:
            out.append('<Spanner type="Tie"><next><location><fractions>1/4</fractions></location></next></Spanner>')
        if pitch.startswith("+"):
            out.append('<Spanner type="Tie"><prev><location><fractions>-1/4</fractions></location></prev></Spanner>')
        out.append("</Note></Chord>")
    out.append("</voice>")
    return "".join(out)


def write_mscx(path: Path, measures, *, end_repeat_after: int | None = None) -> Path:
    """measures: list of dicts {"len": "1/4"|None, "soprano": [...], "alto": [...], "tenor": [...], "bass": [...]}."""

    def staff(voice_a: str, voice_b: str) -> str:
        body = []
        for index, measure in enumerate(measures):
            attrs = f' len="{measure["len"]}"' if measure.get("len") else ""
            body.append(f"<Measure{attrs}>")
            body.append(_mscx_voice(measure[voice_a]))
            body.append(_mscx_voice(measure[voice_b]))
            if end_repeat_after is not None and index == end_repeat_after:
                body.append("<endRepeat>2</endRepeat>")
            body.append("</Measure>")
        return "".join(body)

    xml = (
        '<?xml version="1.0" encoding="UTF-8"?><museScore version="3.02"><Score>'
        '<Part><Staff id="1"><StaffType group="pitched"/></Staff><trackName>Soprano/Alto</trackName></Part>'
        '<Part><Staff id="2"><StaffType group="pitched"/></Staff><trackName>Tenor/Bass</trackName></Part>'
        f'<Staff id="1">{staff("soprano", "alto")}</Staff>'
        f'<Staff id="2">{staff("tenor", "bass")}</Staff>'
        "</Score></museScore>"
    )
    path.write_text(xml, encoding="utf-8")
    return path


def _musicxml_note(pitch, quarter, divisions, *, tie=None, lyrics=()):
    quarter = Fraction(quarter)
    duration = int(quarter * divisions)
    if pitch is None:
        return f"<note><rest/><duration>{duration}</duration><type>{MUSICXML_TYPE[quarter]}</type></note>"
    step = pitch[0]
    alter = pitch.count("#") - pitch.count("b")
    octave = pitch[-1]
    alter_xml = f"<alter>{alter}</alter>" if alter else ""
    tie_xml = ""
    notations = ""
    if tie:
        tie_xml = "".join(f'<tie type="{kind}"/>' for kind in tie)
        notations = "<notations>" + "".join(f'<tied type="{kind}"/>' for kind in tie) + "</notations>"
    lyric_xml = "".join(
        f'<lyric number="{verse}"><syllabic>{syllabic}</syllabic><text>{text}</text></lyric>'
        for verse, text, syllabic in lyrics
    )
    return (
        f"<note><pitch><step>{step}</step>{alter_xml}<octave>{octave}</octave></pitch>"
        f"<duration>{duration}</duration>{tie_xml}<type>{MUSICXML_TYPE[quarter]}</type>{notations}{lyric_xml}</note>"
    )


def write_musicxml(path: Path, parts, *, divisions: int = 4, pickup: Fraction | None = None, repeat_after: int | None = None) -> Path:
    """parts: dict part-name -> list of measures; measure = list of (pitch|None, quarterLength[, tie tuple][, lyrics])."""
    part_list = "".join(
        f'<score-part id="P{index}"><part-name>{name}</part-name></score-part>'
        for index, name in enumerate(parts, start=1)
    )
    body = []
    for index, (name, measures) in enumerate(parts.items(), start=1):
        body.append(f'<part id="P{index}">')
        for measure_index, measure in enumerate(measures):
            number = measure_index if pickup is not None else measure_index + 1
            implicit = ' implicit="yes"' if pickup is not None and measure_index == 0 else ""
            body.append(f'<measure number="{number}"{implicit}>')
            if measure_index == 0:
                body.append(f"<attributes><divisions>{divisions}</divisions><time><beats>4</beats><beat-type>4</beat-type></time></attributes>")
            for event in measure:
                pitch, quarter = event[0], event[1]
                tie = event[2] if len(event) > 2 else None
                lyrics = event[3] if len(event) > 3 else ()
                body.append(_musicxml_note(pitch, quarter, divisions, tie=tie, lyrics=lyrics))
            if repeat_after is not None and measure_index == repeat_after:
                body.append('<barline location="right"><bar-style>light-heavy</bar-style><repeat direction="backward"/></barline>')
            body.append("</measure>")
        body.append("</part>")
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<score-partwise version="4.0"><part-list>' + part_list + "</part-list>" + "".join(body) + "</score-partwise>"
    )
    path.write_text(xml, encoding="utf-8")
    return path


def _parts(path: Path) -> list[etree._Element]:
    root = etree.parse(str(path)).getroot()
    return [item for item in root if item.tag == "part"]


def _lyric_texts(part: etree._Element, number: str = "1") -> list[str | None]:
    result = []
    for note in part.iter("note"):
        if note.find("rest") is not None:
            continue
        lyric = next((item for item in note.findall("lyric") if item.get("number") == number), None)
        result.append(None if lyric is None else lyric.findtext("text"))
    return result


# Four-measure hymn phrase shared by the synthetic donor and target.
SOPRANO = [
    [("F4", 1, [(1, "Chris", "begin", 0)]), ("A4", 1, [(1, "tus,", "end", 0)]), ("G4", 1, [(1, "der", "single", 0)]), ("A4", 1, [(1, "ist", "single", 0)])],
    [("Bb4", 1, [(1, "mein", "single", 0)]), ("C5", 2, [(1, "Le", "begin", 0)]), ("A4", 1, [(1, "ben,", "end", 0)])],
]
ALTO = [
    [("C4", 1, []), ("F4", 1, []), ("G4", 1, []), ("F4", 1, [])],
    [("F4", 1, []), ("E4", Fraction(1, 2), []), ("F4", Fraction(1, 2), []), ("G4", 1, []), ("F4", 1, [])],
]
TENOR = [[("A3", 1, []), ("C4", 1, []), ("C4", 1, []), ("C4", 1, [])], [("D4", 1, []), ("G3", 1, []), ("C4", 1, []), ("C4", 1, [])]]
BASS = [[("F2", 1, []), ("F3", 1, []), ("E3", 1, []), ("F3", 1, [])], [("Bb2", 1, []), ("C3", 2, []), ("F3", 1, [])]]


def _donor_measures(soprano=SOPRANO):
    return [
        {"len": None, "soprano": soprano[index], "alto": ALTO[index], "tenor": TENOR[index], "bass": BASS[index]}
        for index in range(len(soprano))
    ]


def _target_measures(transpose: int = 0, soprano=SOPRANO):
    def shift(name: str) -> str:
        if not transpose:
            return name
        midi = _midi(name) + transpose
        names = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
        return f"{names[midi % 12]}{midi // 12 - 1}"

    return {
        "Soprano": [[(shift(p), q) for p, q, _ in measure] for measure in soprano],
        "Alto": [[(shift(p), q) for p, q, _ in measure] for measure in ALTO],
        "Tenor": [[(shift(p), q) for p, q, _ in measure] for measure in TENOR],
        "Bass": [[(shift(p), q) for p, q, _ in measure] for measure in BASS],
    }


# --- donor transfer ---------------------------------------------------------


def test_exact_donor_transfer_attaches_note_linked_syllables(tmp_path: Path) -> None:
    donor = read_mscx_donor(write_mscx(tmp_path / "donor.mscx", _donor_measures()))
    parts = _parts(write_musicxml(tmp_path / "target.musicxml", _target_measures()))
    target = part_events(parts[0])
    alignment = align_events(donor.voices["soprano"], target.events)
    assert alignment.accepted, alignment.refusal
    assert alignment.transposition == 0
    inserted = enrich_part_lyrics(parts[0], transfer_lyrics(alignment, donor.voices["soprano"], target))
    assert len(inserted) == 7
    assert _lyric_texts(parts[0]) == ["Chris", "tus,", "der", "ist", "mein", "Le", "ben,"]
    first = parts[0].find(".//note/lyric")
    assert first.findtext("syllabic") == "begin"
    assert first.get("number") == "1"


def test_transposed_equivalent_donor_transfer_records_the_interval(tmp_path: Path) -> None:
    donor = read_mscx_donor(write_mscx(tmp_path / "donor.mscx", _donor_measures()))
    parts = _parts(write_musicxml(tmp_path / "target.musicxml", _target_measures(transpose=2)))
    target = part_events(parts[0])
    alignment = align_events(donor.voices["soprano"], target.events)
    assert alignment.accepted, alignment.refusal
    assert alignment.transposition == 2
    enrich_part_lyrics(parts[0], transfer_lyrics(alignment, donor.voices["soprano"], target))
    assert _lyric_texts(parts[0])[:2] == ["Chris", "tus,"]


def test_compound_stanza_donor_emits_numbered_verses(tmp_path: Path) -> None:
    soprano = [
        [(p, q, l + [(2, f"v2{index}", "single", 0)]) for index, (p, q, l) in enumerate(measure)]
        for measure in SOPRANO
    ]
    donor = read_mscx_donor(write_mscx(tmp_path / "donor.mscx", _donor_measures(soprano)))
    parts = _parts(write_musicxml(tmp_path / "target.musicxml", _target_measures()))
    target = part_events(parts[0])
    alignment = align_events(donor.voices["soprano"], target.events)
    assert alignment.accepted, alignment.refusal
    enrich_part_lyrics(parts[0], transfer_lyrics(alignment, donor.voices["soprano"], target))
    assert _lyric_texts(parts[0], "1") == ["Chris", "tus,", "der", "ist", "mein", "Le", "ben,"]
    assert _lyric_texts(parts[0], "2") == ["v20", "v21", "v22", "v23", "v20", "v21", "v22"]


def test_tied_notes_carry_one_syllable_on_the_first_note(tmp_path: Path) -> None:
    soprano = [
        [("F4", 1, [(1, "Chris", "begin", 0)]), ("A4", 1, [(1, "tus,", "end", 0)]), ("G4", 1, [(1, "der", "single", 0)]), ("A4~", 1, [(1, "ist", "single", 0)])],
        [("+A4", 1, []), ("C5", 2, [(1, "Le", "begin", 0)]), ("A4", 1, [(1, "ben,", "end", 0)])],
    ]
    donor = read_mscx_donor(write_mscx(tmp_path / "donor.mscx", _donor_measures(soprano)))
    assert len(donor.voices["soprano"]) == 6
    target_parts = _target_measures(soprano=soprano)
    target_parts["Soprano"][0][3] = ("A4", 1, ("start",))
    target_parts["Soprano"][1][0] = ("A4", 1, ("stop",))
    parts = _parts(write_musicxml(tmp_path / "target.musicxml", target_parts))
    target = part_events(parts[0])
    assert len(target.events) == 6
    alignment = align_events(donor.voices["soprano"], target.events)
    assert alignment.accepted, alignment.refusal
    enrich_part_lyrics(parts[0], transfer_lyrics(alignment, donor.voices["soprano"], target))
    assert _lyric_texts(parts[0]) == ["Chris", "tus,", "der", "ist", None, "Le", "ben,"]


def test_melisma_marks_an_extender_and_leaves_the_covered_note_bare(tmp_path: Path) -> None:
    soprano = [
        [("F4", 1, [(1, "Chris", "begin", 0)]), ("A4", 1, [(1, "tus,", "end", 0)]), ("G4", 1, [(1, "der", "single", 480)]), ("A4", 1, [])],
        [("Bb4", 1, [(1, "ist", "single", 0)]), ("C5", 2, [(1, "mein", "single", 0)]), ("A4", 1, [(1, "Herr", "single", 0)])],
    ]
    donor = read_mscx_donor(write_mscx(tmp_path / "donor.mscx", _donor_measures(soprano)))
    parts = _parts(write_musicxml(tmp_path / "target.musicxml", _target_measures(soprano=soprano)))
    target = part_events(parts[0])
    alignment = align_events(donor.voices["soprano"], target.events)
    assert alignment.accepted, alignment.refusal
    enrich_part_lyrics(parts[0], transfer_lyrics(alignment, donor.voices["soprano"], target))
    assert _lyric_texts(parts[0]) == ["Chris", "tus,", "der", None, "ist", "mein", "Herr"]
    melisma = [note for note in parts[0].iter("note") if note.findtext("lyric/text") == "der"][0]
    assert melisma.find("lyric/extend") is not None


def test_punctuation_survives_transfer_verbatim(tmp_path: Path) -> None:
    soprano = [
        [("F4", 1, [(1, "O", "single", 0)]), ("A4", 1, [(1, "Haupt,", "single", 0)]), ("G4", 1, [(1, "voll", "single", 0)]), ("A4", 1, [(1, "Blut!", "single", 0)])],
        [("Bb4", 1, [(1, "(und)", "single", 0)]), ("C5", 2, [(1, "Wun", "begin", 0)]), ("A4", 1, [(1, "den;", "end", 0)])],
    ]
    donor = read_mscx_donor(write_mscx(tmp_path / "donor.mscx", _donor_measures(soprano)))
    parts = _parts(write_musicxml(tmp_path / "target.musicxml", _target_measures(soprano=soprano)))
    target = part_events(parts[0])
    alignment = align_events(donor.voices["soprano"], target.events)
    enrich_part_lyrics(parts[0], transfer_lyrics(alignment, donor.voices["soprano"], target))
    assert _lyric_texts(parts[0]) == ["O", "Haupt,", "voll", "Blut!", "(und)", "Wun", "den;"]


def test_pickup_measure_events_align_by_musical_position(tmp_path: Path) -> None:
    soprano = [
        [("C4", 1, [(1, "Nun", "single", 0)])],
        [("F4", 1, [(1, "komm,", "single", 0)]), ("A4", 1, [(1, "der", "single", 0)]), ("G4", 1, [(1, "Hei", "begin", 0)]), ("A4", 1, [(1, "den", "end", 0)])],
    ]
    measures = [
        {"len": "1/4", "soprano": soprano[0], "alto": [("A3", 1, [])], "tenor": [("F3", 1, [])], "bass": [("F2", 1, [])]},
        {"len": None, "soprano": soprano[1], "alto": ALTO[0], "tenor": TENOR[0], "bass": BASS[0]},
    ]
    donor = read_mscx_donor(write_mscx(tmp_path / "donor.mscx", measures))
    assert [event.onset for event in donor.voices["soprano"]] == [Fraction(0), Fraction(1), Fraction(2), Fraction(3), Fraction(4)]
    target_parts = {
        "Soprano": [[("C4", 1)], [(p, q) for p, q, _ in soprano[1]]],
        "Alto": [[("A3", 1)], [(p, q) for p, q, _ in ALTO[0]]],
        "Tenor": [[("F3", 1)], [(p, q) for p, q, _ in TENOR[0]]],
        "Bass": [[("F2", 1)], [(p, q) for p, q, _ in BASS[0]]],
    }
    parts = _parts(write_musicxml(tmp_path / "target.musicxml", target_parts, pickup=Fraction(1)))
    target = part_events(parts[0])
    alignment = align_events(donor.voices["soprano"], target.events)
    assert alignment.accepted, alignment.refusal
    enrich_part_lyrics(parts[0], transfer_lyrics(alignment, donor.voices["soprano"], target))
    assert _lyric_texts(parts[0]) == ["Nun", "komm,", "der", "Hei", "den"]


def test_part_specific_underlay_follows_each_voice_rhythm(tmp_path: Path) -> None:
    alto_lyrics = [
        [("C4", 1, [(1, "Chris", "begin", 0)]), ("F4", 1, [(1, "tus,", "end", 0)]), ("G4", 1, [(1, "der", "single", 0)]), ("F4", 1, [(1, "ist", "single", 0)])],
        [("F4", 1, [(1, "mein", "single", 0)]), ("E4", Fraction(1, 2), [(1, "Le", "begin", 0)]), ("F4", Fraction(1, 2), []), ("G4", 1, [(1, "ben,", "end", 0)]), ("F4", 1, [(1, "Herr", "single", 0)])],
    ]
    measures = _donor_measures()
    for index, measure in enumerate(measures):
        measure["alto"] = alto_lyrics[index]
    donor = read_mscx_donor(write_mscx(tmp_path / "donor.mscx", measures))
    parts = _parts(write_musicxml(tmp_path / "target.musicxml", _target_measures()))
    for voice, part in (("soprano", parts[0]), ("alto", parts[1])):
        target = part_events(part)
        alignment = align_events(donor.voices[voice], target.events)
        assert alignment.accepted, alignment.refusal
        enrich_part_lyrics(part, transfer_lyrics(alignment, donor.voices[voice], target))
    assert _lyric_texts(parts[0]) == ["Chris", "tus,", "der", "ist", "mein", "Le", "ben,"]
    assert _lyric_texts(parts[1]) == ["Chris", "tus,", "der", "ist", "mein", "Le", None, "ben,", "Herr"]
    assert _lyric_texts(parts[2]) == [None] * 8


def test_non_equivalent_music_is_refused_not_forced(tmp_path: Path) -> None:
    donor = read_mscx_donor(write_mscx(tmp_path / "donor.mscx", _donor_measures()))
    different = _target_measures()
    different["Soprano"][1][1] = ("D5", 2)
    parts = _parts(write_musicxml(tmp_path / "target.musicxml", different))
    alignment = align_events(donor.voices["soprano"], part_events(parts[0]).events)
    assert not alignment.accepted
    assert "pitch" in alignment.refusal
    shorter = _target_measures()
    shorter["Soprano"][1] = shorter["Soprano"][1][:-1] + [("A4", Fraction(1, 2)), ("G4", Fraction(1, 2))]
    parts = _parts(write_musicxml(tmp_path / "target.musicxml", shorter))
    alignment = align_events(donor.voices["soprano"], part_events(parts[0]).events)
    assert not alignment.accepted
    assert "event count" in alignment.refusal or "duration" in alignment.refusal


# --- text-only alignment ----------------------------------------------------


def test_french_syllabification_keeps_punctuation_apostrophes_and_elisions() -> None:
    stanza = syllabify_stanza("Qui au con-seil des ma-lins n'a e-té,\nSi qu'un tel homme et tout ce qu'il fe-ra\nDe l'[É]-ter-nel, et en est d[é]-si-reux.\n")
    assert [len(line) for line in stanza.lines] == [10, 10, 10]
    first = stanza.lines[0]
    assert [syllable.text for syllable in first] == ["Qui", "au", "con", "seil", "des", "ma", "lins", "n'a", "e", "té,"]
    assert [syllable.syllabic for syllable in first[2:4]] == ["begin", "end"]
    assert stanza.lines[1][3].text == "homme"
    assert stanza.lines[1][3].elided_final_vowel is True
    assert stanza.lines[2][1].text == "l'É"
    assert stanza.normalizations == [
        {"line": 3, "token": "l'[É]", "normalized": "l'É", "kind": "bracketed-accent"},
        {"line": 3, "token": "d[é]", "normalized": "dé", "kind": "bracketed-accent"},
    ]


def _phrase_events(pattern):
    """pattern: list of (midi, quarterLength) with None for rests; returns SoundedEvents via a synthetic part."""
    measures = []
    current = []
    fill = Fraction(0)
    for midi, quarter in pattern:
        quarter = Fraction(quarter)
        pitch = None if midi is None else ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"][midi % 12] + str(midi // 12 - 1)
        current.append((pitch, quarter))
        fill += quarter
        if fill >= 4:
            measures.append(current)
            current, fill = [], Fraction(0)
    if current:
        measures.append(current)
    return measures


def test_text_alignment_accepts_syllabic_phrases_ending_at_rests(tmp_path: Path) -> None:
    melody = [(67, 1), (67, 1), (69, 1), (71, 1), (72, 2), (None, 2), (71, 1), (69, 1), (67, 1), (65, 1), (64, 2), (None, 2)]
    parts = _parts(write_musicxml(tmp_path / "t.musicxml", {"Soprano": _phrase_events(melody)}))
    stanza = syllabify_stanza("Qui au con-seil des\nma-lins n'a e-té,\n")
    result = align_text(stanza, part_events(parts[0]).events, DEFAULT_TEXT_THRESHOLDS)
    assert result.accepted, result.refusal
    assert [pair for pair in result.assignments] == [(0, 0), (1, 1), (2, 2), (3, 3), (4, 4), (5, 6), (6, 7), (7, 8), (8, 9), (9, 10)]
    assert result.confidence >= DEFAULT_TEXT_THRESHOLDS["minimum_confidence"]
    assert result.melisma_events == []


def test_text_alignment_refuses_when_extra_notes_have_no_supporting_evidence(tmp_path: Path) -> None:
    melody = [(67, 1), (67, Fraction(1, 2)), (69, Fraction(1, 2)), (71, 1), (72, 1), (74, Fraction(1, 2)), (72, Fraction(1, 2)), (71, 1), (69, 1), (67, 1), (65, Fraction(1, 2)), (67, Fraction(1, 2)), (64, 1)]
    parts = _parts(write_musicxml(tmp_path / "t.musicxml", {"Soprano": _phrase_events(melody)}))
    stanza = syllabify_stanza("Qui au con-seil des ma-lins n'a e-té,\n")
    result = align_text(stanza, part_events(parts[0]).events, DEFAULT_TEXT_THRESHOLDS)
    assert not result.accepted
    assert result.refusal
    assert result.margin < DEFAULT_TEXT_THRESHOLDS["minimum_margin"] or result.confidence < DEFAULT_TEXT_THRESHOLDS["minimum_confidence"]
    assert result.alternatives, "a refusal must expose the competing paths"


# --- authority and preservation --------------------------------------------


def test_source_hash_mismatch_is_a_refusal(tmp_path: Path) -> None:
    donor = write_mscx(tmp_path / "donor.mscx", _donor_measures())
    digest = hashlib.sha256(donor.read_bytes()).hexdigest()
    verify_source_hash(donor, digest)
    with pytest.raises(LyricRefusal, match="sha256"):
        verify_source_hash(donor, "0" * 64)


def test_enrichment_is_deterministic_and_preserves_non_lyric_semantics(tmp_path: Path) -> None:
    donor = read_mscx_donor(write_mscx(tmp_path / "donor.mscx", _donor_measures()))
    outputs = []
    for run in range(2):
        path = write_musicxml(tmp_path / f"target-{run}.musicxml", _target_measures())
        tree = etree.parse(str(path))
        part = [item for item in tree.getroot() if item.tag == "part"][0]
        before = _semantic_fingerprint(part, set())
        target = part_events(part)
        alignment = align_events(donor.voices["soprano"], target.events)
        inserted = enrich_part_lyrics(part, transfer_lyrics(alignment, donor.voices["soprano"], target))
        assert _semantic_fingerprint(part, set(inserted)) == before
        assert _semantic_fingerprint(part, set()) != before
        outputs.append(etree.tostring(tree, encoding="UTF-8", xml_declaration=True))
    assert outputs[0] == outputs[1]


def test_encoded_donor_can_reassign_condensed_score_lyric_carriers_and_record_layout(tmp_path: Path) -> None:
    measures = [
        {
            "len": None,
            "soprano": [
                ("C4", 1, [(1, "wie", "begin", 0)]),
                ("D4", 1, []),
                ("E4", 1, [(1, "ein", "single", 0)]),
                ("F4", 1, [(1, "gut", "single", 0)]),
            ],
            "alto": [
                ("A3", 1, []),
                ("G3", 1, [(1, "der", "single", 0)]),
                ("A3", 1, []),
                ("A3", 1, []),
            ],
            "tenor": [("F3", 1, []), ("F3", 1, []), ("G3", 1, []), ("A3", 1, [])],
            "bass": [("C3", 1, []), ("B2", 1, []), ("C3", 1, []), ("F2", 1, [])],
        }
    ]
    donor_path = write_mscx(tmp_path / "donor.mscx", measures)
    target = {
        "Soprano": [[("C4", 1), ("D4", 1), ("E4", 1), ("F4", 1)]],
        "Alto": [[("A3", 1), ("G3", 1), ("A3", 1), ("A3", 1)]],
        "Tenor": [[("F3", 1), ("F3", 1), ("G3", 1), ("A3", 1)]],
        "Bass": [[("C3", 1), ("B2", 1), ("C3", 1), ("F2", 1)]],
    }
    parts = _parts(write_musicxml(tmp_path / "target.musicxml", target))
    record = {
        "work_id": "synthetic",
        "policy": "encoded-donor",
        "donor": {
            "kind": "mscx",
            "path": str(donor_path),
            "sha256": hashlib.sha256(donor_path.read_bytes()).hexdigest(),
            "voices": ["soprano"],
            "carrier_reassignments": [
                {
                    "from_voice": "alto",
                    "from_event": 1,
                    "to_voice": "soprano",
                    "to_event": 1,
                    "lyrics": [{"verse": 1, "text": "der", "syllabic": "middle"}],
                    "reason": "the condensed donor uses alto as a visual carrier for the soprano word",
                }
            ],
        },
        "layout_directives": [{"measure": "1", "new_system": True, "reason": "publication spacing witness"}],
    }
    created, _removed, receipt = enrich_score_lyrics(parts, record)
    assert receipt["status"] == "restored" and len(created) == 4
    assert _lyric_texts(parts[0]) == ["wie", "der", "ein", "gut"]
    assert [item.findtext("syllabic") for item in parts[0].iter("lyric")] == ["begin", "middle", "end", "single"]
    assert receipt["source"]["carrier_reassignments"][0]["lyrics"] == [{"verse": 1, "text": "der", "from_syllabic": "single", "to_syllabic": "middle"}]
    assert receipt["layout_directives"] == [{"measure": "1", "new_system": True, "reason": "publication spacing witness", "created": True}]
    assert parts[0].find("./measure[@number='1']/print").get("new-system") == "yes"
    assert parts[1].find("./measure[@number='1']/print") is None


def test_text_alignment_runs_independently_for_each_voice(tmp_path: Path) -> None:
    """Homorhythmic soprano/tenor/bass align; the alto's extra unevidenced notes are refused on their own receipt."""
    text = tmp_path / "psalm.txt"
    text.write_text("Qui au con-seil des\nma-lins n'a e-té,\n", encoding="utf-8")
    melody = [(67, 1), (67, 1), (69, 1), (71, 1), (72, 2), (None, 2), (71, 1), (69, 1), (67, 1), (65, 1), (64, 2), (None, 2)]
    alto = [(60, 1), (60, 1), (62, Fraction(1, 2)), (64, Fraction(1, 2)), (65, Fraction(1, 2)), (64, Fraction(1, 2)), (64, 2), (None, 2), (62, 1), (60, 1), (62, Fraction(1, 2)), (60, Fraction(1, 2)), (59, 1), (60, 2), (None, 2)]
    parts = {"Soprano": _phrase_events(melody), "Alto": _phrase_events(alto), "Tenor": _phrase_events([(m - 12, q) if m else (m, q) for m, q in melody]), "Bass": _phrase_events([(m - 19, q) if m else (m, q) for m, q in melody])}
    tree = etree.parse(str(write_musicxml(tmp_path / "t.musicxml", parts)))
    elements = [item for item in tree.getroot() if item.tag == "part"]
    record = {
        "work_id": "synthetic",
        "policy": "text-alignment",
        "text": {"path": str(text), "sha256": hashlib.sha256(text.read_bytes()).hexdigest(), "strophe_index": 1, "voices": ["soprano", "alto", "tenor", "bass"]},
    }
    created, _removed, receipt = enrich_score_lyrics(elements, record)
    voices = receipt["alignment"]["voices"]
    assert set(voices) == {"soprano", "alto", "tenor", "bass"}
    assert voices["soprano"]["accepted"] and voices["tenor"]["accepted"] and voices["bass"]["accepted"]
    assert not voices["alto"]["accepted"] and voices["alto"]["refusal"]
    assert receipt["status"] == "partial", "a refused voice must never yield an overall 'restored' status"
    assert receipt["refusal"] and "alto" in receipt["refusal"]
    assert receipt["parts"]["soprano"]["syllables"] == 10 and receipt["parts"]["bass"]["syllables"] == 10
    assert receipt["parts"]["alto"]["syllables"] == 0
    assert any("alto" in item for item in receipt["focused_review"])
    assert len(created) == 30


def test_transcribed_underlay_places_each_named_syllable_and_refuses_bad_events(tmp_path: Path) -> None:
    import json

    parts = _parts(write_musicxml(tmp_path / "target.musicxml", _target_measures()))
    transcription = tmp_path / "underlay.json"
    transcription.write_text(
        json.dumps(
            {
                "score": {"citation": "synthetic", "rights": "test"},
                "voices": {"soprano": [{"event": 0, "text": "Chris", "syllabic": "begin"}, {"event": 1, "text": "tus,", "syllabic": "end"}, {"event": 5, "text": "Le", "syllabic": "begin", "extend": True}]},
            }
        ),
        encoding="utf-8",
    )
    record = {"work_id": "synthetic", "policy": "transcribed-underlay", "underlay": {"path": str(transcription), "sha256": hashlib.sha256(transcription.read_bytes()).hexdigest()}}
    created, _removed, receipt = enrich_score_lyrics(parts, record)
    assert receipt["status"] == "restored" and len(created) == 3
    assert _lyric_texts(parts[0]) == ["Chris", "tus,", None, None, None, "Le", None]
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"voices": {"soprano": [{"event": 99, "text": "x"}]}}), encoding="utf-8")
    parts = _parts(write_musicxml(tmp_path / "target2.musicxml", _target_measures()))
    _c, _r, receipt = enrich_score_lyrics(parts, {"work_id": "synthetic", "policy": "transcribed-underlay", "underlay": {"path": str(bad), "sha256": hashlib.sha256(bad.read_bytes()).hexdigest()}})
    assert receipt["status"] == "blocked" and "not a sounded note" in receipt["refusal"]


def test_source_witness_resolves_an_ambiguous_voice_without_changing_thresholds(tmp_path: Path) -> None:
    """The refused synthetic alto becomes alignable once the print pins the melisma continuations; a contradictory
    witness is refused rather than forced."""
    text = tmp_path / "psalm.txt"
    text.write_text("Qui au con-seil des\nma-lins n'a e-té,\n", encoding="utf-8")
    alto = [(60, 1), (60, 1), (62, Fraction(1, 2)), (64, Fraction(1, 2)), (65, Fraction(1, 2)), (64, Fraction(1, 2)), (64, 2), (None, 2), (62, 1), (60, 1), (62, Fraction(1, 2)), (60, Fraction(1, 2)), (59, 1), (60, 2), (None, 2)]
    parts = _parts(write_musicxml(tmp_path / "t.musicxml", {"Alto": _phrase_events(alto)}))
    stanza = syllabify_stanza(text.read_text(encoding="utf-8"))
    events = part_events(parts[0]).events
    refused = align_text(stanza, events, DEFAULT_TEXT_THRESHOLDS)
    assert not refused.accepted
    witness = {"pins": [{"syllable": 2, "event": 2}, {"syllable": 3, "event": 4}, {"syllable": 4, "event": 6}], "melismas": [3, 5, 11], "evidence": {"page": "synthetic"}}
    resolved = align_text(stanza, events, DEFAULT_TEXT_THRESHOLDS, witnesses=witness)
    assert resolved.accepted, resolved.refusal
    assert resolved.melisma_events == [3, 5, 11]
    contradictory = align_text(stanza, events, DEFAULT_TEXT_THRESHOLDS, witnesses={"pins": [{"syllable": 0, "event": 6}]})
    assert not contradictory.accepted


def test_witnessed_repeat_and_line_override_follow_the_print(tmp_path: Path) -> None:
    """A repeated final word re-sings its syllable on the extra note; a per-voice un-elided line gives that voice one
    more syllable so its extra note needs no melisma. Both are recorded witnesses, not guesses."""
    text = tmp_path / "psalm.txt"
    text.write_text("Qui au con-seil des\nma-lins n'a e-té,\n", encoding="utf-8")
    melody = [(67, 1), (67, 1), (69, 1), (71, 1), (72, 2), (None, 2), (71, 1), (69, 1), (67, 1), (65, 1), (64, 2), (62, 2), (None, 2)]
    parts = _parts(write_musicxml(tmp_path / "t.musicxml", {"Alto": _phrase_events(melody)}))
    stanza = syllabify_stanza(text.read_text(encoding="utf-8"))
    events = part_events(parts[0]).events
    plain = align_text(stanza, events, DEFAULT_TEXT_THRESHOLDS)
    assert not plain.accepted  # the extra final note has no rhythmic evidence for a melisma
    witness = {"repeats": [{"syllable": 9, "event": 11}], "evidence": {"page": "synthetic: 'e-té. té.'"}}
    repeated = align_text(stanza, events, DEFAULT_TEXT_THRESHOLDS, witnesses=witness)
    assert repeated.accepted, repeated.refusal
    inserted = text_lyrics(stanza, repeated, part_events(parts[0]), repeats=witness["repeats"])
    assert [item.lyric.text for item in inserted][-2:] == ["té,", "té,"]
    record = {
        "work_id": "synthetic",
        "policy": "text-alignment",
        "text": {"path": str(text), "sha256": hashlib.sha256(text.read_bytes()).hexdigest(), "voices": ["alto"], "witnesses": {"alto": {"line_overrides": {"2": "ma-lins n'a e-té, é"}}}},
    }
    parts = _parts(write_musicxml(tmp_path / "t2.musicxml", {"Alto": _phrase_events(melody)}))
    created, _removed, receipt = enrich_score_lyrics([parts[0]] * 4, record)
    assert receipt["status"] == "restored" and len(created) == 11 * 4 or receipt["alignment"]["voices"]["alto"]["accepted"]


def test_score_correction_replaces_only_the_declared_reading_and_receipts_it(tmp_path: Path) -> None:
    import json

    from tools.musicxml_to_melo.score_correction import CorrectionRefused, apply_corrections

    parts = _target_measures()
    parts["Soprano"][1] = [("Bb4", 1), ("Bb4", Fraction(1, 2)), ("A4", Fraction(1, 2)), ("A4", 2)]
    source = write_musicxml(tmp_path / "source.musicxml", parts)
    corrections = [
        {
            "voice": "soprano",
            "measure": "2",
            "before": [["Bb4", "1"], ["Bb4", "1/2"], ["A4", "1/2"], ["A4", "2"]],
            "after": [["Bb4", "3/2"], ["A4", "1/2"], ["A4", "2"]],
            "source": {"citation": "synthetic authoritative score", "page": 1},
            "reason": "test",
        }
    ]
    receipt = apply_corrections(source, corrections, tmp_path / "corrected.musicxml")
    assert receipt["corrections"][0]["attack_count_before"] == 4 and receipt["corrections"][0]["attack_count_after"] == 3
    assert receipt["corrections"][0]["before"][1] == {"pitch": "Bb4", "quarters": "1/2", "beat": "2"}
    assert receipt["original"]["sha256"] != receipt["corrected"]["sha256"]
    corrected = _parts(tmp_path / "corrected.musicxml")
    events = part_events(corrected[0]).events
    assert [(event.midi, str(event.duration)) for event in events[4:7]] == [(70, "3/2"), (69, "1/2"), (69, "2")]
    assert _lyric_texts(corrected[1]) == [None] * 9  # other parts untouched
    with pytest.raises(CorrectionRefused, match="declared prior reading"):
        apply_corrections(source, [{**corrections[0], "before": [["Bb4", "2"], ["A4", "2"]]}], tmp_path / "x.musicxml")
    with pytest.raises(CorrectionRefused, match="measure length"):
        apply_corrections(source, [{**corrections[0], "after": [["Bb4", "1"], ["A4", "2"]]}], tmp_path / "y.musicxml")
