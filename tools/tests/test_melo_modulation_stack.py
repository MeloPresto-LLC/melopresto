# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""History mechanics use opaque Kernel-derived identities, not pitch arithmetic."""

from fractions import Fraction
from dataclasses import replace

import pytest

from tools.musicxml_to_melo.modulation_stack import (
    Candidate, Context, Decision, ModulationHistory, StaleDecisionError,
)


def context(name, mode='major'):
    return Context(name + ':' + mode, name, 'white', mode)


def decision(candidate, source, *, adopt=True, revision=1, dependencies=()):
    return Decision(candidate.id, revision, source.id, candidate.context.id, candidate.at,
                    adopt, 'fixture-policy-v1', 'explicit synthetic selection', dependencies)


def test_arbitrary_depth_intermediate_return_and_nonreturning_end():
    states = [context(s) for s in 'ABCDEFG']
    history = ModulationHistory(states[0], complete_work=True)
    for i, state in enumerate(states[1:], 1):
        history.add_candidate(Candidate(str(i), Fraction(i), state, ('source',)))
    history.add_candidate(Candidate('return', Fraction(7), states[2], ('source',)))
    stack = history.candidate_stack()
    assert max(e['depth'] for e in stack['events']) == 7
    assert stack['events'][-1]['operation'] == 'return'
    assert stack['events'][-1]['popped_frames'] == ['frame:6', 'frame:5', 'frame:4', 'frame:3']
    assert stack['open_frames'] == ['frame:1', 'frame:2']
    assert stack['events'][-1]['context_id'] == states[2].id
    assert history.decisions == {}  # A return never supplies an operational judgment.


def test_relative_mode_change_does_not_push_a_reference_excursion():
    opening = context('same-reference', 'minor')
    destination = context('same-reference', 'major')
    history = ModulationHistory(opening, complete_work=True)
    candidate = Candidate('mode', Fraction(2), destination, ('analyst',))
    history.add_candidate(candidate)
    history.select(decision(candidate, opening))
    stack = history.candidate_stack()
    assert stack['events'][0]['operation'] == 'mode-change'
    assert stack['open_frames'] == []
    assert history.selected_timeline()[-1]['context_id'] == destination.id


def test_excerpt_does_not_invent_the_home_of_the_complete_work():
    history = ModulationHistory(context('excerpt-start'), complete_work=False)
    history.add_candidate(Candidate('departure', Fraction(1), context('elsewhere'), ('analyst',)))
    assert history.candidate_stack()['home_context_id'] is None
    assert history.candidate_stack()['opening_context_id'] == 'excerpt-start:major'


def test_complete_work_does_not_make_an_uncertain_opening_the_home():
    opening = context('uncertain-opening')
    assert ModulationHistory(opening, complete_work=True).candidate_stack()['home_context_id'] is None
    home = context('explicit-home')
    stack = ModulationHistory(opening, complete_work=True, home_context=home).candidate_stack()
    assert stack['opening_context_id'] == opening.id
    assert stack['home_context_id'] == home.id


def test_bach207_shaped_endpoint_mismatch_is_rejected():
    home, ambiguous, confirmed = (context(s) for s in ('opening', 'ambiguous', 'confirmed'))
    history = ModulationHistory(home, complete_work=True)
    a = Candidate('a', Fraction(5, 4), ambiguous, ('analyst',))
    b = Candidate('b', Fraction(4), confirmed, ('analyst',))
    for c in (a, b):
        history.add_candidate(c)
    history.select(decision(a, home, adopt=False))
    history.select(decision(b, ambiguous))
    with pytest.raises(StaleDecisionError, match='evaluated source'):
        history.selected_timeline()
    history.select(decision(b, home, revision=2, dependencies=(('a', 1),)))
    assert [e['context_id'] for e in history.selected_timeline()] == [home.id, confirmed.id]


