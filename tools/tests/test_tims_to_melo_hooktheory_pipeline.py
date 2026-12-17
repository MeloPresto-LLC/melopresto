# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Canonical conversion tests for the licensed HookTheory release."""

from __future__ import annotations

import gzip
import json
from pathlib import Path

from tools.tims_to_melo.convert_hooktheory import convert


def _empty_authority(root: Path) -> None:
    data = root / "data"
    data.mkdir(parents=True)
    for name in ("works.json", "regions.json", "chord-tokens.json"):
        (data / name).write_text(
            '{"rows":[],"schema_version":"melo-tims-to-melo/v1"}\n',
            encoding="utf-8",
        )


def test_conversion_preserves_excerpt_identity_and_evidence_boundaries(
    tmp_path: Path,
) -> None:
    source = tmp_path / "Hooktheory.json.gz"
    payload = {
        "excerpt-1": {
            "tags": ["HARMONY", "AUDIO_AVAILABLE"],
            "split": "TRAIN",
            "hooktheory": {
                "id": "excerpt-1",
                "artist": "fixture-artist",
                "song": "fixture-song",
                "annotators": ["Fixture"],
                "urls": {"clip": "https://example.invalid/excerpt-1"},
            },
            "youtube": {"id": "fixture-video", "url": "https://example.invalid/video"},
            "alignment": {},
            "annotations": {
                "num_beats": 4,
                "meters": [{"beat": 0, "beats_per_bar": 4, "beat_unit": 4}],
                "keys": [
                    {
                        "beat": 0,
                        "tonic_pitch_class": 0,
                        "scale_degree_intervals": [2, 2, 1, 2, 2, 2],
                    }
                ],
                "melody": [],
                "harmony": [
                    {
                        "onset": 0,
                        "offset": 4,
                        "root_pitch_class": 0,
                        "root_position_intervals": [4, 3],
                        "inversion": 0,
                    }
                ],
            },
        }
    }
    with gzip.open(source, "wt", encoding="utf-8") as handle:
        json.dump(payload, handle)
    authority = tmp_path / "authority"
    _empty_authority(authority)

    summary = convert(source, authority)

    assert summary["excerpt_count"] == 1
    assert summary["chord_token_count"] == 1
    row = json.loads(
        (authority / "data" / "chord-tokens.json").read_text(encoding="utf-8")
    )["rows"][0]
    assert row["normalizer_result"] == "Named"
    assert row["source_location"] == "hooktheory:excerpt-1:harmony=0"
    assert row["evidence_status"]["membership"] == (
        "annotator_encoded_harmony_not_performed_surface"
    )
    assert row["evidence_status"]["spelling"] == "inferred_from_pitch_class"
    works = json.loads(
        (authority / "data" / "works.json").read_text(encoding="utf-8")
    )["rows"]
    assert "youtube:fixture-video" in works[0]["analyses"][0]["citation"]
    assert row["source_chord_symbol"] == "HTPC:0|4,3|0"


def test_unsupported_scale_survives_as_an_explicit_unnamed_region(tmp_path):
    from tools import check_tims_to_melo_data as gate
    source = tmp_path / 'source.json.gz'
    payload = {'e': {'tags': ['HARMONY'], 'hooktheory': {'artist': 'fixture', 'song': 'fixture'},
                     'annotations': {'num_beats': 4, 'keys': [{'beat': 0, 'tonic_pitch_class': 0,
                                      'scale_degree_intervals': [1, 3, 1, 2, 1, 2]}],
                                     'harmony': [{'onset': 0, 'offset': 4, 'root_pitch_class': 0,
                                                  'root_position_intervals': [4, 3], 'inversion': 0}]}}}
    with gzip.open(source, 'wt') as handle:
        json.dump(payload, handle)
    root = tmp_path / 'authority'
    _empty_authority(root)
    convert(source, root)
    def rows(name):
        return json.loads((root / 'data' / name).read_text())['rows']
    errors = []
    corpora = {'hooktheory-sheetsage'}
    works, analyses = gate.validate_works(rows('works.json'), corpora, errors)
    regions = rows('regions.json')
    assert regions[0]['mode'] is None and regions[0]['status'] == 'unknown'
    ids = gate.validate_regions(regions, works, analyses, corpora, errors)
    chords = rows('chord-tokens.json')
    assert chords[0]['normalizer_result'] == 'Unparseable'
    gate.validate_chords(chords, works, analyses, ids, corpora, errors)
    assert errors == []
    regions[0]['status'] = 'inferred'
    gate.validate_regions(regions, works, analyses, corpora, errors)
    assert any('.mode' in error for error in errors)
    errors.clear()
    chords[0]['normalizer_result'] = 'Named'
    gate.validate_chords(chords, works, analyses, ids, corpora, errors)
    assert any('.mode' in error for error in errors)
