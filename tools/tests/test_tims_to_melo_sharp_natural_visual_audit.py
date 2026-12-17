# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Tests for the engraved-versus-digital review manifest."""

from __future__ import annotations

import csv
from pathlib import Path

from tools.tims_to_melo.sharp_natural_visual_audit import build_manifest


def _write_tsv(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]), delimiter="\t")
        writer.writeheader()
        writer.writerows(rows)


def test_manifest_locates_exact_staff_voice_and_source_pdf(tmp_path):
    corpus = tmp_path / "example"
    harmony_path = corpus / "harmonies" / "piece.harmonies.tsv"
    note_path = corpus / "notes" / "piece.notes.tsv"
    score_path = corpus / "MS3" / "piece.mscx"
    pdf_path = corpus / "pdf" / "edition.pdf"
    _write_tsv(
        harmony_path,
        [{"mc": "12", "mc_onset": "3/8", "quarterbeats": "51", "label": "bVI(^#2)/III"}],
    )
    _write_tsv(
        note_path,
        [
            {
                "quarterbeats": "52",
                "duration_qb": "1/2",
                "tpc": "4",
                "staff": "1",
                "voice": "1",
                "name": "E",
                "octave": "6",
                "tied": "",
            }
        ],
    )
    score_path.parent.mkdir(parents=True)
    score_path.touch()
    pdf_path.parent.mkdir(parents=True)
    pdf_path.touch()
    result = build_manifest(
        [
            {
                "adjudication": "needs_source_score_review",
                "source_location": "example/harmonies/piece.harmonies.tsv:mc=12;mn=12;onset=3/8",
                "source_label": "bVI(^#2)/III",
                "score_timing_class": "enters_after_harmony_start",
                "score_tone_first_attack_offset_qb": "1",
                "score_tpc": "4",
                "published_tpc": "11",
                "token_id": "token-1",
                "work_id": "work-1",
                "direction": "published_sharp_score_natural",
            }
        ],
        tmp_path,
    )
    assert result["token_count"] == 1
    assert result["all_candidates_have_score_occurrences"] is True
    assert result["all_candidates_have_source_pdfs"] is True
    assert result["rows"][0]["score_occurrences"] == [
        {
            "staff": 1,
            "voice": 1,
            "name": "E",
            "octave": "6",
            "quarterbeats": "52",
            "duration_qb": "1/2",
            "tied": "",
        }
    ]


def test_manifest_uses_metadata_to_narrow_the_source_pdf(tmp_path):
    corpus = tmp_path / "example"
    _write_tsv(
        corpus / "harmonies" / "piece.harmonies.tsv",
        [{"mc": "1", "mc_onset": "0", "quarterbeats": "0", "label": "I"}],
    )
    _write_tsv(
        corpus / "notes" / "piece.notes.tsv",
        [
            {
                "quarterbeats": "0",
                "duration_qb": "1",
                "tpc": "1",
                "staff": "1",
                "voice": "1",
                "name": "G",
                "octave": "4",
                "tied": "",
            }
        ],
    )
    _write_tsv(
        corpus / "metadata.tsv",
        [
            {
                "piece": "piece",
                "pdf": "https://imslp.org/wiki/Special:ReverseLookup/5790",
            }
        ],
    )
    (corpus / "MS3").mkdir()
    (corpus / "MS3" / "piece.mscx").touch()
    (corpus / "pdf").mkdir()
    expected_pdf = corpus / "pdf" / "IMSLP05790-edition.pdf"
    expected_pdf.touch()
    (corpus / "pdf" / "IMSLP99999-unrelated.pdf").touch()

    result = build_manifest(
        [
            {
                "adjudication": "needs_source_score_review",
                "source_location": "example/harmonies/piece.harmonies.tsv:mc=1;mn=1;onset=0",
                "source_label": "I",
                "score_timing_class": "sounding_at_harmony_start",
                "score_tone_first_attack_offset_qb": "",
                "score_tpc": "1",
                "published_tpc": "8",
                "token_id": "token-1",
                "work_id": "work-1",
                "direction": "published_sharp_score_natural",
            }
        ],
        tmp_path,
    )

    assert result["rows"][0]["source_pdf_candidates"] == [str(expected_pdf)]
