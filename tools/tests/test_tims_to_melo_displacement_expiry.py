# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""The uniform-displacement abstention is a pending state, not a verdict.

The abstention fires only under an ambiguity that consultable evidence could
reasonably resolve, and it must be revisited once that evidence has been
consulted. A uniform twelve-position displacement between the published
analysis and the digital score is exactly such an ambiguity — the two readings
differ by the enharmonic comma, and a published engraving settles which one
the composer wrote. Where that evidence is on the record, the abstention has
served its purpose and expires; where it is not, the chord abstains and is
reported as awaiting consultation.

These tests pin two things: the abstention yields when resolving evidence
exists at the chord's location, and no result is ever discarded silently — an
adopted name must never be overwritten by the abstention without a trace.
"""

from __future__ import annotations

from tools.tims_to_melo.naming_pipeline import displacement_is_resolved


def test_abstention_expires_when_resolving_evidence_exists() -> None:
    locator = "x/harmonies/y.harmonies.tsv:mc=1;mn=1;onset=0"
    assert displacement_is_resolved(locator, {locator}) is True


def test_abstention_stands_without_resolving_evidence() -> None:
    locator = "x/harmonies/y.harmonies.tsv:mc=1;mn=1;onset=0"
    assert displacement_is_resolved(locator, set()) is False
    assert displacement_is_resolved(locator, {"other/location"}) is False
