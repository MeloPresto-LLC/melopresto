# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""The chord-naming tools apply the rule-set; they do not narrate its history.

Owner ruling of 2026-08-08. A chord was parked when the rule-set did not yet
reach it. Once the rule-set reaches it, that parking is a fact about when the
rules grew, not a property of the chord, so the tool must neither act on it nor
report it. Keeping the history is desirable and it is kept — in the reports and
the progress ledger, beside the tool rather than inside it.

These tests are structural on purpose. A rule that lives only in prose decays;
this one is cheap to check mechanically, so it is checked mechanically.
"""

from __future__ import annotations

import pathlib
import re

TOOLS = pathlib.Path(__file__).resolve().parents[1] / "tims_to_melo"
NAMING_TOOLS = ("dispose.py", "naming_pipeline.py")

#: Vocabulary by which a tool would be treating the rule-set's own history as
#: something it acts on or emits.
HISTORY_VOCABULARY = (
    "park",
    "supersession",
    "supersedes",
    "superseded_owner",
    "superseded_standing",
    "sat unnamed",
    "wrong refusals",
    "no longer blocks",
    "predates",
    "predate",
)

#: One compound is deliberately not in that list. A chord's published spelling
#: can be superseded by the score's spelling, which is a fact about that
#: chord's evidence — which of two competing spellings won — and not about the
#: rule-set's history. It is emitted on 5,855 chord tokens and stays.
EVIDENTIAL_SUPERSESSION = "superseded_for_exact_surface_by_score"


def _source(name: str) -> str:
    return (TOOLS / name).read_text(encoding="utf-8")


def test_the_naming_tools_carry_no_rule_history_vocabulary() -> None:
    offenders: list[str] = []
    for name in NAMING_TOOLS:
        lowered = _source(name).lower()
        for word in HISTORY_VOCABULARY:
            if word in lowered:
                offenders.append(f"{name} still says {word!r}")
    assert not offenders, "; ".join(offenders)


def test_no_failing_condition_describes_a_pending_owner_decision() -> None:
    """A chord does not fail because the rule-set was once short of it."""
    from tools.tims_to_melo import dispose

    assert not hasattr(dispose, "PENDING_OWNER_DESIGN_DECISION")
    for condition in dispose.FAILING_CONDITIONS:
        assert "owner" not in condition, condition
        assert "pending" not in condition, condition


def test_no_stage_reports_a_superseded_anything() -> None:
    from tools.tims_to_melo import dispose

    for stage in dispose.PIPELINE:
        blob = f"{stage.name} {stage.ruling}".lower()
        for word in HISTORY_VOCABULARY:
            assert word not in blob, f"{stage.name} mentions {word!r}"


def test_a_chords_own_evidence_may_still_supersede_other_evidence() -> None:
    """The ruling separates rule history from evidence, not from all change.

    One spelling beating another for a given chord is a fact about that chord.
    The tool must keep saying it, and this test exists so a later tightening of
    the vocabulary above does not quietly delete it.
    """
    assert EVIDENTIAL_SUPERSESSION in _source("convert_dcml.py")


def test_the_tools_still_cite_the_rules_they_apply() -> None:
    """Citing a current rule is applying the rule-set, not narrating history.

    The distinction this ruling draws is between the rules in force, which the
    tool must implement and may name, and the story of how they came to be,
    which belongs beside the tool. Stripping the citations too would leave the
    code unable to say which rule it satisfies, which the repository requires.
    """
    source = _source("dispose.py")
    assert re.search(r"owner (decision|ruling|instruction)", source, re.IGNORECASE)
