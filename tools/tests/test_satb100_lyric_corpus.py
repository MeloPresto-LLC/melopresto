# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Corpus-level gates for the SATB-100 lyric restoration."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

from lxml import etree
import pytest

from tools.musicxml_to_melo.preanalyzed_satb import MELO, _semantic_fingerprint, convert_preanalyzed_satb
from tools.musicxml_to_melo.run_satb100_lyric_validation import _created_layout_elements, _release_metadata_elements

_EXTERNAL_ROOT = os.environ.get("MELO_EXTERNAL_CORPUS_ROOT")
if not _EXTERNAL_ROOT:
    pytest.skip("MELO_EXTERNAL_CORPUS_ROOT is not set", allow_module_level=True)
EXECUTION = Path(_EXTERNAL_ROOT) / "Music-XML-to-MeloPresto/Choral/Option3/MT-Adjudicator/Execution"
if not (EXECUTION / "PRODUCTION_100_SET_V3.json").exists():
    pytest.skip("External SATB-100 corpus fixtures are absent", allow_module_level=True)
V3 = EXECUTION / "production-100-v3"
V4 = EXECUTION / "production-100-v4-lyrics"
V4_FINALIZED_MANIFEST = EXECUTION / "production-100-v5-release-inputs" / "lyric-source-manifest-v4-finalized.json"
PRODUCTION_V3 = json.loads((EXECUTION / "PRODUCTION_100_SET_V3.json").read_text(encoding="utf-8"))
WORK_IDS = [row["work_id"] for row in PRODUCTION_V3["works"]]


def _score(result_root: Path, work_id: str) -> Path:
    """A set's converted score for one work, named as the converter writes it."""
    return result_root / work_id / f"{work_id}.melo.musicxml"


BACH_GAPS = [
    "bach-chorale-006", "bach-chorale-025", "bach-chorale-038", "bach-chorale-117",
    "bach-chorale-121", "bach-chorale-170", "bach-chorale-245", "bach-chorale-344",
]
MOVEMENT_TEXT_MISMATCHES = [
    "bach-chorale-026", "bach-chorale-028", "bach-chorale-029", "bach-chorale-035", "bach-chorale-090",
    "bach-chorale-095", "bach-chorale-102", "bach-chorale-108", "bach-chorale-217", "bach-chorale-233", "bach-chorale-310",
]
GOUDIMEL = [work_id for work_id in WORK_IDS if work_id.startswith("goudimel-psalm-")]


def _lyric_elements(path: Path) -> list[etree._Element]:
    root = etree.parse(str(path)).getroot()
    return [item for item in root.iter() if isinstance(item.tag, str) and etree.QName(item).localname == "lyric"]


def _soprano_lyric_count(path: Path, number: str | None = None) -> int:
    root = etree.parse(str(path)).getroot()
    soprano = [item for item in root if isinstance(item.tag, str) and etree.QName(item).localname == "part"][0]
    return sum(1 for item in soprano.iter("lyric") if number is None or item.get("number", "1") == number)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _non_lyric_fingerprint(path: Path, lyric_receipt: dict | None = None):
    root = etree.parse(str(path)).getroot()
    skipped = {item for item in root.iter() if isinstance(item.tag, str) and etree.QName(item).localname == "lyric"}
    if lyric_receipt is not None:
        skipped |= _created_layout_elements(root, lyric_receipt)
    return _semantic_fingerprint(root, skipped)


def test_identity_credit_metadata_is_excluded_from_the_musical_fingerprint() -> None:
    frozen = etree.fromstring(
        b"<score-partwise><work><work-title>bwv404.mxl</work-title></work><movement-title>bwv404.mxl</movement-title><identification><creator type='composer'>J.S. Bach</creator></identification><credit><credit-words>BWV 404</credit-words></credit><part-list/></score-partwise>"
    )
    repaired = etree.fromstring(
        b"<score-partwise><work><work-title>O Traurigkeit, o Herzeleid!</work-title></work><movement-title>O Traurigkeit, o Herzeleid!</movement-title><identification><creator type='composer'>J.S. Bach</creator></identification><credit><credit-type>title</credit-type><credit-words>O Traurigkeit, o Herzeleid!</credit-words></credit><credit><credit-type>composer</credit-type><credit-words>J.S. Bach</credit-words></credit><part-list/></score-partwise>"
    )

    assert _semantic_fingerprint(repaired, _release_metadata_elements(repaired)) == _semantic_fingerprint(frozen, _release_metadata_elements(frozen))


