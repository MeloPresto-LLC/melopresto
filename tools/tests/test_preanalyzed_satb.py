# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0

from __future__ import annotations

from fractions import Fraction
import json
import os
from pathlib import Path

from lxml import etree
import pytest

from tools.musicxml_to_melo.preanalyzed_satb import MELO, convert_preanalyzed_satb, discover_musicxml_melo_root
from tools.musicxml_to_melo.mt_adjudication import TransitionDecision
from tools.musicxml_to_melo.preanalyzed_satb import _analysis_events


_EXTERNAL_ROOT = os.environ.get("MELO_EXTERNAL_CORPUS_ROOT")
if not _EXTERNAL_ROOT:
    pytest.skip("MELO_EXTERNAL_CORPUS_ROOT is not set", allow_module_level=True)
PROJECT = Path(_EXTERNAL_ROOT)
if not (PROJECT / "Music-XML-to-MeloPresto/Choral/Option3/manifest/option3-manifest-v1.json").exists():
    pytest.skip("External SATB corpus manifests are absent", allow_module_level=True)
MANIFEST = json.loads(
    (PROJECT / "Music-XML-to-MeloPresto/Choral/Option3/manifest/option3-manifest-v1.json").read_text()
)
PRODUCTION = json.loads(
    (PROJECT / "Music-XML-to-MeloPresto/Choral/Option3/MT-Adjudicator/Execution/PRODUCTION_100_SET.json").read_text()
)
PRODUCTION_V2 = json.loads(
    (PROJECT / "Music-XML-to-MeloPresto/Choral/Option3/MT-Adjudicator/Execution/PRODUCTION_100_SET_V2.json").read_text()
)
PRODUCTION_V3 = json.loads(
    (PROJECT / "Music-XML-to-MeloPresto/Choral/Option3/MT-Adjudicator/Execution/PRODUCTION_100_SET_V3.json").read_text()
)


def _manifest_work(work_id: str) -> dict:
    return next(
        item
        for item in [*MANIFEST["works"], *PRODUCTION["works"]]
        if item["work_id"] == work_id
    )


def _production_v2_work(work_id: str) -> dict:
    return next(item for item in PRODUCTION_V2["works"] if item["work_id"] == work_id)


def _production_v3_work(work_id: str) -> dict:
    return next(item for item in PRODUCTION_V3["works"] if item["work_id"] == work_id)


def test_goudimel_psalm_one_emits_valid_v5_satb(tmp_path: Path) -> None:
    row = _manifest_work("goudimel-psalm-001")
    source = Path(row["score_path"])
    analysis = Path(row["analysis_path"])
    output = tmp_path / "goudimel-001.melo.musicxml"
    report_path = tmp_path / "goudimel-001.report.json"
    report = convert_preanalyzed_satb(source, analysis, output, report_path)
    assert report["status"] == "converted", report.get("refusal")
    assert report["validation"]["xsd"]["passed"]
    assert report["validation"]["schematron"]["passed"]
    assert report["output"]["source_preservation_passed"]
    assert report["chords"]["emitted_count"] > 0
    root = etree.parse(str(output)).getroot()
    ns = {"melo": MELO}
    states = root.xpath("//melo:staff-state", namespaces=ns)
    assert len(states) >= 4
    assert len({item.findtext(f"{{{MELO}}}tonic-ambit") for item in states}) == 1
    assert len(root.xpath("//melo:melody-part[.='soprano']", namespaces=ns)) == 1
    assert len(root.xpath("//melo:chord-name", namespaces=ns)) == report["chords"]["emitted_count"]
    assert len(root.xpath("//melo:pitch", namespaces=ns)) == report["output"]["melo_pitch_count"]
    score_parts = root.xpath("./part-list/score-part")
    assert [(item.findtext("part-name"), item.findtext("part-abbreviation")) for item in score_parts] == [
        ("Soprano", "S"),
        ("Alto", "A"),
        ("Tenor", "T"),
        ("Bass", "B"),
    ]


def test_explicit_schema_root_is_portable_and_production_modules_have_no_user_path() -> None:
    assert discover_musicxml_melo_root(PROJECT / "GitHub" / "musicxml-melo") == PROJECT / "GitHub" / "musicxml-melo"
    production_sources = [
        Path(__file__).parents[1] / "musicxml_to_melo" / "preanalyzed_satb.py",
        Path(__file__).parents[1] / "musicxml_to_melo" / "native_batch.py",
    ]
    assert all("~/Developer" not in path.read_text(encoding="utf-8") for path in production_sources)


