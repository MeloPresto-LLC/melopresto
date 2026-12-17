# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""The converter is a CLI that turns an ms3/DCML corpus into named chords.

Asked on 2026-08-08: do we have a command-line tool that names every chord in
the input corpus? The pipeline named them, but the command could not be pointed
at a corpus and asked for names — it updated an authority partition in place and
failed on a directory that did not already contain one. A tool that can only
refresh what it has already produced is not a tool you can hand someone.

`_replace_corpus_rows` replaces this corpus's rows and retains every other
corpus's, which is why it read the file first. Where there is no file, there is
nothing to retain, and the honest answer is an empty payload rather than an
error.
"""

from __future__ import annotations

import json

from tools.tims_to_melo.canonical_records import _replace_corpus_rows
from tools.tims_to_melo.convert_dcml import CORPUS_ID

SCHEMA = "melo-tims-to-melo/v1"


def test_a_missing_partition_file_is_created(tmp_path) -> None:
    path = tmp_path / "data" / "chord-tokens.json"
    _replace_corpus_rows(path, [{"token_id": "t:1", "corpus_id": CORPUS_ID}])
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == SCHEMA
    assert [row["token_id"] for row in payload["rows"]] == ["t:1"]


def test_a_created_file_carries_its_licence(tmp_path) -> None:
    """The repository's REUSE lint requires one, and CHECK-002 enforces it."""
    path = tmp_path / "data" / "regions.json"
    _replace_corpus_rows(path, [{"region_id": "r:1", "corpus_id": CORPUS_ID}])
    licence = path.with_suffix(".json.license")
    assert licence.is_file()
    assert "Apache-2.0" in licence.read_text(encoding="utf-8")


def test_an_existing_partition_still_retains_other_corpora(tmp_path) -> None:
    """The reason the file was read in the first place must survive."""
    path = tmp_path / "data" / "works.json"
    path.parent.mkdir(parents=True)
    path.write_text(
        json.dumps(
            {
                "schema_version": SCHEMA,
                "rows": [
                    {"work_id": "w:rock", "corpus_id": "rock-corpus"},
                    {"work_id": "w:old", "corpus_id": CORPUS_ID},
                ],
            }
        ),
        encoding="utf-8",
    )
    _replace_corpus_rows(path, [{"work_id": "w:new", "corpus_id": CORPUS_ID}])
    rows = json.loads(path.read_text(encoding="utf-8"))["rows"]
    ids = {row["work_id"] for row in rows}
    assert ids == {"w:rock", "w:new"}, "the other corpus must be retained, the old one replaced"
