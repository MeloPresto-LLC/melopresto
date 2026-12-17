# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Red-first tests for the research-aggregate guard.

Each test reconstructs a failure that actually happened and that nothing caught:
the canonical conversion aggregate going stale for 35 pull requests while the
other two aggregates kept being refreshed. The ledger-fork tests moved to the
melopresto-tracking repository with the ledger on 2026-09-02.
"""

from __future__ import annotations

import json
import pathlib

from tools.check_research_aggregates import (
    check_aggregates,
    main,
)

REPORTS = "research/tims_to_melopresto/reports"

# The true state of the corpus at the time of writing, which every aggregate
# must agree on.
NAMED = 240029
INSUFFICIENT = 2837
UNPARSEABLE = 1
TOKENS = NAMED + INSUFFICIENT + UNPARSEABLE
ACTUAL = NAMED + UNPARSEABLE
WORKS = 1283
COMPLETE = 1282
ADJUDICATIONS = 675


def _write(path: pathlib.Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


def _corpus(root: pathlib.Path, *, named: int = NAMED, attached: int = ADJUDICATIONS) -> None:
    """Write a mutually consistent set of aggregates, optionally spoiled."""
    _write(
        root / REPORTS / "dcml-conversion-summary.json",
        {
            "chord_token_count": TOKENS,
            "work_count": WORKS,
            "counts": {
                "result:Named": named,
                "result:InsufficientInterpretation": INSUFFICIENT,
                "result:Unparseable": TOKENS - named - INSUFFICIENT,
                "adjudications_attached": attached,
            },
        },
    )
    _write(
        root / REPORTS / "work-failure-audit-summary.json",
        {
            "named_chord_count": NAMED,
            "actual_chord_count": ACTUAL,
            "excluded_non_chord_annotation_count": INSUFFICIENT,
            "work_count": WORKS,
            "harmonic_identity_complete_work_count": COMPLETE,
        },
    )
    _write(
        root / REPORTS / "harmonic-surface-summary.json",
        {"work_count": WORKS, "harmonic_identity_complete_work_count": COMPLETE},
    )
    _write(
        root / "research/tims_to_melopresto/adjudications.json",
        {"entries": [{"adjudication_id": f"adj:{n}"} for n in range(ADJUDICATIONS)]},
    )


def test_consistent_aggregates_pass(tmp_path) -> None:
    _corpus(tmp_path)
    assert check_aggregates(tmp_path) == []


def test_a_stale_conversion_aggregate_is_caught(tmp_path) -> None:
    """The 35-pull-request drift, reproduced.

    The conversion summary froze at 239,841 named while the work-failure audit
    kept being refreshed to 240,029. Nothing compared them, so nothing noticed.
    """
    _corpus(tmp_path, named=239841)
    errors = check_aggregates(tmp_path)
    assert errors
    assert any("named-chord count disagrees" in error for error in errors)
    assert any("239841" in error and "240029" in error for error in errors)


def test_a_stale_adjudication_count_is_caught(tmp_path) -> None:
    """The same drift's loudest symptom: 31 attached against 675 on disk."""
    _corpus(tmp_path, attached=31)
    errors = check_aggregates(tmp_path)
    assert any("adjudication count disagrees" in error for error in errors)


def test_the_error_names_the_fix(tmp_path) -> None:
    """A guard that does not say what to do next gets worked around."""
    _corpus(tmp_path, named=239841)
    errors = check_aggregates(tmp_path)
    assert any("--summary-output" in error for error in errors)


def test_main_returns_zero_on_a_clean_tree(tmp_path, capsys) -> None:
    _corpus(tmp_path)
    assert main(["--root", str(tmp_path)]) == 0
    assert "passed" in capsys.readouterr().out


def test_main_returns_one_and_explains(tmp_path, capsys) -> None:
    _corpus(tmp_path, named=239841)
    assert main(["--root", str(tmp_path)]) == 1
    assert "named-chord count disagrees" in capsys.readouterr().err


def test_the_name_digest_catches_a_rename_that_no_count_would_show() -> None:
    """The hole that let two bad designs through on 2026-08-08.

    Both left every count identical while changing hundreds of names. A digest
    over location and name moves when any name moves, so the change becomes
    visible in the pull-request diff instead of invisible.
    """
    from tools.tims_to_melo.canonical_records import canonical_name_digest

    before = [
        {"source_location": "a.tsv:mc=1", "canonical_melo_name": "Ra:Do7"},
        {"source_location": "b.tsv:mc=2", "canonical_melo_name": "Mi:So7/7"},
    ]
    # Same number of chords, same number named, one different name.
    after = [
        {"source_location": "a.tsv:mc=1", "canonical_melo_name": "Ra:Do3+A4,7"},
        {"source_location": "b.tsv:mc=2", "canonical_melo_name": "Mi:So7/7"},
    ]
    assert len(before) == len(after)
    assert canonical_name_digest(before) != canonical_name_digest(after)


