<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Harmonic Identity Versus Surface Sonority Analysis Plan

## Research question

When a Distant Listening Corpus label uses the Diatonic Chord Markup Lab parenthetical syntax to replace a chord tone with a structural non-chord tone, does JiMS correctly name the underlying harmonic identity, and can JiMS independently denote the exact sounding replacement without changing that identity?

## Claims kept separate

The harmonic-identity claim asks whether JiMS names the source's asserted chord identity after reversing every parenthetical replacement to reconstruct the source-implied chord tones. Success requires preservation of the source analytical root, bass evidence, mode, and translated functional shape root. A shape root is the diatonic third-stack that supplies functional identity in JiMS.

The surface-sonority claim asks whether JiMS names the exact published sounding note-set while preserving the same source analytical root, bass, mode, and shape root. A failure establishes only that the current chord grammar or normalizer cannot combine that harmonic identity with the stated contrapuntal deformation; it does not establish failure to name the underlying chord.

## Root-omission notation candidate

The analysis will evaluate strikethrough on the left-hand root, such as visually striking `Re` in `Re:So7`, as a rendering candidate for an omitted placement root. Formatting alone is not accepted as canonical data because plain text does not preserve formatting and Unicode combining overlays are font-, search-, cursor-, and accessibility-sensitive. Any viable design must store an explicit omitted-root semantic field, provide an unambiguous plain-text serialization, and may render that field as strikethrough in JiMS-aware displays.

This candidate also requires semantic clarification. An omitted left-hand note is no longer literally a analytical root, so the grammar must distinguish placement or analytical root from sounded membership. Because the current absence of `/Zz` means that the root is in the bass, an omitted root must either require an explicit sounded bass or define bass as unspecified; the analysis will not silently infer a bass.

## Populations

The primary population is every Distant Listening Corpus row with published chord members and a nonempty `changes` field containing replacements rather than additions or explicit omissions. Additions, identified by `+`, and explicit omissions, identified by `-`, are counted and reported separately because they make different semantic claims.

The root-replacement subset contains rows in which the published analytical root is absent from the expanded sounding note-set. This subset is the population formerly classified as `root_omission_policy_required` in the work-level audit.

Standalone phrase, cadence, and no-harmony markers are excluded because they are not chords.

## Deterministic reconstruction

The underlying chord is reconstructed from the published analytical root, Roman-numeral case, chord form, and figured-bass class. Figured bass determines inversion and whether the identity is a triad or seventh chord; it does not alter pitch-class membership. Major, minor, diminished, augmented, dominant-seventh, minor-seventh, diminished-seventh, half-diminished-seventh, major-seventh, minor-major-seventh, and augmented-seventh forms are reconstructed on the stack-of-fifths lattice.

The reconstructed notes must satisfy two independent checks before they are tested: the published root must be a member, and applying the source's published change semantics must be consistent with the expanded source membership. Rows that cannot pass these checks abstain as reconstruction failures rather than being forced into either JiMS outcome.

## Pass/fail oracles

The harmonic-identity test passes when the accepted JiMS normalizer returns `Named` for the reconstructed underlying membership with the published analytical root, bass, mode, and source-supported shape root. `InsufficientInterpretation` remains an adapter-evidence failure. `Unparseable` remains a candidate JiMS, source, or reconstruction failure and is inspected by normalizer detail.

The surface-sonority test passes when the same normalizer returns `Named` for the expanded published membership while retaining the same analytical root, bass, mode, and shape root. An unresolved omitted-root surface in the root-replacement subset is recorded as `surface_omitted_analytical_root_unresolved`, not as a harmonic-identity failure.

Every direct-versus-transposed source-frame equivalence check must agree. Any disagreement invalidates the affected result.

## Work-level propagation

For complete-work coverage, a replacement row counts as harmonically described when its harmonic-identity test passes even if its surface-sonority test fails. The exact-surface result remains separately visible and must never be silently promoted to harmonic success. Other failure classes retain their existing treatment.

The audit reports both strict exact-surface completeness and harmonic-identity completeness so neither definition can overwrite the other.

## Falsification and review

The analysis is falsified by incorrect underlying membership, loss of root or bass evidence, mode or shape-root substitution, direct-versus-transposed disagreement, nondeterministic regeneration, or combining identity and surface outcomes into one number.

Every residual `no-legal-name`, stated-shape-root mismatch, field-boundary refusal, and reconstruction abstention is inspected as a token-level review class. No JiMS grammar change is made during this research phase.

## Outputs

The executable analyzer will live at `tools/tims_to_jims/harmonic_surface_analysis.py`, with tests at `tools/tests/test_tims_to_jims_harmonic_surface_analysis.py`. The public aggregate will be `research/tims_to_jims/reports/harmonic-surface-summary.json`; the human report will be `research/tims_to_jims/reports/harmonic-surface-analysis.md`; source-located details will remain in the restricted local derived partition.

## Verification ladder

Execution begins with failing unit tests for reconstruction and independent identity/surface outcomes. It then runs focused green tests, corpus-wide deterministic regeneration with matching hashes, the full TiMS-to-JiMS test suite, Python compilation, JavaScript Object Notation validation, REUSE licensing validation, and Git diff hygiene. The four owner-accepted Python 3.9 `zip(..., strict=True)` RockCorpus failures remain unrelated unless their behavior changes.
