# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Jazz Treebank traversal of the shared naming cascade."""

from dataclasses import replace
import json
from pathlib import Path

from tools.tims_to_melo.convert_jht import _name_analysis, convert
from tools.tims_to_melo.jht import interpret_symbol
from tools.tims_to_melo.naming_pipeline import (
    ROUTE_DOCUMENTED_UNKNOWN,
    ROUTE_EXTENDED_FIELD,
)


def test_jazz_uses_native_values_and_traverses_evidence_free_gates() -> None:
    row = interpret_symbol("C", "C")
    assert row.interpretation is not None
    assert row.reinterpret is not None
    refused = replace(
        row,
        interpretation=replace(
            row.interpretation,
            normalizer_result={"kind": "Unparseable", "detail": "synthetic refusal"},
        ),
    )
    _, outcomes = _name_analysis([refused], ["jht:test:0"])
    assert ROUTE_EXTENDED_FIELD in outcomes[0].attempted_routes
    assert ROUTE_DOCUMENTED_UNKNOWN in outcomes[0].attempted_routes
    source = Path("tools/tims_to_melo/jht.py").read_text(encoding="utf-8")
    assert "tims_to_melo.dcml" not in source
    assert "tims_to_melo.rock" not in source
    assert '"chord_tones"' not in source
    assert '"bass_note"' not in source


def test_jazz_summary_and_rows_register_native_pipeline_evidence(
    tmp_path: Path,
) -> None:
    source = tmp_path / "treebank.json"
    source.write_text(
        json.dumps(
            [
                {
                    "title": "fixture",
                    "key": "C",
                    "trees": [
                        {
                            "complete_constituent_tree": {
                                "label": "fixture",
                                "children": [
                                    {"label": "C", "children": []},
                                    {"label": "Cadd9", "children": []},
                                ],
                            }
                        }
                    ],
                }
            ]
        ),
        encoding="utf-8",
    )
    authority = tmp_path / "authority"
    data = authority / "data"
    data.mkdir(parents=True)
    for name in ("works.json", "regions.json", "chord-tokens.json"):
        (data / name).write_text(
            '{"rows":[],"schema_version":"melo-tims-to-melo/v1"}\n',
            encoding="utf-8",
        )

    summary = convert(source, authority)

    assert len(summary["canonical_name_digest"]) == 64
    assert summary["counts"]["final_route:as_written"] == 1
    assert summary["counts"]["function_status:inferred_from_absolute_symbol_and_tonic"] == 1
    rows = json.loads(
        (data / "chord-tokens.json").read_text(encoding="utf-8")
    )["rows"]
    assert [row["normalizer_result"] for row in rows] == ["Named", "Unparseable"]
    assert all("application_base_ngen" in row for row in rows)
    assert rows[0]["application_base_ngen"] == rows[0]["analytical_root_ngen"]
    assert rows[1]["application_base_ngen"] is None
