# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""The cascade and its gates have exactly one module authority."""

from tools.tims_to_melo import convert_dcml, naming_pipeline
from tools.tims_to_melo import dcml, naming_seam


def test_cascade_symbols_live_only_in_the_pipeline_module() -> None:
    for name in (
        "name_chord",
        "functional_name_on_the_extended_field",
        "documented_nonfunctional_result",
        "AdoptedEvidence",
        "build_adopted_evidence",
        "displacement_is_resolved",
        "gating_literature_source_kinds",
        "dropped_member_surface_is_authorized",
    ):
        assert hasattr(naming_pipeline, name), name
    for old_name in (
        "name_harmony_row",
        "functional_name_on_the_extended_field",
        "documented_nonfunctional_result",
        "AdoptedEvidence",
        "build_adopted_evidence",
        "displacement_is_resolved",
        "gating_literature_source_kinds",
        "dropped_member_surface_is_authorized",
    ):
        assert not hasattr(convert_dcml, old_name), old_name


def test_dcml_uses_the_shared_interpretation_type() -> None:
    assert not hasattr(dcml, "DcmlInterpretation")
    row = {
        "globalkey": "C",
        "localkey": "I",
        "label": "I",
        "numeral": "I",
        "special": "",
        "chord_tones": "0,4,1",
        "root": "0",
        "bass_note": "0",
    }
    assert isinstance(dcml.interpret_harmony_row(row), naming_seam.ChordInterpretation)
