# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Tests for the direct La-based-minor analysis."""

from __future__ import annotations

from tools.tims_to_melo.la_based_minor_analysis import (
    core_interval_pattern,
    identity_body,
    is_core,
)


def test_identity_body_removes_placement_but_preserves_shape() -> None:
    assert identity_body("Re:So7") == "So7"
    assert identity_body("La5") == "La5"


def test_core_rejects_tail_but_accepts_transplanted_stack() -> None:
    assert is_core("Re:So7")
    assert is_core("Fi:m3²")
    assert is_core("Ti:m3³")
    assert not is_core("Do5+6")


def test_interval_pattern_collapses_equivalent_shape_labels() -> None:
    assert core_interval_pattern("Do5") == core_interval_pattern("Fa5")
    assert core_interval_pattern("Fi:m3²") == core_interval_pattern("Ti5")
    assert core_interval_pattern("Ti:m3³") == "m3³"
    assert core_interval_pattern("!So7") == core_interval_pattern("So7")
    assert core_interval_pattern("Do5+6") is None


def test_primary_mode_analysis_excludes_crowdsourced_and_note_list_rows(monkeypatch):
    from tools.tims_to_melo import la_based_minor_analysis as module
    monkeypatch.setattr(module, 'BOOTSTRAP_ITERATIONS', 10)
    rows = [dict(corpus_id='rock-corpus', work_id='work', mode=mode, normalizer_result='Named',
                 canonical_melo_identity='Do5', canonical_melo_name='Do5') for mode in module.MODES]
    baseline = module.analyze(rows)
    additions = [row | {'corpus_id': 'hooktheory-sheetsage'} for row in rows]
    additions += [rows[0] | {'normalizer_result': 'DocumentedUnknown', 'canonical_melo_identity': '?@TeReFa', 'canonical_melo_name': '?@TeReFa'}]
    assert module.analyze(rows + additions) == baseline


def test_shape_metrics_read_past_a_distinct_analytical_root():
    from tools.tims_to_melo.compression_metrics import is_apriori
    assert identity_body('So@Do5') == 'Do5'
    assert identity_body('!So@Fa:Re7') == 'Re7'
    assert is_core('So@Do5')
    assert is_apriori('So@Do5')
    assert not is_core('?@TeReFa')