def test_rejected_source_changes_keep_one_state_and_emit_actual_applied_names(tmp_path: Path) -> None:
    from music21 import converter

    row = _manifest_work("bach-chorale-004")
    events = _analysis_events(converter.parse(Path(row["analysis_path"]), format="romanText"))
    count = sum(
        (events[index]["conventional_tonic"], events[index]["mode"])
        != (events[index - 1]["conventional_tonic"], events[index - 1]["mode"])
        for index in range(1, len(events))
    )
    decisions = [
        TransitionDecision(f"bach-chorale-004:transition:{index:03d}", "tonicization")
        for index in range(1, count + 1)
    ]
    report = convert_preanalyzed_satb(
        Path(row["score_path"]),
        Path(row["analysis_path"]),
        tmp_path / "adjudicated.musicxml",
        tmp_path / "adjudicated-report.json",
        adjudication_decisions=decisions,
        adjudication_mode="adjudicated",
    )
    assert report["status"] == "converted", report.get("refusal")
    assert len(report["tonal_timeline"]) == 1
    assert len(report["mt_adjudication"]["candidates"]) == count
    applied_names = [event["melo_full"] for event in report["chords"]["events"] if ":" in str(event["melo_full"])]
    assert len(set(applied_names)) >= 3


def test_pitch_misaligned_analysis_is_refused_even_when_timing_boundaries_are_valid(tmp_path: Path) -> None:
    row = _manifest_work("bach-chorale-170")
    report = convert_preanalyzed_satb(
        Path(row["score_path"]),
        Path(row["analysis_path"]),
        tmp_path / "bach-170.musicxml",
        tmp_path / "bach-170.json",
    )
    assert report["status"] == "needs-review"
    assert "harmonic pitch alignment" in report["refusal"]


@pytest.mark.parametrize(
    ("work_id", "expected_delta", "expected_initial_tonic"),
    [
        ("bach-chorale-025", 1, "F#"),
        ("bach-chorale-038", 4, "G"),
    ],
)
def test_constant_score_transposition_is_detected_and_applied_to_analysis_states(
    work_id: str,
    expected_delta: int,
    expected_initial_tonic: str,
    tmp_path: Path,
) -> None:
    row = _production_v2_work(work_id)
    report = convert_preanalyzed_satb(
        Path(row["score_path"]),
        Path(row["analysis_path"]),
        tmp_path / f"{work_id}.musicxml",
        tmp_path / f"{work_id}.json",
    )

    assert report["status"] == "converted", report.get("refusal")
    assert report["alignment"]["harmonic_pitch_alignment"]["chromatic_transposition"] == expected_delta
    assert report["tonal_timeline"][0]["conventional_tonic"] == expected_initial_tonic


def test_filename_derived_catalog_title_is_replaced_and_receives_composer_credit(tmp_path: Path) -> None:
    row = _manifest_work("bach-chorale-057")
    output = tmp_path / "bach-057.musicxml"
    report = convert_preanalyzed_satb(
        Path(row["score_path"]),
        Path(row["analysis_path"]),
        output,
        tmp_path / "bach-057.json",
        identity_metadata={"title": row["title"], "composer": row["composer"]},
    )

    assert report["status"] == "converted", report.get("refusal")
    assert report["output"]["source_preservation_passed"]
    assert report["identity_metadata"] == {"title": row["title"], "composer": "J.S. Bach"}
    root = etree.parse(str(output)).getroot()
    assert root.xpath("./work/work-title/text()") == [row["title"]]
    assert root.xpath("./movement-title/text()") == [row["title"]]
    assert root.xpath("./credit[credit-type='title']/credit-words/text()") == [row["title"]]
    assert root.xpath("./credit[credit-type='composer']/credit-words/text()") == ["J.S. Bach"]
    assert not root.xpath("./credit/credit-words[text()='BWV 404']")


def test_meaningful_source_title_is_preserved_over_manifest_title(tmp_path: Path) -> None:
    row = _production_v3_work("bach-chorale-038")
    output = tmp_path / "bach-038.musicxml"
    report = convert_preanalyzed_satb(
        Path(row["score_path"]),
        Path(row["analysis_path"]),
        output,
        tmp_path / "bach-038.json",
        identity_metadata={"title": row["title"], "composer": row["composer"]},
    )

    assert report["status"] == "converted", report.get("refusal")
    assert report["output"]["source_preservation_passed"]
    assert report["identity_metadata"]["title"] == "Straf mich nicht in deinem Zorn"
    root = etree.parse(str(output)).getroot()
    assert root.xpath("./work/work-title/text()") == ["Straf mich nicht in deinem Zorn"]
    assert not root.xpath("./credit[credit-type='title']")


