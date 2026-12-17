# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""One command-line tool for the TiMS-to-JiMS pipeline.

Owner instruction of 2026-08-09: the converter and the disposition tool were two
front ends onto one pipeline, and consolidating the implementation left them
still two commands. There is now one, `python3 -m tools.tims_to_melo`, with a
subcommand per stage of the work, and the separate module entry points are
deprecated in favour of it.
"""

from __future__ import annotations

import subprocess
import sys

from tools.tims_to_melo.__main__ import CONVERT_FORMATS, SUBCOMMANDS, main


def test_the_pipeline_is_one_command_with_a_subcommand_per_stage() -> None:
    assert set(SUBCOMMANDS) == {"evidence", "convert", "dispose", "parity"}


def test_every_subcommand_states_what_it_does() -> None:
    for name, spec in SUBCOMMANDS.items():
        assert spec["help"], f"{name} has no help text"
        assert spec["entry"] is not None, f"{name} has no entry point"


def test_no_subcommand_reimplements_its_stage() -> None:
    """Each subcommand delegates; the rules live in one place, as before."""
    for name, spec in SUBCOMMANDS.items():
        module = spec["entry"].__module__
        assert module.startswith("tools.tims_to_melo."), (name, module)


def test_the_bare_command_lists_the_stages(capsys) -> None:
    assert main([]) == 2
    printed = capsys.readouterr()
    for name in SUBCOMMANDS:
        assert name in printed.out + printed.err


def test_an_unknown_subcommand_fails_rather_than_guessing() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "tools.tims_to_melo", "transmogrify"],
        capture_output=True, text=True,
    )
    assert result.returncode == 2
    assert result.stdout == ""
    assert result.stderr.startswith("usage: python3 -m tools.tims_to_melo ")
    assert "invalid choice: 'transmogrify'" in result.stderr


def test_convert_pops_a_leading_format_before_delegating(monkeypatch) -> None:
    received: list[list[str]] = []

    def fake(arguments: list[str]) -> int:
        received.append(arguments)
        return 0

    monkeypatch.setitem(CONVERT_FORMATS, "rock", fake)
    assert main(["convert", "--format", "rock", "--source-root", "scratch"]) == 0
    assert received == [["--source-root", "scratch"]]


def test_convert_pops_a_format_selector_in_standard_option_order(monkeypatch) -> None:
    received: list[list[str]] = []
    monkeypatch.setitem(
        CONVERT_FORMATS,
        "rock",
        lambda arguments: received.append(arguments) or 0,
    )

    assert main(
        ["convert", "--source-root", "scratch", "--format", "rock", "--help"]
    ) == 0
    assert received == [["--source-root", "scratch", "--help"]]


def test_convert_defaults_to_dcml_and_accepts_equals_syntax(monkeypatch) -> None:
    received: list[tuple[str, list[str]]] = []

    monkeypatch.setitem(
        CONVERT_FORMATS,
        "dcml",
        lambda arguments: received.append(("dcml", arguments)) or 0,
    )
    monkeypatch.setitem(
        CONVERT_FORMATS,
        "jht",
        lambda arguments: received.append(("jht", arguments)) or 0,
    )
    assert main(["convert", "--source-root", "corpus"]) == 0
    assert main(["convert", "--format=jht", "--source", "treebank.json"]) == 0
    assert received == [
        ("dcml", ["--source-root", "corpus"]),
        ("jht", ["--source", "treebank.json"]),
    ]


def test_convert_help_discovers_every_registered_format(monkeypatch, capsys) -> None:
    monkeypatch.setitem(CONVERT_FORMATS, "future", lambda _arguments: 0)

    assert main(["convert", "--help"]) == 0

    printed = capsys.readouterr()
    assert printed.err == ""
    assert printed.out.startswith("usage: python3 -m tools.tims_to_melo convert ")
    assert "--format" in printed.out
    assert "default: dcml" in printed.out
    for format_name in CONVERT_FORMATS:
        assert format_name in printed.out
    assert "--format FORMAT --help" in printed.out


def test_selected_format_help_is_still_delegated(monkeypatch) -> None:
    received: list[tuple[str, list[str]]] = []
    for format_name in CONVERT_FORMATS:
        monkeypatch.setitem(
            CONVERT_FORMATS,
            format_name,
            lambda arguments, name=format_name: (
                received.append((name, arguments)) or 0
            ),
        )

    for format_name in CONVERT_FORMATS:
        assert main(["convert", "--format", format_name, "--help"]) == 0

    assert received == [(format_name, ["--help"]) for format_name in CONVERT_FORMATS]


def test_format_selector_errors_use_unified_usage_and_exit_two() -> None:
    cases = (
        (["--format"], "expected one argument"),
        (["--format", "bogus"], "invalid choice: 'bogus'"),
        (["--format="], "invalid choice: ''"),
    )
    for arguments, diagnosis in cases:
        result = subprocess.run(
            [sys.executable, "-m", "tools.tims_to_melo", "convert", *arguments],
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 2
        assert result.stdout == ""
        assert result.stderr.startswith(
            "usage: python3 -m tools.tims_to_melo convert "
        )
        assert diagnosis in result.stderr


def test_convert_rejects_repeated_format_selectors() -> None:
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "tools.tims_to_melo",
            "convert",
            "--format",
            "rock",
            "--format",
            "jht",
            "--help",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 2
    assert result.stdout == ""
    assert result.stderr.startswith(
        "usage: python3 -m tools.tims_to_melo convert "
    )
    assert "--format may be specified only once" in result.stderr


def test_convert_rejects_abbreviated_format_selector() -> None:
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "tools.tims_to_melo",
            "convert",
            "--for",
            "rock",
            "--help",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 2
    assert result.stdout == ""
    assert result.stderr.startswith(
        "usage: python3 -m tools.tims_to_melo convert "
    )
    assert "unrecognized arguments: --for" in result.stderr


def test_delegated_help_uses_the_supported_command_names() -> None:
    for subcommand in ("evidence", "dispose", "parity"):
        result = subprocess.run(
            [sys.executable, "-m", "tools.tims_to_melo", subcommand, "--help"],
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0
        assert result.stdout.startswith(
            f"usage: python3 -m tools.tims_to_melo {subcommand} "
        )
        assert result.stderr == ""

    for format_name in CONVERT_FORMATS:
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "tools.tims_to_melo",
                "convert",
                "--format",
                format_name,
                "--help",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0
        expected_usage = (
            "usage: python3 -m tools.tims_to_melo convert "
            f"--format {format_name}"
        )
        assert result.stdout.startswith(expected_usage)
        assert result.stdout[len(expected_usage)] in (" ", "\n")
        assert result.stderr == ""


def test_hooktheory_is_a_registered_conversion_front_end() -> None:
    assert "hooktheory" in CONVERT_FORMATS


def test_the_module_entry_points_still_run_but_say_they_are_deprecated() -> None:
    """Every recorded reproduction command keeps working.

    The reports and the progress ledger cite `python3 -m
    tools.tims_to_melo.convert_dcml` by name. Breaking those would make the
    record unreproducible, so the old entry points stay and point at the new one.
    """
    replacements = {
        "dcml": "tools.tims_to_melo convert",
        "rock": "tools.tims_to_melo convert --format rock",
        "jht": "tools.tims_to_melo convert --format jht",
        "hooktheory": "tools.tims_to_melo convert --format hooktheory",
    }
    for format_name, replacement in replacements.items():
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                f"tools.tims_to_melo.convert_{format_name}",
                "--help",
            ],
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0
        assert "deprecated" in result.stderr.lower()
        assert replacement in result.stderr