def test_v3_baseline_lacks_lyrics_for_the_forty_two_queued_works() -> None:
    assert len(BACH_GAPS) == 8 and len(GOUDIMEL) == 34
    for work_id in [*BACH_GAPS, *GOUDIMEL]:
        assert _lyric_elements(_score(V3, work_id)) == [], work_id


def test_frozen_v3_is_unmodified() -> None:
    frozen = json.loads((V4 / "frozen-v3-hashes.json").read_text(encoding="utf-8"))
    assert Path(frozen["root"]) == V3
    current = {
        str(path.relative_to(V3)): _sha256(path)
        for path in sorted(V3.rglob("*"))
        if path.is_file()
    }
    assert current == frozen["files"]


def test_v4_carries_a_receipt_for_every_fixed_work() -> None:
    manifest = json.loads((V4 / "lyric-source-manifest.json").read_text(encoding="utf-8"))
    assert [record["work_id"] for record in manifest["works"]] == WORK_IDS
    for work_id in WORK_IDS:
        receipt = json.loads((V4 / work_id / "lyric-alignment-receipt.json").read_text(encoding="utf-8"))
        assert receipt["work_id"] == work_id
        assert receipt["status"] in {"restored", "preserved", "blocked", "partial"}
        output = _score(V4, work_id)
        assert output.is_file(), work_id
        if receipt["status"] in {"blocked", "partial"}:
            assert receipt["refusal"], work_id
            assert receipt["focused_review"], work_id
        if receipt["status"] in {"restored", "preserved"}:
            assert _soprano_lyric_count(output) > 0, work_id


def test_v4_bach_gaps_and_goudimel_first_strophes_are_resolved_or_individually_blocked() -> None:
    manifest = json.loads(V4_FINALIZED_MANIFEST.read_text(encoding="utf-8"))
    by_id = {record["work_id"]: record for record in manifest["works"]}
    for work_id in [*BACH_GAPS, *GOUDIMEL, *MOVEMENT_TEXT_MISMATCHES]:
        receipt = json.loads((V4 / work_id / "lyric-alignment-receipt.json").read_text(encoding="utf-8"))
        assert receipt["status"] in {"restored", "blocked", "partial"}, work_id
        record = by_id[work_id]
        if receipt["status"] in {"restored", "partial"}:
            assert receipt["source"]["sha256"], work_id
            assert receipt["alignment"]["method"] in {"encoded-donor-event-alignment", "text-constraint-alignment", "transcribed-underlay"}, work_id
            assert record["result"]["output_sha256"] == _sha256(_score(V4, work_id))
        else:
            assert record["result"]["status"] == "blocked"
        assert record["result"]["status"] == receipt["status"]
    for work_id in GOUDIMEL:
        record = by_id[work_id]
        assert record["text"]["strophes_supplied"] == (
            ["1", "2", "3", "4"] if work_id == "goudimel-psalm-001" else ["1", "2", "3", "4", "5", "6", "7"] if work_id == "goudimel-psalm-003" else ["1"]
        )


def test_v4_preserves_the_v3_non_lyric_semantic_fingerprint() -> None:
    manifest = json.loads((V4 / "lyric-source-manifest.json").read_text(encoding="utf-8"))
    corrected = {record["work_id"] for record in manifest["works"] if record.get("score_correction")}
    for work_id in WORK_IDS:
        if work_id in corrected:
            continue  # covered by test_v4_score_corrections_are_receipted_scoped_and_flagged
        lyric_receipt = json.loads((V4 / work_id / "lyric-alignment-receipt.json").read_text(encoding="utf-8"))
        assert _non_lyric_fingerprint(_score(V4, work_id), lyric_receipt) == _non_lyric_fingerprint(
            _score(V3, work_id)
        ), work_id


@pytest.mark.parametrize("work_id", ["goudimel-psalm-003", "goudimel-psalm-098", "bach-chorale-006"])
def test_lyric_source_records_drive_conversion_end_to_end(work_id: str, tmp_path: Path) -> None:
    manifest = json.loads((V4 / "lyric-source-manifest.json").read_text(encoding="utf-8"))
    record = next(item for item in manifest["works"] if item["work_id"] == work_id)
    row = next(item for item in PRODUCTION_V3["works"] if item["work_id"] == work_id)
    output = tmp_path / f"{work_id}.melo.musicxml"
    report = convert_preanalyzed_satb(
        Path(row["score_path"]),
        Path(row["analysis_path"]),
        output,
        tmp_path / "report.json",
        lyric_source=record,
        lyric_receipt_path=tmp_path / "lyric-alignment-receipt.json",
    )
    assert report["status"] == "converted", report.get("refusal")
    assert report["validation"]["xsd"]["passed"] and report["validation"]["schematron"]["passed"]
    assert report["output"]["source_preservation_passed"]
    assert report["lyrics"]["status"] == "restored"
    assert report["lyrics"]["parts"]["soprano"]["syllables"] > 0
    assert _soprano_lyric_count(output) == report["lyrics"]["parts"]["soprano"]["syllables"]
    if work_id == "goudimel-psalm-098":
        lyric_receipt = json.loads((tmp_path / "lyric-alignment-receipt.json").read_text(encoding="utf-8"))
        assert lyric_receipt["parts"]["bass"]["syllables"] == 68
        assert lyric_receipt["alignment"]["voices"]["bass"]["melisma_events"] == [42]
        assert lyric_receipt["alignment"]["voices"]["bass"]["witness"]["expansions"][0]["marker"] == ".ii."
    root = etree.parse(str(output)).getroot()
    assert len(root.xpath("//melo:staff-state", namespaces={"melo": MELO})) >= 4


