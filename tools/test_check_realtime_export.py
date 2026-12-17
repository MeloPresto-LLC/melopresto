#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Tests for tools/check_realtime_export.py.

Two duties:

1. Pin the projection oracles (N1, L, N2, accidental channel, Tone-Diamond
   clipping) against the Kernel's own behaviour, so the validator cannot
   silently agree with wrong data.
2. Prove the fifteen mandatory rejections of Section 7.6 of the research plan,
   using the on-disk negative fixtures under
   `tools/tests/fixtures/real_time_export/`.

Run from the repository root:

    python3 -m unittest tools.test_check_realtime_export
"""

from __future__ import annotations

import importlib.util
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
FIXTURES = REPO_ROOT / "tools" / "tests" / "fixtures" / "real_time_export"
CANONICAL_ROOT = REPO_ROOT / "Specs" / "RealTimeExport"


def _load_checker():
    path = REPO_ROOT / "tools" / "check_realtime_export.py"
    spec = importlib.util.spec_from_file_location("check_realtime_export", path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


checker = _load_checker()


def overlay(mutation: str | None) -> pathlib.Path:
    """Copy the valid fixture tree to a temp dir, then overlay one mutation."""
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="rtexport-fixture-"))
    root = tmp / "RealTimeExport"
    shutil.copytree(FIXTURES / "valid", root)
    if mutation is not None:
        src = FIXTURES / "mutations" / mutation
        if not src.is_dir():
            raise AssertionError(f"missing mutation fixture {mutation!r}")
        for path in sorted(src.rglob("*")):
            if path.is_file():
                target = root / path.relative_to(src)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, target)
    return root


class ProjectionOracleTests(unittest.TestCase):
    """The oracles the validator recomputes with, pinned independently."""

    def test_n1_at_re0(self):
        self.assertEqual(checker.n1_projection(0, 0), 62)

    def test_n1_worked_examples_from_the_draft(self):
        # Spec section 6, worked examples table.
        self.assertEqual(checker.n1_projection(0, 1), 69)
        self.assertEqual(checker.n1_projection(0, 4), 90)
        self.assertEqual(checker.n1_projection(0, -7), 13)

    def test_n1_transposition_is_additive(self):
        self.assertEqual(checker.n1_projection(0, 0, 0, 1), 69)
        self.assertEqual(checker.n1_projection(0, 0, 1, 0), 74)

    def test_accidental_level_bands(self):
        for n_gen in range(-3, 4):
            self.assertEqual(checker.accidental_level(n_gen), 0, n_gen)
        for n_gen in range(-10, -3):
            self.assertEqual(checker.accidental_level(n_gen), -1, n_gen)
        for n_gen in range(4, 11):
            self.assertEqual(checker.accidental_level(n_gen), 1, n_gen)
        for n_gen in range(-17, -10):
            self.assertEqual(checker.accidental_level(n_gen), -2, n_gen)
        for n_gen in range(11, 18):
            self.assertEqual(checker.accidental_level(n_gen), 2, n_gen)

    def test_n2_is_n1_minus_level(self):
        for n_per in range(-3, 4):
            for n_gen in range(-17, 18):
                self.assertEqual(
                    checker.n2_projection(n_per, n_gen),
                    checker.n1_projection(n_per, n_gen) - checker.accidental_level(n_gen),
                )

    def test_n2_worked_examples_from_the_draft(self):
        # Spec section 7.1, worked examples table.
        self.assertEqual(checker.n2_projection(0, 0), 62)
        self.assertEqual(checker.n2_projection(0, 4), 89)
        self.assertEqual(checker.n2_projection(0, -7), 14)

    def test_accidental_channel_formula(self):
        self.assertEqual(checker.accidental_channel(0), 1)
        self.assertEqual(checker.accidental_channel(-1), 2)
        self.assertEqual(checker.accidental_channel(1), 3)
        self.assertEqual(checker.accidental_channel(-2), 4)
        self.assertEqual(checker.accidental_channel(2), 5)
        self.assertEqual(checker.accidental_channel(-7), 14)
        self.assertEqual(checker.accidental_channel(7), 15)

    def test_tone_diamond_default_is_harmonic_and_regular(self):
        self.assertEqual(checker.tone_diamond_controls(0.0, 0.0), (0.0, 0.0))

    def test_tone_diamond_clips_x_by_y_before_deriving_lambda(self):
        # ToneDiamond::clamped() clips x into [|y|/2, 100 - |y|/2] first, so a
        # stored x below the clip floor cannot produce a negative lambda.
        x, y = checker.tone_diamond_clamped(0.0, 100.0)
        self.assertEqual((x, y), (50.0, 100.0))
        lam, gam = checker.tone_diamond_controls(0.0, 100.0)
        self.assertEqual((lam, gam), (0.0, 1.0))

    def test_tone_diamond_right_vertex(self):
        lam, gam = checker.tone_diamond_controls(100.0, 0.0)
        self.assertEqual((lam, gam), (1.0, 0.0))

    def test_tone_diamond_clamps_out_of_range_y(self):
        lam, gam = checker.tone_diamond_controls(50.0, -250.0)
        self.assertEqual((lam, gam), (0.0, -1.0))

    def test_dtf0_index_is_congruent_to_n1_modulo_128_not_equal_to_it(self):
        # Verified against dt-tuning/src/dtf0_jk_array.rs (all 1152 rows):
        # dtf0_index == (62 + 12*nPer + 7*nGen) mod 128, in nine blocks of 128.
        # So the index equals N1 exactly for the 128 rows of block 0 and
        # diverges for the other 1024 - the agreement is systematic, not
        # accidental, which makes B12's separation rule sharper, not softer.
        self.assertEqual(checker.n1_projection(-1, 0), 50)  # index 50, block 0
        self.assertEqual(checker.n1_projection(2, -5), 51)  # index 51, block 0

        # The trap B12 exists to prevent: an in-scope lattice point whose
        # 2032 index is an illegal note number while its N1 is perfectly legal.
        # (0, -7) is jkArray index 141; N1(0, -7) is 13 (a legal note number).
        self.assertEqual(checker.n1_projection(0, -7), 13)
        self.assertNotEqual(checker.n1_projection(0, -7), 141)
        self.assertEqual(141 % 128, checker.n1_projection(0, -7) % 128)
        self.assertGreater(141, checker.MIDI_NOTE_MAX)


class InverseMapAndRoundTripTests(unittest.TestCase):
    """The inverse maps and the round-trip-invertibility invariant (RT)."""

    def test_level_from_channel_inverts_accidental_channel(self):
        for level in range(-7, 8):
            self.assertEqual(
                checker.level_from_channel(checker.accidental_channel(level)), level
            )

    def test_midi2_arithmetic_inverse_is_injective_well_beyond_the_scope(self):
        # The arithmetic map is injective over a wide domain. This is a
        # property of the inverse, NOT a claim that every such point is
        # emittable - see the emittable-domain test below.
        for n_per in range(-12, 13):
            for n_gen in range(-24, 25):
                recovered = checker.inverse_midi2(
                    checker.n2_projection(n_per, n_gen),
                    checker.accidental_channel(checker.accidental_level(n_gen)),
                )
                self.assertEqual(recovered, (n_per, n_gen), (n_per, n_gen))

    def test_midi2_wire_round_trip_is_total_exactly_on_the_emittable_domain(self):
        emittable = unemittable = 0
        for n_per in range(-12, 13):
            for n_gen in range(-24, 25):
                legal = (
                    -10 <= n_gen <= 10
                    and 0 <= checker.n2_projection(n_per, n_gen) <= 127
                    and checker.accidental_channel(checker.accidental_level(n_gen))
                    <= checker.MAX_CLAIMED_CHANNEL
                )
                is_identity, _, why = checker.round_trip("midi2_ump", n_per, n_gen)
                if legal:
                    emittable += 1
                    self.assertTrue(is_identity, (n_per, n_gen, why))
                else:
                    unemittable += 1
                    if not (-10 <= n_gen <= 10):
                        continue  # scope, not wire legality; owned elsewhere
                    self.assertFalse(is_identity, (n_per, n_gen))
        self.assertEqual(emittable, 225)
        self.assertGreater(unemittable, 0)

    def test_osc_round_trip_is_the_identity_inside_int32_only(self):
        for n_per, n_gen in ((0, 0), (0, -7), (-11, 10), (26, -18)):
            is_identity, recovered, _ = checker.round_trip("osc", n_per, n_gen)
            self.assertTrue(is_identity)
            self.assertEqual(recovered, (n_per, n_gen))
        # An identity-function inverse would make this claim unfalsifiable.
        outside, _, why = checker.round_trip("osc", 2**31, 0)
        self.assertFalse(outside)
        self.assertIn("int32", why)

    def test_midi1_round_trip_is_total_only_on_a_12_wide_window(self):
        # Injective on 12 consecutive nGen values, not on 13.
        ok, _, _ = checker.round_trip("midi1", 0, 2, (-3, 8))
        self.assertTrue(ok)
        wider, _, _ = checker.round_trip("midi1", 0, 2, (-3, 9))
        self.assertFalse(wider)
        full_scope, _, why = checker.round_trip("midi1", 0, 2, (-17, 17))
        self.assertFalse(full_scope)
        self.assertIn("3 preimages", why)

    def test_midi1_round_trip_requires_a_declared_window(self):
        # An undeclared window used to default to a degenerate width of 1,
        # which made every claim trivially true.
        ok, _, why = checker.round_trip("midi1", 0, 2, None)
        self.assertFalse(ok)
        self.assertIn("must declare", why)

    def test_midi1_inverse_must_be_given_the_transposition_the_forward_used(self):
        # Without the transpose the inverse recovers the transposed point.
        n1 = checker.n1_projection(0, 0, 0, 1)
        self.assertEqual(checker.inverse_midi1(n1, -3, 8), (0, 1))
        self.assertEqual(checker.inverse_midi1(n1, -3, 8, 0, 1), (0, 0))
        ok, recovered, _ = checker.round_trip("midi1", 0, 0, (-3, 8), (0, 1))
        self.assertTrue(ok)
        self.assertEqual(recovered, (0, 0))

    def test_n2_is_transposition_invariant(self):
        # D4 and D5: transposition rides in reference_tone and never touches
        # the MIDI 2.0 note stream. N2 therefore takes no transpose at all.
        self.assertEqual(checker.n2_projection(0, 0), 62)
        self.assertEqual(checker.n1_projection(0, 0, 0, 1), 69)
        with self.assertRaises(TypeError):
            checker.n2_projection(0, 0, 0, 1)  # type: ignore[call-arg]

    def test_midi1_preimages_are_enumerated_not_guessed(self):
        n1 = checker.n1_projection(0, 2)
        self.assertEqual(
            sorted(checker.midi1_preimages(n1, -10, 10)), [(0, 2), (7, -10)]
        )

    def test_the_diagnostic_code_set_is_closed_at_nine(self):
        self.assertEqual(len(checker.DIAGNOSTIC_CODES), 9)
        for code in ("lattice_out_of_scope", "inverse_undefined"):
            self.assertIn(code, checker.DIAGNOSTIC_CODES)

    def test_midi1_kernel_is_generated_by_seven_minus_twelve(self):
        # The bare note number is lossy: (nPer, nGen) and (nPer+7, nGen-12) collide.
        for n_per, n_gen in ((0, 2), (-4, 6), (3, 0)):
            self.assertEqual(
                checker.n1_projection(n_per, n_gen),
                checker.n1_projection(n_per + 7, n_gen - 12),
            )

    def test_the_enharmonic_collision_pair_is_separated_by_note_and_channel(self):
        a, b = (0, 2), (7, -10)
        self.assertEqual(checker.n1_projection(*a), checker.n1_projection(*b))
        unit_a = (
            checker.n2_projection(*a),
            checker.accidental_channel(checker.accidental_level(a[1])),
        )
        unit_b = (
            checker.n2_projection(*b),
            checker.accidental_channel(checker.accidental_level(b[1])),
        )
        self.assertNotEqual(unit_a, unit_b)
        self.assertEqual(unit_a, (76, 1))
        self.assertEqual(unit_b, (77, 2))

    def test_no_wire_to_2032_index_helper_exists(self):
        # There is deliberately no *callable* from a note number to a voice
        # index in this module. The only route is through the lattice pivot.
        # DTF0_N1_RE is permitted: it is the prohibition, not a shortcut.
        callables = [
            n
            for n in dir(checker)
            if ("dtf0" in n.lower() or "2032" in n) and callable(getattr(checker, n))
        ]
        self.assertEqual(
            callables, [], "the validator must expose no wire-to-2032-index helper"
        )


class KernelFactTests(unittest.TestCase):
    """Claims about the live Kernel, checked against the live Kernel.

    These exist because the workspace-member count was wrong for two weeks:
    nothing compared the number in the data against the number in Cargo.toml.
    A claim about the repository that no test reads out of the repository is
    a claim waiting to rot.
    """

    @staticmethod
    def _workspace_members() -> list[str]:
        cargo = (REPO_ROOT / "Libraries" / "melo" / "Cargo.toml").read_text(encoding="utf-8")
        members = re.search(r"members\s*=\s*\[(.*?)\]", cargo, re.S)
        assert members, "could not locate the workspace members list"
        return re.findall(r'"crates/([A-Za-z0-9_-]+)"', members.group(1))

    def test_declared_member_count_matches_cargo_toml(self):
        members = self._workspace_members()
        vectors = json.loads(
            (CANONICAL_ROOT / "data" / "test-vectors.json").read_text(encoding="utf-8")
        )["rows"]
        declared = [
            v["inputs"]["workspace_members"]
            for v in vectors
            if isinstance(v.get("inputs"), dict) and "workspace_members" in v["inputs"]
        ]
        self.assertTrue(declared, "no vector declares a workspace-member count")
        for count in declared:
            self.assertEqual(
                count,
                len(members),
                f"a vector claims {count} workspace members; Cargo.toml lists "
                f"{len(members)}: {sorted(members)}",
            )

    def test_prose_member_count_matches_cargo_toml(self):
        expected = len(self._workspace_members())
        for rel in (
            "Specs/MeloPresto_RealTime_Export_Spec.md",
            "Specs/MeloPresto_RealTime_Export_Class_Contract.md",
            "Specs/RealTimeExport/inventory.md",
        ):
            text = (REPO_ROOT / rel).read_text(encoding="utf-8")
            for claimed in re.findall(r"(\d+)\s+(?:workspace members|crates|members)\b", text):
                self.assertEqual(
                    int(claimed), expected, f"{rel} claims {claimed} members, Cargo.toml has {expected}"
                )

    def test_all_three_realtime_export_crate_boundaries_exist(self):
        members = self._workspace_members()
        self.assertIn("melo-realtime-export", members)
        self.assertIn("melo-midi", members)
        self.assertIn("melo-osc", members)
        self.assertIn("melo-wasm", members)
        self.assertIn("melo-uniffi", members)


class ImplementationContractGuardTests(unittest.TestCase):
    """The converged implementation contract must replace the research-only surface."""

    def test_receiver_categories_are_exactly_native_and_legacy(self):
        self.assertEqual(
            checker.RECEIVER_CATEGORIES,
            {"MeloCompatible", "Legacy"},
        )

    def test_all_twelve_output_modes_are_frozen(self):
        self.assertEqual(
            checker.OUTPUT_MODES,
            {
                "NativeMidi2",
                "LegacyMidi2",
                "LegacyMidi1Mpe",
                "LegacyMidi1Mts",
                "LegacyMidi1Basic",
                "NativeOsc",
                "LegacyOscMapped",
                "Vst3TuningExpression",
                "Vst3NoteOnTuning",
                "ClapTuningExpression",
                "MtsEspMaster",
                "Unavailable",
            },
        )

    def test_scheduler_lanes_are_exactly_the_three_bounded_lanes(self):
        self.assertEqual(
            checker.SCHEDULER_LANES,
            {"life_cycle", "continuous", "configuration"},
        )

    def test_both_basic_midi_policies_are_explicit(self):
        self.assertEqual(
            checker.LEGACY_BASIC_POLICIES,
            {"polyphonic_quantized", "monophonic_residual_bend"},
        )

    def test_complete_structure_set_is_frozen(self):
        required = {
            "LatticePoint",
            "VoiceId",
            "SoundingPitch",
            "DtDefinition",
            "DtTuning",
            "DtSnapshot",
            "TemperamentFingerprint",
            "ExportEvent",
            "ExpressionSnapshot",
            "SchedulerPolicy",
            "ExportDiagnostic",
            "ReceiverCategory",
            "CapabilityStatus",
            "OutputCapabilities",
            "OutputMode",
            "LegacyControlMap",
            "CompatibilityReport",
            "ExportState",
        }
        self.assertTrue(required <= checker.CONTRACT_SYMBOLS)

    def test_capability_knowledge_and_fact_have_distinct_contract_names(self):
        contract = json.loads(
            (CANONICAL_ROOT / "data" / "implementation-contract.json").read_text(
                encoding="utf-8"
            )
        )["rows"]
        names = [row["name"] for row in contract]
        self.assertIn("CapabilityKnowledge", names)
        self.assertIn("ReceiverCategoryKind", names)
        self.assertEqual(names.count("CapabilityStatus"), 1)
        self.assertEqual(names.count("ReceiverCategory"), 1)
        self.assertEqual(len(names), len(set(names)))

    def test_obsolete_projection_only_symbols_are_rejected(self):
        obsolete = {
            "RealTimeExportEvent",
            "Midi1Projection",
            "Midi2UmpProjection",
            "OscProjection",
            "ProfileNegotiation",
            "ExportTiming",
            "RangeEdgePolicy",
        }
        self.assertTrue(obsolete.isdisjoint(checker.CONTRACT_SYMBOLS))

    def test_machine_readable_implementation_contract_exists(self):
        contract = CANONICAL_ROOT / "data" / "implementation-contract.json"
        self.assertTrue(contract.is_file(), f"missing generated contract: {contract}")

    def test_human_and_generator_authority_rejects_the_superseded_osc_namespace(self):
        paths = (
            REPO_ROOT / "Specs" / "MeloPresto_RealTime_Export_Spec.md",
            REPO_ROOT / "Specs" / "MeloPresto_RealTime_Export_Class_Contract.md",
            REPO_ROOT / "tools" / "realtime_export" / "records.py",
            REPO_ROOT / "tools" / "realtime_export" / "vectors.py",
        )
        for path in paths:
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("/melo/dt/v1/", text, path)
        self.assertIn(
            "/melo/v1/tuning/state",
            (REPO_ROOT / "Specs" / "MeloPresto_RealTime_Export_Spec.md").read_text(
                encoding="utf-8"
            ),
        )

    def test_human_and_generator_authority_rejects_the_superseded_midi2_carrier(self):
        paths = (
            REPO_ROOT / "Specs" / "MeloPresto_RealTime_Export_Spec.md",
            REPO_ROOT / "Specs" / "MeloPresto_RealTime_Export_Class_Contract.md",
            REPO_ROOT / "tools" / "realtime_export" / "records.py",
            REPO_ROOT / "tools" / "realtime_export" / "vectors.py",
        )
        obsolete = (
            "Five Assignable Controllers plus",
            "sixth Assignable Controller",
            "five consecutive Assignable Controllers",
        )
        for path in paths:
            text = path.read_text(encoding="utf-8")
            for phrase in obsolete:
                self.assertNotIn(phrase, text, path)

    def test_human_contract_rejects_projection_only_class_names(self):
        text = (
            REPO_ROOT / "Specs" / "MeloPresto_RealTime_Export_Class_Contract.md"
        ).read_text(encoding="utf-8")
        for obsolete in (
            "RealTimeExportEvent",
            "Midi1Projection",
            "Midi2UmpProjection",
            "OscProjection",
            "ProfileNegotiation",
            "ExportTiming",
            "RangeEdgePolicy",
        ):
            self.assertNotIn(obsolete, text)
        for required in sorted(checker.CONTRACT_SYMBOLS):
            self.assertIn(required, text)

    def test_human_spec_names_all_modes_and_both_receiver_categories(self):
        text = (REPO_ROOT / "Specs" / "MeloPresto_RealTime_Export_Spec.md").read_text(
            encoding="utf-8"
        )
        for required in sorted(
            checker.OUTPUT_MODES | checker.RECEIVER_CATEGORIES
        ):
            self.assertIn(required, text)

    def test_canonical_realtime_export_contract_is_generated_idempotent_and_independently_oracled(self):
        roots = (
            CANONICAL_ROOT,
            FIXTURES,
        )
        individual = (
            REPO_ROOT / "Specs" / "MeloPresto_RealTime_Export_Spec.md",
            REPO_ROOT / "Specs" / "MeloPresto_RealTime_Export_Class_Contract.md",
        )

        def snapshot():
            paths = list(individual)
            for root in roots:
                paths.extend(path for path in root.rglob("*") if path.is_file())
            return {path: path.read_bytes() for path in sorted(set(paths))}

        before = snapshot()
        subprocess.run(
            [sys.executable, str(REPO_ROOT / "tools" / "realtime_export" / "build.py")],
            cwd=REPO_ROOT,
            check=True,
            capture_output=True,
            text=True,
        )
        self.assertEqual(before, snapshot(), "the canonical generator changed its own outputs")
        code, errors, _ = checker.run(CANONICAL_ROOT, "final")
        self.assertEqual(code, 0, errors)
        self.assertEqual(checker.n1_projection(0, 1), 69)
        self.assertEqual(checker.accidental_level(-17), -2)
        self.assertEqual(checker.n2_projection(0, 4), 89)


class CanonicalDataTests(unittest.TestCase):
    """The real authority must stay valid at every step."""

    def test_apple_realtime_output_sources_are_tracked(self):
        required = (
            pathlib.PurePosixPath(
                "sdk", "apple", "realtime-export", "Sources", "MeloRealtimeOutput", "RealtimeOutput.swift"
            ),
            pathlib.PurePosixPath(
                "sdk", "apple", "realtime-export", "Sources", "MeloRealtimeOutputChecks", "main.swift"
            ),
        )
        tracked = set(
            subprocess.run(
                ["git", "ls-files"],
                cwd=REPO_ROOT,
                check=True,
                capture_output=True,
                text=True,
            ).stdout.splitlines()
        )
        for path in required:
            self.assertIn(path.as_posix(), tracked, f"required Apple source is not tracked: {path}")

    def test_incremental_mode_passes_on_the_canonical_tree(self):
        code, errors, _ = checker.run(CANONICAL_ROOT, "incremental")
        self.assertEqual(code, 0, errors)

    def test_valid_fixture_passes_incremental(self):
        root = overlay(None)
        code, errors, _ = checker.run(root, "incremental")
        self.assertEqual(code, 0, errors)


class RejectionTests(unittest.TestCase):
    """The fifteen mandatory rejections (research plan Section 7.6)."""

    def assert_rejects(self, mutation: str, fragment: str, mode: str = "incremental"):
        root = overlay(mutation)
        code, errors, _ = checker.run(root, mode)
        self.assertEqual(code, 1, f"{mutation} was accepted; expected rejection")
        joined = "\n".join(errors)
        self.assertIn(fragment, joined, f"{mutation} errors were:\n{joined}")

    def test_01_missing_or_empty_source(self):
        self.assert_rejects("01_empty_source", "source must be nonempty")

    def test_02_unknown_source_id(self):
        self.assert_rejects("02_unknown_source_id", "unknown source id")

    def test_03_fewer_than_two_independent_sources(self):
        self.assert_rejects("03_single_source_load_bearing", "requires >=2 sources")

    def test_04_one_independence_group_masquerading_as_two(self):
        self.assert_rejects("04_one_group_as_two", "requires >=2 independence_groups")

    def test_05_identical_found_and_verify_hands(self):
        self.assert_rejects(
            "05_identical_hands", "Gather and Verify hands are identical"
        )

    def test_06_missing_or_extra_fields(self):
        self.assert_rejects("06_extra_field", "unknown fields")

    def test_07_invalid_enum_or_state_combination(self):
        self.assert_rejects(
            "07_invalid_state_combination", "requires decision_state 'n/a'"
        )

    def test_08_duplicate_ids(self):
        self.assert_rejects("08_duplicate_ids", "duplicate row ids")

    def test_08b_duplicate_json_keys(self):
        self.assert_rejects("08b_duplicate_json_keys", "duplicate JSON key")

    def test_09_broken_cross_file_reference(self):
        self.assert_rejects("09_broken_cross_ref", "unknown test-vector id")

    def test_10_unsourced_alternative(self):
        self.assert_rejects("10_unsourced_alternative", "unsourced alternative")

    def test_11_contested_decision_without_alternatives(self):
        self.assert_rejects(
            "11_contested_without_alternatives", "requires >=2 sourced alternatives"
        )

    def test_12_orphan_consumer(self):
        self.assert_rejects("12_orphan_consumer", "requires >=1 consumer")

    def test_13_incorrect_projection_vector(self):
        self.assert_rejects("13_incorrect_n1", "the oracle recomputes 62")

    def test_14_unauthorised_clamp_or_wrap(self):
        self.assert_rejects("14_unauthorised_clamp", "clamp/wrap expectation is unauthorised")

    def test_16_osc_type_tag_argument_mismatch(self):
        # Added after the independent Markdown review caught a type-tag string
        # that contradicted its own argument list and still passed validation.
        self.assert_rejects("16_osc_tag_arg_mismatch", "does not match argument")

    def test_17_false_round_trip_claim(self):
        # RT is proven, not asserted: claiming identity where the inverse is
        # undefined must fail.
        self.assert_rejects("17_false_round_trip_claim", "but the oracle disagrees")

    def test_18_non_colliding_collision_pair(self):
        self.assert_rejects("18_non_colliding_pair", "does not collide")

    def test_19_wire_to_2032_index_shortcut(self):
        self.assert_rejects("19_wire_to_2032_shortcut", "wire -> 2032-index shortcut")

    def test_20_round_trip_vector_without_identity_claim(self):
        self.assert_rejects(
            "20_round_trip_without_claim", "must state expected.round_trip_identity"
        )

    def test_15_non_canonical_json_in_final_mode(self):
        self.assert_rejects(
            "15_non_canonical_json", "non-canonical JSON formatting", mode="final"
        )


class FinalModeGateTests(unittest.TestCase):
    """Final mode must be strictly harder than incremental."""

    def test_final_mode_rejects_the_incomplete_fixture_tree(self):
        root = overlay(None)
        code, errors, _ = checker.run(root, "final")
        self.assertEqual(code, 1)
        joined = "\n".join(errors)
        self.assertIn("manifest coverage incomplete", joined)
        self.assertIn("verified vectors", joined)
        self.assertIn("orphan contract symbols", joined)

    def test_final_mode_requires_the_four_b2_records(self):
        root = overlay(None)
        _, errors, _ = checker.run(root, "final")
        joined = "\n".join(errors)
        for subject in sorted(checker.B2_SUBJECTS):
            self.assertIn(f"B2 area {subject!r} has no canonical record", joined)


if __name__ == "__main__":
    unittest.main()