def test_the_name_digest_is_order_independent_and_stable() -> None:
    """A digest that moves when nothing moved would be worse than none."""
    from tools.tims_to_melo.canonical_records import canonical_name_digest

    chords = [
        {"source_location": "a.tsv:mc=1", "canonical_melo_name": "Ra:Do7"},
        {"source_location": "b.tsv:mc=2", "canonical_melo_name": "Mi:So7/7"},
    ]
    assert canonical_name_digest(chords) == canonical_name_digest(list(reversed(chords)))
    assert canonical_name_digest(chords) == canonical_name_digest(chords)


def test_the_name_digest_distinguishes_unnamed_from_named() -> None:
    from tools.tims_to_melo.canonical_records import canonical_name_digest

    named = [{"source_location": "a.tsv:mc=1", "canonical_melo_name": "Ra:Do7"}]
    unnamed = [{"source_location": "a.tsv:mc=1", "canonical_melo_name": None}]
    assert canonical_name_digest(named) != canonical_name_digest(unnamed)


def test_the_real_repository_is_consistent() -> None:
    """The guard must hold on the tree it ships in."""
    root = pathlib.Path(__file__).resolve().parents[2]
    assert check_aggregates(root) == []


def test_a_corpus_with_no_unnamed_chords_is_not_a_missing_field(tmp_path):
    """Reaching zero residue is success, not a defect.

    The converter builds its counters with a Counter, which omits any key whose
    value is zero. When the last unnamed chord was named on 2026-08-08 the
    `result:Unparseable` key simply vanished from the summary, and this guard
    reported the file as malformed. An absent counter means none, not unknown.
    """
    _write(
        tmp_path / REPORTS / "dcml-conversion-summary.json",
        {
            "chord_token_count": TOKENS,
            "work_count": WORKS,
            "counts": {
                "result:Named": TOKENS - INSUFFICIENT,
                "result:InsufficientInterpretation": INSUFFICIENT,
                # result:Unparseable is absent because it is zero.
                "adjudications_attached": ADJUDICATIONS,
            },
        },
    )
    _write(
        tmp_path / REPORTS / "work-failure-audit-summary.json",
        {
            "named_chord_count": TOKENS - INSUFFICIENT,
            "actual_chord_count": TOKENS - INSUFFICIENT,
            "excluded_non_chord_annotation_count": INSUFFICIENT,
            "work_count": WORKS,
            "harmonic_identity_complete_work_count": WORKS,
        },
    )
    _write(
        tmp_path / REPORTS / "harmonic-surface-summary.json",
        {"work_count": WORKS, "harmonic_identity_complete_work_count": WORKS},
    )
    _write(
        tmp_path / "research/tims_to_melopresto/adjudications.json",
        {"entries": [{"adjudication_id": f"adj:{n}"} for n in range(ADJUDICATIONS)]},
    )
    assert check_aggregates(tmp_path) == []


def test_a_genuinely_malformed_summary_is_still_caught(tmp_path):
    """Absent counters default to zero; an absent chord_token_count does not."""
    _corpus(tmp_path)
    _write(
        tmp_path / REPORTS / "dcml-conversion-summary.json",
        {"work_count": WORKS, "counts": {"result:Named": NAMED}},
    )
    errors = check_aggregates(tmp_path)
    assert any("chord_token_count" in error for error in errors)


def test_note_list_success_still_requires_population_accounting(tmp_path):
    _corpus(tmp_path)
    path = tmp_path / REPORTS / 'dcml-conversion-summary.json'
    summary = json.loads(path.read_text())
    summary['counts']['result:DocumentedUnknown'] = summary['counts'].pop('result:Unparseable')
    _write(path, summary)
    audit_path = tmp_path / REPORTS / 'work-failure-audit-summary.json'
    audit = json.loads(audit_path.read_text())
    audit['named_chord_count'] += UNPARSEABLE
    _write(audit_path, audit)
    assert check_aggregates(tmp_path) == []
    summary['counts']['result:DocumentedUnknown'] += 1
    _write(path, summary)
    assert any('result kinds' in error for error in check_aggregates(tmp_path))


def test_note_list_names_are_successes_in_aggregate_guard(tmp_path):
    _corpus(tmp_path)
    path = tmp_path / REPORTS / 'dcml-conversion-summary.json'
    value = json.loads(path.read_text())
    value['counts']['result:Named'] -= 5
    value['counts']['result:DocumentedUnknown'] = 5
    _write(path, value)
    assert check_aggregates(tmp_path) == []
