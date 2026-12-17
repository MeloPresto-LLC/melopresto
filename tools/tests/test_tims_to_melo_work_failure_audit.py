# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Tests for the work-level MeloPresto chord-description audit."""

from tools.tims_to_melo.work_failure_audit import (
    classify_failure,
    field_analysis_failure_overrides,
    is_non_chord_annotation,
    render_all_but_one_report,
    summarize_works,
)


def record(**overrides):
    base = {
        "work_id": "work:1",
        "token_id": "analysis:row:0",
        "normalizer_result": "Named",
        "ambiguity_dimension": None,
        "source_function_label": "I",
        "alternatives": [],
        "tonal_event_decision_status": "not_applicable",
    }
    return base | overrides


def test_phrase_and_cadence_rows_are_not_chords():
    failed = {"normalizer_result": "InsufficientInterpretation", "ambiguity_dimension": "chord_membership"}
    assert is_non_chord_annotation(record(source_function_label="{", **failed))
    assert is_non_chord_annotation(record(source_function_label="|PAC}", **failed))
    assert is_non_chord_annotation(record(source_function_label="@none", **failed))
    assert is_non_chord_annotation(record(source_function_label="\\\\", **failed))
    assert not is_non_chord_annotation(record(source_function_label="{V7", **failed))


def test_note_list_cannot_be_classified_as_a_failure():
    import pytest
    with pytest.raises(ValueError, match="not a naming failure"):
        classify_failure(record(normalizer_result="DocumentedUnknown", ambiguity_dimension="shape_root"))


def test_failure_classes_separate_converter_state_source_and_grammar_questions():
    assert classify_failure(record(normalizer_result="InsufficientInterpretation", ambiguity_dimension="shape_root")) == "adapter_function_mapping_missing"
    assert classify_failure(record(normalizer_result="InsufficientInterpretation", ambiguity_dimension="chord_membership")) == "source_chord_structure_unavailable"
    assert classify_failure(record(normalizer_result="Unparseable", alternatives=[{"status": "source_inconsistent"}])) == "root_omission_policy_required"
    assert classify_failure(record(normalizer_result="Unparseable", ambiguity_dimension="note_field", tonal_event_decision_status="unresolved")) == "tonal_event_unresolved"
    assert classify_failure(record(normalizer_result="Unparseable", ambiguity_dimension="note_field", tonal_event_decision_status="source_established", tonal_context_nature="tonicization_supported_by_return")) == "tonal_event_evidence_reaudit_required"
    assert classify_failure(record(normalizer_result="Unparseable", ambiguity_dimension="note_field", tonal_event_decision_status="source_established", tonal_context_nature="persistent_region")) == "adapter_tonal_event_construction_missing"
    assert classify_failure(record(normalizer_result="Unparseable", ambiguity_dimension="note_field")) == "scale_or_unnotated_tonal_event_review"
    assert classify_failure(record(normalizer_result="Unparseable", normalizer_detail="no-legal-name: example")) == "potential_melo_no_legal_name"
    assert classify_failure(record(normalizer_result="Unparseable", normalizer_detail="stated-shape-root-mismatch: example")) == "published_function_shape_mismatch"
    assert classify_failure(record(normalizer_result="Unparseable")) == "potential_melo_grammar_gap"


def test_summary_excludes_non_chords_and_uses_source_row_order_for_first_failure():
    rows = [
        record(token_id="analysis:row:4", normalizer_result="Unparseable"),
        record(token_id="analysis:row:1", normalizer_result="InsufficientInterpretation", ambiguity_dimension="shape_root"),
        record(token_id="analysis:row:0", normalizer_result="InsufficientInterpretation", ambiguity_dimension="chord_membership", source_function_label="{"),
        record(work_id="work:2", token_id="analysis:row:0"),
    ]
    summary = summarize_works(rows)
    assert summary["work_count"] == 2
    assert summary["excluded_non_chord_annotation_count"] == 1
    assert summary["completely_named_work_count"] == 1
    assert summary["harmonic_identity_complete_work_count"] == 1
    assert summary["incompletely_named_work_count"] == 1
    assert summary["first_failure_class_counts"] == {"adapter_function_mapping_missing": 1}
    failed_work = next(work for work in summary["works"] if work["work_id"] == "work:1")
    assert failed_work["first_failure_token_id"] == "analysis:row:1"
    assert failed_work["all_failure_class_counts"] == {
        "adapter_function_mapping_missing": 1,
        "potential_melo_grammar_gap": 1,
    }


def test_harmonic_identity_success_can_promote_a_strict_surface_failure():
    failed = record(
        normalizer_result="Unparseable",
        alternatives=[{"status": "source_inconsistent"}],
    )
    summary = summarize_works([failed], {"analysis:row:0"})
    assert summary["completely_named_work_count"] == 0
    assert summary["harmonic_identity_complete_work_count"] == 1
    assert summary["works_promoted_by_identity_surface_separation"] == 1


def test_field_analysis_overrides_preserve_the_three_distinct_failure_causes():
    payload = {
        "details": [
            {
                "token_id": "remote",
                "score_spelling_status": "score_confirmed_remote",
                "tonal_event_reaudit": {"status": "return_confirmed_tonicization"},
            },
            {
                "token_id": "enharmonic",
                "score_spelling_status": "score_confirmed_near_enharmonic",
            },
            {
                "token_id": "absent",
                "score_spelling_status": "expanded_tone_absent",
                "absent_tone_diagnosis": "span_alignment_candidate",
            },
        ]
    }
    assert field_analysis_failure_overrides(payload) == {
        "remote": "deferred_note_field_boundary",
        "enharmonic": "published_analysis_score_enharmonic_disagreement",
        "absent": "harmony_score_alignment_review",
    }


def test_all_but_one_report_uses_metadata_and_excludes_other_work_states():
    failed = record(
        work_id="dcml:sample:piece1",
        normalizer_result="InsufficientInterpretation",
        ambiguity_dimension="shape_root",
        source_function_label="Ger6",
        source_location="sample/harmonies/piece1.harmonies.tsv:mc=4;mn=4;onset=0",
    )
    summary = summarize_works([failed, record(work_id="dcml:sample:piece2")])
    report = render_all_but_one_report(
        summary,
        [
            {
                "corpus": "sample",
                "piece": "piece1",
                "composer": "Composer",
                "workTitle": "<b>Work</b>",
            }
        ],
    )
    assert "- Works: 1" in report
    assert "| Composer | Work |" in report
    assert "| Composer | Work | sample/piece1 | 0/1 | `Ger6` | Adapter function mapping missing |" in report
    assert "piece2" not in report


def test_command_counts_note_list_identity_when_exact_surface_is_unresolved(tmp_path, monkeypatch):
    import json
    from tools.tims_to_melo import work_failure_audit as module
    from tools.tims_to_melo.stream_rows import write
    chords, detail, output = (tmp_path / name for name in ['chords.json', 'surface.json', 'summary.json'])
    write(chords, [record(corpus_id='distant-listening-corpus', normalizer_result='Unparseable')])
    detail.write_text(json.dumps({'details': [{'token_id': 'analysis:row:0', 'identity_result': 'DocumentedUnknown'}]}))
    monkeypatch.setattr('sys.argv', ['audit', str(chords), str(output), '--harmonic-surface-detail', str(detail)])
    module.main()
    assert json.loads(output.read_text())['harmonic_identity_complete_work_count'] == 1
