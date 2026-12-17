# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Regression locks for the registered RockCorpus reconversion measurements."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tools.tims_to_melo.convert_rock import convert
from tools.tims_to_melo.rock_reconversion import (
    align_timed_labels,
    canonical_partition_digest,
    deterministic_work_sample,
    result_transition_matrix,
)


def empty_authority(root: Path) -> None:
    data = root / "data"
    data.mkdir(parents=True)
    for name in ("works.json", "regions.json", "chord-tokens.json"):
        (data / name).write_text(
            '{"rows":[],"schema_version":"melo-tims-to-melo/v1"}\n',
            encoding="utf-8",
        )


def test_rock_summary_registers_name_digest_routes_and_function_statuses(
    tmp_path: Path,
) -> None:
    source = tmp_path / "source"
    source.mkdir()
    (source / "fixture_dt.txt").write_text("[C] I | V7/V |", encoding="utf-8")
    (source / "fixture_tdc.txt").write_text("[C] I | V7/V |", encoding="utf-8")
    authority = tmp_path / "authority"
    empty_authority(authority)

    summary = convert(source, authority)

    assert len(summary["canonical_name_digest"]) == 64
    assert summary["counts"]["final_route:as_written"] == 4
    assert summary["counts"]["function_status:deterministically_derived"] == 2
    assert summary["counts"]["function_status:source_stated_applied_function"] == 2
    rows = json.loads(
        (authority / "data" / "chord-tokens.json").read_text(encoding="utf-8")
    )["rows"]
    assert all("application_base_ngen" in row for row in rows)


def test_deterministic_work_sample_is_stable_and_sorted() -> None:
    works = [f"rock:work-{index:03d}" for index in range(200)]
    first = deterministic_work_sample(works, seed=20260812, sample_size=24)
    second = deterministic_work_sample(reversed(works), seed=20260812, sample_size=24)
    assert first == second
    assert first == sorted(first)
    assert len(first) == 24


def test_timed_labels_align_as_an_ordered_expanded_subsequence() -> None:
    assert align_timed_labels(["I", "vi42", "IV", "V"], ["I", "IV", "V"]) == [0, 2, 3]


def test_timed_label_mismatch_is_refused() -> None:
    with pytest.raises(ValueError, match="not an ordered subsequence"):
        align_timed_labels(["I", "IV"], ["I", "V"])


def test_result_transition_matrix_requires_identical_token_sets() -> None:
    old = [{"token_id": "a", "normalizer_result": "Named"}]
    new = [{"token_id": "b", "normalizer_result": "Named"}]
    with pytest.raises(ValueError, match="token-ID sets differ"):
        result_transition_matrix(old, new)


def test_result_transition_matrix_and_partition_digest_are_order_independent() -> None:
    old = [
        {"token_id": "b", "normalizer_result": "Unparseable"},
        {"token_id": "a", "normalizer_result": "Named"},
    ]
    new = [
        {"token_id": "a", "normalizer_result": "Named"},
        {"token_id": "b", "normalizer_result": "Named"},
    ]
    assert result_transition_matrix(old, new) == {
        "Named->Named": 1,
        "Unparseable->Named": 1,
    }
    assert canonical_partition_digest(old) == canonical_partition_digest(list(reversed(old)))
