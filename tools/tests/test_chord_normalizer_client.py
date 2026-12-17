# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""The Python chord-naming package is a client of the Kernel.

The rules (the grammar, the tables, the normal form, the fold) are the Kernel's
and are tested in Rust: `Libraries/melo/crates/melo-api/tests/chord_name_cases.rs`
checks every name and record the earlier Python rule tests constructed, the gold
set, the tables and the fold. These tests check the client: one Kernel process,
the lookups answered from the Kernel's tables, the replies mapped to the types
the tools import, refusals carrying the Kernel's codes, and the command line.
"""

from __future__ import annotations

import json
import pathlib
import subprocess
import sys

import pytest

from chord_normalizer import cli, construct, grammar, kernel, tables
from chord_normalizer.adapter import TiMSChordInput, to_melo_chord_input
from chord_normalizer.normalize import (
    ChordInput,
    FunctionalStatement,
    InsufficientInterpretation,
    Named,
    OutOfScope,
    DocumentedUnknown,
    Unparseable,
    normalize,
    result_to_fields,
)

PACKAGE = pathlib.Path(__import__("chord_normalizer").__file__).parent


def test_one_kernel_process_answers_every_request():
    tables.class_ngen("Do")
    first = kernel._CONNECTION._process
    for name in ("Do5", "Re:So7/3", "Ti:m3³/d7", "Mi:So7+m9"):
        grammar.parse(name)
        construct.realize(name)
    assert kernel._CONNECTION._process is first
    assert first.poll() is None


def test_a_missing_kernel_program_says_how_to_build_it(monkeypatch, tmp_path):
    connection = kernel._Connection()
    monkeypatch.setenv("MELO_CHORD_NAME_PROGRAM", str(tmp_path / "absent"))
    with pytest.raises(kernel.KernelUnavailable, match="cargo build --release -p melo-api --example chord_name"):
        connection.ask({"request": "tables"})


def test_lookups_answer_from_the_kernels_tables():
    reply = kernel.ask("tables")
    assert tables.NGEN_MIN == reply["fields"]["inner"]["min"] == -10
    assert tables.NGEN_EXTENDED_MAX == reply["fields"]["whole"]["max"] == 17
    assert tables.CLASS_NAMES_M5_EXTENDED == tuple(entry["label"] for entry in reply["note_classes"])
    assert tables.MODE_NAMES == tuple(mode["name"] for mode in reply["modes"])
    assert tables.class_ngen("Do") == -2 and tables.class_name(-2) == "Do"
    assert tables.mode_tonic("La-mode") == "La"
    assert tables.degree_syllable("So", 7) == "Fa"
    assert tables.generic_degree("Fa", tables.extended_class_ngen("Ri")) == 6
    assert tables.canonical_stack_ngen("So", 7) == reply["shape_roots"][4]["stacks"]["7"]
    assert tables.adjunct_degree(5, 2) == 9
    assert tables.nominal_ngen(tables.extended_class_ngen("Ri")) == tables.class_ngen("Re")


def test_the_field_in_force_selects_the_bounds():
    assert not tables.in_scope(11)
    with pytest.raises(ValueError):
        tables.class_name(11)
    with tables.extended_field():
        assert tables.in_scope(11)
        assert tables.class_name(11) == "Fy"
        assert construct.fold_to_scope(11) == construct.FoldResult(11, 0)
    assert construct.fold_to_scope(11) == construct.FoldResult(-1, 1)
    assert construct.fold_notes([0, 11, -11, 5]) == ([0, -1, 1, 5], 2)


def test_names_are_read_and_written_by_the_kernel():
    chord = grammar.parse("Mi:So7+m9/3")
    assert chord.identity == grammar.TertianIdentity("So", 7, (grammar.IntervalAdjunct("m9"),))
    assert chord.application_base == "Mi" and chord.bass == 3
    assert chord.text() == "Mi:So7+m9/3" and chord.identity_text() == "Mi:So7+m9"
    symmetric = grammar.parse("!Ly@Dy:m3³/m3")
    assert symmetric.identity == grammar.SymmetricIdentity("m3", 3)
    assert (symmetric.analytical_root, symmetric.analytical_root_sounded, symmetric.bass) == ("Ly", False, "m3")
    assert grammar.parse("?@DiFyLi").identity == grammar.NonfunctionalSpelling(("Di", "Fy", "Li"))
    assert grammar.unparse(grammar.parse("Ti:m3^3")) == "Ti:m3³"


@pytest.mark.parametrize(
    "name,code",
    [
        ("Mi:So7+Le", "chord.name.syllable_in_tail"),
        ("Ti:m3³/Le", "chord.name.syllable_as_bass"),
        ("Do:Do5", "chord.name.base_is_shape_root"),
        ("~La:So3/3", "chord.name.silent_root_sign_obsolete"),
    ],
)
def test_a_refusal_carries_the_kernels_code(name, code):
    with pytest.raises(grammar.ChordNameError) as refused:
        grammar.parse(name)
    assert refused.value.code == code


def test_the_notes_of_a_name_come_from_the_kernel():
    sounded = construct.realize("So7/4")
    assert not sounded.bass_is_member
    assert sounded.bass == tables.class_ngen("Do")
    assert construct.notes_of("Re:So7+A12") == ["Re", "Fi", "La", "Li", "Do"]
    assert construct.identity_notes("Ti:m3³") == [3, 0, -3, -6]
    with pytest.raises(construct.ConstructionError) as refused:
        construct.realize("Fu:m3³")
    assert refused.value.code == "chord.name.outside_field"


def test_a_documented_unknown_name_is_written_by_the_kernel():
    assert construct.documented_unknown_name(5, [11, 8, 5]) == "?@DiFyLi"
    assert construct.documented_unknown_name(-9, [-11, -9, -8, -5]) == "?@DeMeSeTu"


def test_each_kernel_result_maps_to_its_type():
    named = normalize(ChordInput([2, 6, 3, 0, -3], "La-mode", analytical_root_ngen=2, function=FunctionalStatement("So")))
    assert named == Named("Mi:So7+m9", "Mi:So7+m9", 0)
    assert named.shape_root_from == "stated" and named.candidates == ()
    # No shape root is stated and Do, Fa and So carry the shape: a rule names the chord.
    by_rule = normalize(ChordInput([1, 5, 2], "Do-mode", analytical_root_ngen=1))
    assert by_rule == Named("La:So5", "La:So5", 0)
    assert by_rule.shape_root_from == "fifths-above-tonic" and by_rule.candidates == ("Do", "Fa", "So")
    assert by_rule.chosen_by_rule and not named.chosen_by_rule
    # The next chord's application base a fifth below names the shape root first.
    la_mode = ChordInput([1, 5, 2], "La-mode", analytical_root_ngen=1)
    assert normalize(la_mode).name == "La:Do5" and normalize(la_mode).shape_root_from == "parallel-mode"
    followed = normalize(ChordInput([1, 5, 2], "La-mode", analytical_root_ngen=1, next_application_base_ngen=0))
    assert followed.name == "La:So5" and followed.shape_root_from == "next-chord"
    # No rule names a major triad two fifths below the tonic: the `?@` note-list name.
    assert normalize(ChordInput([-4, 0, -3], "Do-mode", analytical_root_ngen=-4)) == DocumentedUnknown(
        "?@TeReFa", ("Do", "Fa", "So"), 0
    )
    # A record that states no analytical root: the Kernel's rules give one, and the result says which rule.
    inverted = normalize(ChordInput([-2, 2, -1], "Do-mode", bass_ngen=2))
    assert inverted == Named("Do5/3", "Do5", 0) and inverted.analytical_root_from == "stack-of-thirds"
    assert normalize(ChordInput([-2, 2, -1], "Do-mode", analytical_root_ngen=-2)).analytical_root_from == "stated"
    six_four = ChordInput([-1, -2, 2], "Do-mode", bass_ngen=-1, next_bass_ngen=-1, next_application_base_ngen=-1)
    assert normalize(six_four).analytical_root_from == "six-four-over-dominant"
    assert normalize(ChordInput([-6, -2, -5, 4], "Do-mode", bass_ngen=-6)).analytical_root_from == "augmented-sixth"
    assert normalize(ChordInput([-2, -3, -1], "Do-mode", bass_ngen=-2)).analytical_root_from == "bass"
    unnamed = normalize(ChordInput([0, -3, -4], "Do-mode", bass_ngen=0))
    assert unnamed == DocumentedUnknown("?@ReFaTe", ("Do", "Fa", "So"), 0)
    assert (unnamed.analytical_root, unnamed.analytical_root_from) == ("Te", "stack-of-thirds")
    insufficient = normalize(ChordInput([-2, -3, -1], "Do-mode"))
    assert isinstance(insufficient, InsufficientInterpretation) and insufficient.candidates == ("Fa", "Do", "So")
    # Fe is twenty fifths below Ty: a doubly diminished fifth from the shape root Ti.
    assert normalize(ChordInput([10, -10], "Do-mode", analytical_root_ngen=10)) == Named("Ty:Ti+dd5", "Ty:Ti+dd5", 0)
    # A bass twenty-seven fifths above Fu has no interval name.
    assert normalize(ChordInput([-17, -5], "Do-mode", analytical_root_ngen=-17, bass_ngen=10)) == OutOfScope(
        "note-class-namespace", ("Fu", "Me")
    )
    assert normalize(ChordInput([-2], "Yy-mode", analytical_root_ngen=-2)) == Unparseable("chord.record.mode_unknown")
    assert normalize(ChordInput([-2], "Do-mode", analytical_root_ngen=-2, out_of_scope_reason="nonsense")).detail == (
        "chord.record.out_of_scope_reason_unknown"
    )


def test_every_result_fills_the_census_fields():
    for chord in (
        ChordInput([-2, 2, -1], "Do-mode", analytical_root_ngen=-2),
        ChordInput([1, 5, 2], "Do-mode", analytical_root_ngen=1),
        ChordInput([-2], "Do-mode", out_of_scope_reason="linear-sonority"),
        ChordInput([-2], "Yy-mode"),
    ):
        fields = result_to_fields(normalize(chord))
        assert set(fields) >= {"melo_result", "melo_identity", "melo_full", "candidates", "folds"}


def test_adapter_translates_the_application_base():
    record = to_melo_chord_input(
        TiMSChordInput(notes_ngen=[-1, 3, 7], tonic_ngen=4, mode="La-mode", bass_ngen=-1,
                       analytical_root_ngen=7, application_base_ngen=-1)
    )
    assert record.application_base_ngen == -4
    assert record.analytical_root_ngen == 4


def test_cli_plumbs_the_application_base_field():
    output = cli.normalize_record(
        {"mode": "La-mode", "notes_nGen": [-4, 0, 4], "bass_nGen": -4, "analytical_root_nGen": 4,
         "application_base_nGen": -4}
    )
    assert output["melo_result"] == "Named"
    assert output["melo_full"] == "Fi@Te:M3²"


def test_the_command_line_reads_and_writes_json_lines(tmp_path):
    source = tmp_path / "tokens.jsonl"
    target = tmp_path / "named.jsonl"
    source.write_text(
        "\n".join([
            json.dumps({"token_id": "t1", "mode": "Do-mode", "notes_nGen": [-2, 2, -1], "bass_nGen": None,
                        "analytical_root_nGen": -2}),
            json.dumps({"token_id": "t2", "mode": "Do-mode", "notes_nGen": [1, 5, 2], "analytical_root_nGen": 1}),
            json.dumps({"token_id": "t4", "mode": "Do-mode", "notes_nGen": [-4, 0, -3], "analytical_root_nGen": -4}),
            json.dumps({"token_id": "t3", "mode": "nonsense"}),
            "",
        ]),
        encoding="utf-8",
    )
    assert cli.main(["--input", str(source), "--output", str(target)]) == 0
    records = [json.loads(line) for line in target.read_text(encoding="utf-8").splitlines()]
    assert [record["melo_result"] for record in records] == ["Named", "Named", "DocumentedUnknown", "Unparseable"]
    assert records[0]["melo_full"] == "Do5" and records[0]["shape_root_from"] == "notes"
    assert records[0]["token_id"] == "t1"
    assert records[1]["melo_full"] == "La:So5" and records[1]["shape_root_from"] == "fifths-above-tonic"
    assert records[1]["candidates"] == ["Do", "Fa", "So"]
    assert records[2]["melo_full"] == "?@TeReFa" and records[2]["candidates"] == ["Do", "Fa", "So"]
    assert cli.summarize(records)["Named"] == 2


def test_the_command_line_runs_as_a_script():
    record = json.dumps({"mode": "Do-mode", "notes_nGen": [-2, 2, -1], "analytical_root_nGen": -2})
    completed = subprocess.run(
        [sys.executable, str(PACKAGE / "cli.py")], input=record + "\n", capture_output=True, text=True, check=True
    )
    assert json.loads(completed.stdout)["melo_full"] == "Do5"


def test_the_package_holds_no_rule_table():
    """No interval vectors, circle of thirds, stack table or fold arithmetic in Python."""
    source = "\n".join(path.read_text(encoding="utf-8") for path in sorted(PACKAGE.rglob("*.py")))
    for forbidden in ("INTERVAL_NGEN", "CIRCLE_OF_THIRDS", "PRINTED_STACK_TABLE", "% 7", "-= FOLD_STEP", "+= FOLD_STEP"):
        assert forbidden not in source, forbidden
    assert not (PACKAGE / "data").exists()
