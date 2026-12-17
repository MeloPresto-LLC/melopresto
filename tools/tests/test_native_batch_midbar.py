# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from pathlib import Path

from tools.musicxml_to_melo.native_batch import _snapshot


def test_native_roundtrip_snapshot_records_exact_midbar_state_position(tmp_path: Path) -> None:
    source = tmp_path / "midbar.musicxml"
    source.write_text(
        """<?xml version="1.0" encoding="UTF-8"?>
<score-partwise xmlns:melo="urn:melopresto:musicxml:5">
  <part-list><score-part id="P1"><part-name>S</part-name></score-part></part-list>
  <part id="P1"><measure number="1">
    <attributes><divisions>4</divisions><melo:staff-state number="1"><melo:mode-rotation>0</melo:mode-rotation></melo:staff-state></attributes>
    <forward><duration>2</duration></forward>
    <attributes><melo:staff-state number="1"><melo:mode-rotation>4</melo:mode-rotation></melo:staff-state></attributes>
    <backup><duration>2</duration></backup>
  </measure></part>
</score-partwise>
""",
        encoding="utf-8",
    )

    snapshot = _snapshot(source)

    assert [item[2] for item in snapshot["states"]] == ["0", "1/2"]


def test_native_snapshot_normalizes_equivalent_musicxml_lexemes(tmp_path: Path) -> None:
    template = """<score-partwise xmlns:melo="urn:melopresto:musicxml:5"><part id="P1"><measure number="1"><attributes><divisions>2</divisions><melo:staff-state><melo:generator-cents>{cents}</melo:generator-cents></melo:staff-state></attributes><harmony><offset>{offset}</offset><melo:chord-name>Do</melo:chord-name></harmony><note><pitch><step>C</step>{alter}<octave>4</octave></pitch><duration>2</duration><melo:pitch n-per="0" n-gen="0"/></note></measure></part></score-partwise>"""
    source = tmp_path / "source.musicxml"
    roundtrip = tmp_path / "roundtrip.musicxml"
    source.write_text(
        template.format(cents="700.0", offset="1.5", alter="<alter>0</alter>"),
        encoding="utf-8",
    )
    roundtrip.write_text(
        template.format(cents="700", offset="1.50", alter=""),
        encoding="utf-8",
    )

    before = _snapshot(source)
    after = _snapshot(roundtrip)

    assert before == after
    assert before["chords"][0][2] == "3/4"


def test_native_snapshot_detects_reference_path_changes(tmp_path):
    template = '''<score-partwise xmlns:melo="urn:melopresto:musicxml:5"><melo:reference-timeline>
    <melo:initial-pitch step="D" alter="0" octave="4"/>
    <melo:relative-key-change numerator="1" denominator="4" n-per="{p}" n-gen="{g}"/>
    </melo:reference-timeline></score-partwise>'''
    before, after = tmp_path / 'before.musicxml', tmp_path / 'after.musicxml'
    before.write_text(template.format(p=7, g=-12))
    after.write_text(template.format(p=0, g=0))
    assert _snapshot(before)['reference_timeline'] != _snapshot(after)['reference_timeline']
