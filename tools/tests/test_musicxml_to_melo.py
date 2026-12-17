# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from pathlib import Path

from tools.musicxml_to_melo.analysis import _key_decision, convert_document


def test_declared_seven_mode_mapping_uses_signature_and_mode() -> None:
    decision = _key_decision(
        [{"part_index": 1, "measure_index": 1, "fifths": 0, "mode": "dorian"}],
        {"winner": None, "agreement": 0.0, "median_margin": None},
    )
    assert decision["conventional_tonic"] == "D"
    assert decision["melo_mode"] == "Re-mode"
    assert decision["mode_rotation"] == 1


def test_converter_splices_melo_v5_and_runs_the_chord_normalizer(tmp_path: Path) -> None:
    source = Path(__file__).parent / "fixtures/stock_musicxml_c_major.musicxml"
    output = tmp_path / "converted.musicxml"
    analysis = tmp_path / "analysis.json"
    result = convert_document(source, output, analysis)
    assert result["status"] == "converted", result.get("refusal")
    converted = output.read_text(encoding="utf-8")
    assert 'xmlns:melo="urn:melopresto:musicxml:5"' in converted
    assert converted.count("<melo:pitch ") == 4
    assert "<melo:tonic-ambit>tonic-bounded</melo:tonic-ambit>" in converted
    assert result["chord_analysis"]["result_counts"]["Named"] >= 1
    assert result["chord_analysis"]["carrier"] == (
        "analysis-sidecar-only; bounded emitter is MeloPresto-MusicXML v5"
    )
    assert result["chord_analysis"]["known_successor"] == (
        "MeloPresto-MusicXML v5 melo:chord-name; chord emission remains separate"
    )
    assert any(
        event.get("melo_full") == "Do5"
        for event in result["chord_analysis"]["events"]
    )


def test_multiple_distinct_keys_are_a_review_result(tmp_path: Path) -> None:
    source = Path(__file__).parent / "fixtures/stock_musicxml_c_major.musicxml"
    changed = tmp_path / "changed.musicxml"
    changed.write_text(
        source.read_text(encoding="utf-8").replace(
            "</measure>",
            "<attributes><key><fifths>1</fifths><mode>major</mode></key></attributes></measure>",
        ),
        encoding="utf-8",
    )
    result = convert_document(changed, tmp_path / "out.musicxml", tmp_path / "analysis.json")
    assert result["status"] == "needs-review"
    assert "changing key timeline" in result["refusal"]
    assert not (tmp_path / "out.musicxml").exists()


def test_spelled_tonic_is_preserved_without_enharmonic_normalization(tmp_path: Path) -> None:
    source = Path(__file__).parent / "fixtures/stock_musicxml_c_major.musicxml"
    changed = tmp_path / "c-sharp.musicxml"
    text = source.read_text(encoding="utf-8")
    text = text.replace("<fifths>0</fifths>", "<fifths>7</fifths>")
    text = text.replace("<step>C</step>", "<step>C</step><alter>1</alter>")
    text = text.replace("<step>E</step>", "<step>E</step><alter>1</alter>")
    text = text.replace("<step>G</step>", "<step>G</step><alter>1</alter>")
    changed.write_text(text, encoding="utf-8")
    result = convert_document(changed, tmp_path / "out.musicxml", tmp_path / "analysis.json")
    assert result["status"] == "converted", result.get("refusal")
    assert result["kernel"]["reference_timeline"]["initial"] == {"step": "D", "alter": 1, "octave": 4}
    assert result["kernel"]["reference_timeline"]["events"] == []
    assert "reference" not in result["kernel"]["configuration"]
    assert "state" not in result["kernel"]
    assert changed.read_text(encoding="utf-8") == text
    converted = (tmp_path / "out.musicxml").read_text(encoding="utf-8")
    assert '<melo:initial-pitch step="D" alter="1" octave="4"/>' in converted
    assert "key-number" not in converted