def test_v4_goudimel_restores_or_individually_refuses_every_voice() -> None:
    """The 1565 print underlays all four voices: a work is `restored` only when every voice carries note-linked
    lyrics; any refused voice makes the work `partial` (or `blocked` when no voice aligns), with its own refusal."""
    for work_id in GOUDIMEL:
        receipt = json.loads((V4 / work_id / "lyric-alignment-receipt.json").read_text(encoding="utf-8"))
        voices = (receipt.get("alignment") or {}).get("voices") or {}
        assert set(voices) == {"soprano", "alto", "tenor", "bass"}, (work_id, sorted(voices))
        root = etree.parse(str(_score(V4, work_id))).getroot()
        parts = [item for item in root if isinstance(item.tag, str) and etree.QName(item).localname == "part"]
        refused = []
        for name, part in zip(("soprano", "alto", "tenor", "bass"), parts):
            voice = voices[name]
            count = sum(1 for item in part.iter() if isinstance(item.tag, str) and etree.QName(item).localname == "lyric")
            if voice["accepted"]:
                assert count > 0, (work_id, name)
                repeats = len(((voice.get("witness") or {}).get("repeats")) or [])
                assert voice["assignment_count"] + repeats == count, (work_id, name)
            else:
                refused.append(name)
                assert voice["refusal"], (work_id, name)
                assert count == 0, (work_id, name)
                assert any(name in item for item in receipt["focused_review"]), (work_id, name)
        if refused:
            assert receipt["status"] in {"partial", "blocked"}, (work_id, refused, receipt["status"])
            assert receipt["refusal"], work_id
        else:
            assert receipt["status"] == "restored", work_id


def _measure_fingerprints(path: Path):
    """Per-part, per-measure non-lyric fingerprints."""
    root = etree.parse(str(path)).getroot()
    skipped = {item for item in root.iter() if isinstance(item.tag, str) and etree.QName(item).localname == "lyric"}
    result = {}
    for index, part in enumerate(item for item in root if isinstance(item.tag, str) and etree.QName(item).localname == "part"):
        for measure in (item for item in part if isinstance(item.tag, str) and etree.QName(item).localname == "measure"):
            result[(index, measure.get("number"))] = _semantic_fingerprint(measure, skipped, root=False)
    return result


def test_v4_score_corrections_are_receipted_scoped_and_flagged() -> None:
    """A corrected work differs from frozen v3 only in the declared soprano measures, carries a before/after receipt,
    and keeps the correction as a prominent focused-review item."""
    manifest = json.loads((V4 / "lyric-source-manifest.json").read_text(encoding="utf-8"))
    corrected = [record for record in manifest["works"] if record.get("score_correction")]
    assert {record["work_id"] for record in corrected} == {"bach-chorale-121", "bach-chorale-233"}
    for record in corrected:
        work_id = record["work_id"]
        receipt = json.loads((V4 / work_id / "score-correction-receipt.json").read_text(encoding="utf-8"))
        declared = {(0, str(item["measure"])) for item in record["score_correction"]["corrections"]}
        assert {(0, item["measure"]) for item in receipt["corrections"]} == declared
        assert all(item["source"] and item["source"].get("sha256") for item in receipt["corrections"]), work_id
        before, after = _measure_fingerprints(_score(V3, work_id)), _measure_fingerprints(_score(V4, work_id))
        assert set(before) == set(after)
        changed = {key for key in before if before[key] != after[key]}
        assert changed == declared, (work_id, sorted(changed), sorted(declared))
        assert any("score correction" in item.lower() for item in record["focused_review"]), work_id
        lyric_receipt = json.loads((V4 / work_id / "lyric-alignment-receipt.json").read_text(encoding="utf-8"))
        assert lyric_receipt["status"] == "restored", work_id
