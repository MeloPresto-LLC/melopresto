# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Naming-rule adoption through source, evidence and persistence consumers."""
from dataclasses import asdict
from types import SimpleNamespace

from tools.chord_normalizer.normalize import ChordInput, normalize
from tools.tims_to_melo.canonical_records import canonical_structure_fields
from tools.tims_to_melo.dcml import interpret_harmony_row
from tools.tims_to_melo.naming_pipeline import functional_name_on_the_extended_field
from tools.tims_to_melo.rock import interpret_expanded


def row():
    return dict(globalkey='C', localkey='I', numeral='bVII', chord_tones='-2,2,-1',
                root='-2', bass_note='-2', chord_type='M', form='', figbass='', label='bVII')


def test_published_degree_only_claim_uses_the_same_kernel_rule_as_rock():
    dcml = interpret_harmony_row(row())
    rock = interpret_expanded('[C] I | bVII | IV |')[1].interpretation
    assert dcml.shape_root is None
    assert dcml.normalizer_result['name'] == rock.normalizer_result['name'] == '?@TeReFa'
    assert dcml.function_status == rock.function_status == 'shape_root_not_established'


def test_published_harmony_carries_next_chord_context_across_source_transposition():
    # bVII followed by bIII, a fifth below, takes So by the next-chord rule.
    for key in ['C', 'G']:
        source = row() | {'globalkey': key}
        offset = 0 if key == 'C' else 1
        result = interpret_harmony_row(source, next_application_base_ngen=-3 + offset,
                                      next_bass_ngen=-3 + offset)
        assert result.normalizer_result['name'] == 'Te:So5'
        assert result.normalizer_result['shape_root_from'] == 'next-chord'
        assert result.native_input['next_bass_ngen'] == -5
        assert result.transposition_equivalent


def test_extended_result_keeps_the_inferred_root_and_its_source():
    chord = ChordInput([8, 12, 9], 'Do-mode', bass_ngen=8)
    interpretation = SimpleNamespace(native_input=asdict(chord), shape_root=None, naming_field='extended')
    result = functional_name_on_the_extended_field(interpretation)
    direct = normalize(chord)
    assert result['analytical_root'] == direct.analytical_root == 'Li'
    assert result['analytical_root_from'] == 'stack-of-thirds'
    interpretation.normalizer_result = result
    assert canonical_structure_fields(interpretation)['analytical_root_ngen'] == 8


def test_rock_supplies_bass_of_next_non_repeated_chord():
    rows = interpret_expanded('[C] I | II | II | V6 |')
    assert rows[1].interpretation.native_input['next_bass_ngen'] == 3
    assert rows[2].interpretation.native_input['next_bass_ngen'] == 3


def test_ready_package_accepts_an_exact_note_list(tmp_path):
    from tools.tests.test_melo_ready_complete import complete_package, write
    from tools.musicxml_to_melo.ready_validate import validate_package
    doc = complete_package(tmp_path)
    chord = doc['harmonies'][0]
    chord.update(root=dict(step='B', alter=-1, octave=4), bass=dict(step='B', alter=-1, octave=4),
                 members=[dict(step=s, alter=a, octave=4) for s, a in [('B', -1), ('D', 0), ('F', 0)]],
                 function=None)
    write(tmp_path, doc)
    result = validate_package(tmp_path)
    assert result.names[0]['name'] == '?@TeReFa'
    assert result.names[0]['evidence']['naming']['result']['kind'] == 'DocumentedUnknown'


def test_rootless_ready_package_preserves_kernel_root(tmp_path):
    from tools.tests.test_melo_ready_complete import complete_package, write
    from tools.musicxml_to_melo.ready_validate import validate_package
    doc = complete_package(tmp_path)
    doc['harmonies'][0].update(root=None, function=None)
    write(tmp_path, doc)
    result = validate_package(tmp_path).names[0]
    assert result['name'] == 'Do5'
    assert result['evidence']['naming']['result']['analytical_root_from'] == 'stack-of-thirds'