def test_retrospective_revision_invalidates_all_downstream_approvals():
    home, a_state, b_state, c_state = (context(s) for s in 'HABC')
    history = ModulationHistory(home, complete_work=True)
    candidates = [Candidate(n, Fraction(i), s, ('analyst',)) for i, (n, s) in enumerate((('a', a_state), ('b', b_state), ('c', c_state)), 1)]
    for c in candidates:
        history.add_candidate(c)
    history.select(decision(candidates[0], home, adopt=False))
    history.select(decision(candidates[1], home, dependencies=(('a', 1),)))
    history.select(decision(candidates[2], b_state, dependencies=(('b', 1),)))
    assert len(history.selected_timeline()) == 3
    history.select(decision(candidates[0], home, revision=2))
    assert history.invalidated == {'b', 'c'}
    with pytest.raises(StaleDecisionError, match='invalidated'):
        history.selected_timeline()
    history.select(decision(candidates[1], a_state, revision=2, dependencies=(('a', 2),)))
    history.select(decision(candidates[2], b_state, revision=2, dependencies=(('b', 2),)))
    assert len(history.selected_timeline()) == 4
    assert len(history.decision_history) == 6
    assert history.decision_history[0].adopt is False


def test_unselected_ambiguous_candidate_cannot_escape_into_final_output():
    history = ModulationHistory(context('home'), complete_work=True)
    history.add_candidate(Candidate('a', Fraction(1), context('candidate'), ('analyst',)))
    with pytest.raises(StaleDecisionError, match='missing operational'):
        history.selected_timeline()


def test_context_identity_and_event_time_cannot_silently_change():
    history = ModulationHistory(context('home'), complete_work=True)
    candidate = Candidate('a', Fraction(1), context('candidate'), ('analyst',))
    history.add_candidate(candidate)
    with pytest.raises(ValueError, match='nondecreasing'):
        history.add_candidate(Candidate('b', Fraction(1, 2), context('second'), ('analyst',)))
    with pytest.raises(ValueError, match='identity'):
        history.add_candidate(Candidate('c', Fraction(2), Context('home:major', 'different-reference', 'white', 'major'), ('analyst',)))


def test_nested_candidates_share_source_time_and_revision_invalidates_later_same_time():
    home, outer, inner = (context(s) for s in ('home', 'outer', 'inner'))
    history = ModulationHistory(home, complete_work=True)
    a = Candidate('outer', Fraction(0), outer, ('analyst',))
    b = Candidate('inner', Fraction(0), inner, ('analyst',))
    for candidate in (a, b):
        history.add_candidate(candidate)
    history.select(decision(a, home, adopt=False))
    history.select(decision(b, home, adopt=False, dependencies=(('outer', 1),)))
    assert [e['depth'] for e in history.candidate_stack()['events']] == [2, 3]
    assert len(history.selected_timeline()) == 1
    history.select(decision(a, home, adopt=False, revision=2))
    assert history.invalidated == {'inner'}
    with pytest.raises(StaleDecisionError, match='invalidated'):
        history.selected_timeline()
    history.select(decision(b, home, adopt=False, revision=2, dependencies=(('outer', 2),)))
    assert len(history.selected_timeline()) == 1


def test_same_time_candidates_cannot_emit_two_governing_states():
    home, outer, inner = (context(s) for s in ('home', 'outer', 'inner'))
    history = ModulationHistory(home, complete_work=True)
    a = Candidate('outer', Fraction(1), outer, ('analyst',))
    b = Candidate('inner', Fraction(1), inner, ('analyst',))
    for candidate in (a, b):
        history.add_candidate(candidate)
    history.select(decision(a, home))
    history.select(decision(b, outer))
    with pytest.raises(StaleDecisionError, match='one governing state'):
        history.selected_timeline()


def test_revision_number_and_dependency_must_match_the_evaluated_record():
    home = context('home')
    history = ModulationHistory(home, complete_work=True)
    candidate = Candidate('a', Fraction(1), context('candidate'), ('analyst',))
    history.add_candidate(candidate)
    history.select(decision(candidate, home))
    with pytest.raises(ValueError, match='revision'):
        history.select(decision(candidate, home, adopt=False))
    b = Candidate('b', Fraction(2), context('b'), ('analyst',))
    history.add_candidate(b)
    with pytest.raises(StaleDecisionError, match='dependency'):
        history.select(decision(b, candidate.context, dependencies=(('a', 2),)))


def test_approval_at_another_time_cannot_authorize_a_candidate():
    opening = context('opening')
    candidate = Candidate('candidate', Fraction(1), context('destination'), ('analyst',))
    history = ModulationHistory(opening, complete_work=True)
    history.add_candidate(candidate)
    with pytest.raises(StaleDecisionError, match='evaluated time'):
        history.select(replace(decision(candidate, opening), at=Fraction(2)))
