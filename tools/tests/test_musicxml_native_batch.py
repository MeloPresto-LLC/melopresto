# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from pathlib import Path
import pytest

from tools.musicxml_to_melo.native_batch import _snapshot, discover_musescore


def test_snapshot_refuses_old_state_instead_of_reporting_empty_equal_snapshots(tmp_path):
    source = tmp_path / 'old.musicxml'
    source.write_text('<score-partwise xmlns:j="urn:melopresto:musicxml:4"><j:staff-state/></score-partwise>')
    with pytest.raises(ValueError, match='version 5'):
        _snapshot(source)


def test_snapshot_treats_the_retired_namespace_as_unknown(tmp_path):
    """A urn:jims:musicxml element is an unknown element, not an old MeloPresto state."""
    retired = tmp_path / 'retired.musicxml'
    retired.write_text('<score-partwise xmlns:j="urn:jims:musicxml:4"><j:staff-state/></score-partwise>')
    plain = tmp_path / 'plain.musicxml'
    plain.write_text('<score-partwise/>')
    assert _snapshot(retired) == _snapshot(plain)


def test_snapshot_detects_native_mid_measure_state_drift(tmp_path: Path) -> None:
    template = """<score-partwise xmlns:melo="urn:melopresto:musicxml:5"><part id="P1"><measure number="1"><attributes><divisions>1</divisions><melo:staff-state><melo:tonic-ambit>tonic-bounded</melo:tonic-ambit></melo:staff-state></attributes><harmony><melo:chord-name>Do</melo:chord-name></harmony><note><pitch><step>{step}</step><octave>4</octave></pitch><duration>2</duration><melo:pitch n-per="0" n-gen="0"/></note>{position}<attributes><melo:staff-state><melo:tonic-ambit>tonic-centered</melo:tonic-ambit></melo:staff-state></attributes></measure></part></score-partwise>"""
    source = tmp_path / "source.musicxml"
    roundtrip = tmp_path / "roundtrip.musicxml"
    source.write_text(template.format(step="B", position=""), encoding="utf-8")
    roundtrip.write_text(
        template.format(step="E", position="<backup><duration>2</duration></backup>"),
        encoding="utf-8",
    )
    before = _snapshot(source)
    after = _snapshot(roundtrip)
    assert before["chords"] == after["chords"]
    assert before["melody_part"] == after["melody_part"] == "soprano"
    assert before["states"] != after["states"]
    assert before["pitches"] != after["pitches"]


def test_snapshot_uses_schema_default_melody_but_preserves_tenor(tmp_path):
    source = tmp_path / 'score.musicxml'
    source.write_text('<score-partwise xmlns:m="urn:melopresto:musicxml:5"/>')
    absent = _snapshot(source)
    source.write_text('<score-partwise xmlns:m="urn:melopresto:musicxml:5"><m:melody-part>soprano</m:melody-part></score-partwise>')
    assert absent['melody_part'] == 'soprano'
    assert _snapshot(source)['melody_part'] == absent['melody_part']
    source.write_text('<score-partwise xmlns:m="urn:melopresto:musicxml:5"><m:melody-part>tenor</m:melody-part></score-partwise>')
    assert _snapshot(source)['melody_part'] == 'tenor'


def test_explicit_musescore_path_is_portable(tmp_path: Path) -> None:
    executable = tmp_path / "Score with spaces" / "mscore"
    executable.parent.mkdir()
    executable.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    executable.chmod(0o755)
    assert discover_musescore(executable) == executable


def test_snapshot_compares_implicit_first_staff_but_keeps_other_staff_distinct(tmp_path):
    def score(number):
        path = tmp_path / ('staff' + (number or 'implicit') + '.musicxml')
        attr = '' if number is None else f' number="{number}"'
        path.write_text('<score-partwise xmlns:m="urn:melopresto:musicxml:5"><part><measure>'
                        f'<attributes><m:staff-state{attr}/></attributes></measure></part></score-partwise>')
        return _snapshot(path)
    assert score(None)['states'] == score('1')['states']
    assert score(None)['states'] != score('2')['states']


def test_validation_resolves_relative_output_before_changing_directory(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from tools.musicxml_to_melo import preanalyzed_satb as module
    monkeypatch.chdir(tmp_path)
    commands = []
    def run(command, **kwargs):
        commands.append(command)
        return SimpleNamespace(returncode=0, stderr='', stdout='')
    monkeypatch.setattr(module.subprocess, 'run', run)
    monkeypatch.setattr(module, 'discover_musicxml_melo_root', lambda _: tmp_path)
    module._validate(Path('output.musicxml'), tmp_path)
    assert str(tmp_path / 'output.musicxml') in commands[1]


def test_snapshot_compares_effective_states_and_detects_real_changes(tmp_path):
    def snapshot(repeated):
        path = tmp_path / 'repeat.musicxml'
        state = '<m:staff-state><m:mode-rotation>0</m:mode-rotation></m:staff-state>'
        path.write_text('<score-partwise xmlns:m="urn:melopresto:musicxml:5"><part id="P1"><measure><attributes>' + state + '</attributes></measure><measure>' + repeated + '</measure></part></score-partwise>')
        return _snapshot(path)['states']
    assert snapshot('<attributes><m:staff-state number="1"><m:mode-rotation>0</m:mode-rotation></m:staff-state></attributes>') == snapshot('')
    assert snapshot('<attributes><m:staff-state><m:mode-rotation>1</m:mode-rotation></m:staff-state></attributes>') != snapshot('')