def test_ready_context_uses_kernel_reference_projection(tmp_path):
    from tools.tests.test_melo_ready_complete import held_note_package, write
    from tools.musicxml_to_melo.ready_validate import validate_package
    doc = held_note_package(tmp_path)
    first, second = doc['harmonies']
    first.update(root=None, function=None)
    second.update(root=dict(step='G', alter=0, octave=4), bass=dict(step='G', alter=0, octave=4),
                  members=[dict(step=s, alter=0, octave=4) for s in ('G', 'B', 'D')], function=None)
    write(tmp_path, doc)
    names = validate_package(tmp_path).names
    first_input = names[0]['evidence']['naming']['native_input']
    second_input = names[1]['evidence']['naming']['native_input']
    assert first_input['next_bass_ngen'] == second_input['bass_ngen'] - 1
    assert first_input['next_application_base_ngen'] == second_input['analytical_root_ngen'] - 1


def test_note_list_is_named_in_work_completeness():
    from tools.tests.test_tims_to_melo_work_failure_audit import record
    from tools.tims_to_melo.work_failure_audit import summarize_works
    summary = summarize_works([record(normalizer_result='DocumentedUnknown', canonical_melo_name='?@TeReFa')])
    assert summary['completely_named_work_count'] == 1
    assert summary['functional_name_count'] == 0
    assert summary['note_list_name_count'] == 1


def test_note_list_is_separate_from_missing_names_in_metrics():
    from tools.tims_to_melo.compression_metrics import _raw_metrics
    rows = [dict(work_id='one', region_id='r', corpus_id='rock-corpus', mode='Do-mode', folds=0,
                 linear_status='unknown', normalizer_result=kind, analytical_root_ngen=-2, bass_ngen=-2,
                 member_ngens=[-2, 2, -1], canonical_melo_name=name, canonical_melo_identity=name,
                 source_function_label='I') for kind, name in [('Named', 'Do5'), ('DocumentedUnknown', '?@TeReFa')]]
    metrics, _ = _raw_metrics(rows, {'r': {'source_tims_key_claim': 'C'}})
    assert metrics['named_count'] == 2
    assert metrics['functional_name_count'] == 1
    assert metrics['note_list_name_count'] == 1
    assert metrics['unnameable_fraction_U'] == 0


def test_naming_program_refuses_a_different_source_identity(monkeypatch):
    from tools.chord_normalizer import kernel
    monkeypatch.setattr(kernel, 'source_sha256', lambda: '0' * 64)
    import pytest
    with pytest.raises(kernel.KernelUnavailable, match='does not match current source'):
        kernel._Connection().ask({'request': 'tables'})


def test_score_process_uses_available_macos_platform_and_honors_override(monkeypatch):
    from tools.musicxml_to_melo import native_source
    monkeypatch.setattr(native_source.sys, 'platform', 'darwin')
    monkeypatch.delenv('QT_QPA_PLATFORM', raising=False)
    assert native_source.score_process_environment()['QT_QPA_PLATFORM'] == 'cocoa'
    monkeypatch.setenv('QT_QPA_PLATFORM', 'offscreen')
    assert native_source.score_process_environment()['QT_QPA_PLATFORM'] == 'offscreen'


def test_evidence_audit_detects_stale_result_metadata():
    from copy import deepcopy
    from fractions import Fraction
    from tools.tims_to_melo.chord_evidence import AnalysisSpan, process_evidence
    from tools.tims_to_melo.evidence_audit import audit
    proof = process_evidence(AnalysisSpan('one', Fraction(0), Fraction(1),
        ChordInput([-4, 0, -3], 'Do-mode', bass_ngen=-4), {'label': 'bVII'}), None)
    row = dict(corpus_id='test', token_id='one', chord_evidence=proof)
    assert audit([row])['counts']['validated_named_events'] == 1
    stale = deepcopy(row)
    stale['chord_evidence']['analysis']['result'].pop('analytical_root_from')
    assert len(audit([stale])['failures']) == 1


def test_performed_evidence_rejects_stale_rule_metadata():
    from fractions import Fraction
    from tools.tims_to_melo.chord_evidence import AnalysisSpan, ObservedNote, process_evidence, validate_evidence
    import pytest
    proof = process_evidence(AnalysisSpan('one', Fraction(0), Fraction(1),
        ChordInput([-2, 2, -1], 'Do-mode', bass_ngen=-2), {'label': 'I'}),
        [ObservedNote(str(n), Fraction(0), Fraction(1), n, 0, height)
         for n, height in [(-2, 100), (2, 125), (-1, 150)]])
    evidence = proof['performed'][0]['evidence']
    evidence['naming']['result'].pop('analytical_root_from')
    with pytest.raises(ValueError, match='result'):
        validate_evidence(evidence)