def test_scaled_compound_meter_analysis_is_harmonically_realigned(tmp_path: Path) -> None:
    row = _manifest_work("bach-chorale-344")
    report = convert_preanalyzed_satb(
        Path(row["score_path"]),
        Path(row["analysis_path"]),
        tmp_path / "bach-344.musicxml",
        tmp_path / "bach-344.json",
        identity_metadata={"title": row["title"], "composer": row["composer"]},
    )
    assert report["status"] == "converted", report.get("refusal")
    assert report["alignment"]["analysis_time_scale"] == "2/3"
    assert report["alignment"]["scaled_harmonic_alignment"]["agreement_rate"] > 0.98
    assert report["identity_metadata"] == {"title": row["title"], "composer": row["composer"]}


def test_delayed_analysis_seeds_prelude_from_matching_score_key(tmp_path: Path) -> None:
    row = _manifest_work("bach-chorale-137")
    report = convert_preanalyzed_satb(
        Path(row["score_path"]),
        Path(row["analysis_path"]),
        tmp_path / "bach-137.musicxml",
        tmp_path / "bach-137.json",
    )
    assert report["status"] == "converted", report.get("refusal")
    assert report["alignment"]["analysis_unannotated_prelude"]["end_offset_quarter_notes"] == "1"


def test_analysis_undercoverage_remains_an_explicit_refusal(tmp_path: Path) -> None:
    row = _manifest_work("bach-chorale-121")
    report = convert_preanalyzed_satb(
        Path(row["score_path"]),
        Path(row["analysis_path"]),
        tmp_path / "bach-121.musicxml",
        tmp_path / "bach-121.json",
    )
    assert report["status"] == "needs-review"
    assert "analysis ends at 48 before the score ends at 64" in report["refusal"]


def test_non_xml_manifest_source_resolves_to_sibling_musicxml(tmp_path: Path) -> None:
    row = _manifest_work("bach-chorale-006")
    report = convert_preanalyzed_satb(
        Path(row["score_path"]),
        Path(row["analysis_path"]),
        tmp_path / "bach-006.musicxml",
        tmp_path / "bach-006.json",
    )
    assert report["status"] == "converted", report.get("refusal")
    assert report["source"]["resolution"] == "sibling-musicxml-format-resolution"
    assert report["source"]["requested_path"].endswith("bwv281.krn")
    assert report["source"]["path"].endswith("bwv281.mxl")
    assert report["source"]["note_event_difference_count"] == 1


@pytest.mark.parametrize("work_id", ["goudimel-psalm-025", "bach-chorale-121", "bach-chorale-130"])
def test_fixed_work_source_completions_convert_without_replacement(work_id: str, tmp_path: Path) -> None:
    row = _production_v2_work(work_id)
    report = convert_preanalyzed_satb(
        Path(row["score_path"]),
        Path(row["analysis_path"]),
        tmp_path / f"{work_id}.musicxml",
        tmp_path / f"{work_id}.json",
    )
    assert report["status"] == "converted", report.get("refusal")
    assert report["validation"]["xsd"]["passed"]
    assert report["validation"]["schematron"]["passed"]
    assert report["output"]["source_preservation_passed"]
    counts = report["chords"]["result_counts"]
    assert counts.get("Unparseable", 0) == 0
    assert counts["Named"] / sum(counts.values()) >= 0.6


def test_refresh_uses_common_boundary_and_is_idempotent(tmp_path):
    from tools.musicxml_to_melo.refresh_chord_evidence import refresh
    from tools.musicxml_to_melo.native_batch import _snapshot
    row = _manifest_work('bach-chorale-057')
    source, receipt = tmp_path / 'initial.musicxml', tmp_path / 'initial.json'
    initial = convert_preanalyzed_satb(Path(row['score_path']), Path(row['analysis_path']), source, receipt)
    assert initial['status'] == 'converted', initial.get('refusal')
    report, _ = refresh(source, receipt, tmp_path / 'first.musicxml')
    assert report['chords'] == initial['chords']
    assert _snapshot(source) == _snapshot(tmp_path / 'first.musicxml')
    (tmp_path / 'report.json').write_text(json.dumps(report))
    again, _ = refresh(tmp_path / 'first.musicxml', tmp_path / 'report.json', tmp_path / 'again.musicxml')
    assert again['chords'] == report['chords']
    altered = source.read_bytes().replace(b'<step>G</step>', b'<step>A</step>', 1)
    source.write_bytes(altered)
    with pytest.raises(ValueError, match='score changed'):
        refresh(source, receipt, tmp_path / 'refused.musicxml')
    assert not (tmp_path / 'refused.musicxml').exists()
