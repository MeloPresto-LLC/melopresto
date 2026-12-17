# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Red-first tests: per-chord data-chain verification.

Owner directive of 2026-08-05: every residual unnamed chord's data chain —
staff notes, analyst label, machine expansion, adapter frame — is verified
link by link, so subsequent decisions rest on verified or corrected data.
"""

from __future__ import annotations

from tools.tims_to_melo.data_chain_audit import member_verdicts, chain_verdict


def test_member_verdicts_classify_each_expansion_member() -> None:
    # expansion E#(11), G#(8), B#(12); span holds E(4), G#(8), B(5)
    verdicts = member_verdicts([11, 8, 12], in_span={4, 8, 5}, nearby={4, 8, 5, 6})
    assert verdicts == {
        11: "pc_absent_semitone_neighbor_present",  # E# absent; E (pc 4 vs 5) sounds
        8: "exact",
        12: "pc_absent_semitone_neighbor_present",  # B# absent; B sounds
    }


def test_enharmonic_and_nearby_and_absent() -> None:
    # expansion Ab(-4); span holds G#(8): same pc, different spelling
    assert member_verdicts([-4], in_span={8}, nearby={8}) == {-4: "enharmonic"}
    # expansion D(2); span empty, but D sounds within one quarterbeat
    assert member_verdicts([2], in_span=set(), nearby={2}) == {2: "nearby_only"}
    # expansion F#(6); neither span nor neighborhood holds its pitch class
    assert member_verdicts([6], in_span={0}, nearby={0}) == {6: "pc_absent"}


def test_chain_verdict_summarizes_the_worst_link() -> None:
    assert chain_verdict({1: "exact", 2: "exact"}) == "verified_exact"
    assert chain_verdict({1: "exact", 2: "enharmonic"}) == "enharmonic_divergence"
    assert chain_verdict({1: "exact", 2: "nearby_only"}) == "member_outside_span"
    assert chain_verdict({1: "exact", 2: "pc_absent_semitone_neighbor_present"}) == (
        "expansion_contradicts_score"
    )
    assert chain_verdict({1: "pc_absent"}) == "expansion_contradicts_score"
    assert chain_verdict({}) == "score_silent"


def test_note_list_is_not_an_unnamed_data_chain(tmp_path):
    import json
    from tools.tims_to_melo.data_chain_audit import audit
    data = tmp_path / 'data'
    data.mkdir()
    (data / 'chord-tokens.json').write_text(json.dumps(dict(schema_version='melo-tims-to-melo/v1', rows=[
        dict(corpus_id='distant-listening-corpus', work_id='dcml:unused:unused',
             token_id='unused', source_function_label='bVII', normalizer_result='DocumentedUnknown')
    ])))
    summary, details = audit(tmp_path, tmp_path)
    assert summary['token_count'] == 0 and details == []
