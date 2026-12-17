# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Cross-CLI behavior oracles for the incremental hardening campaign."""

from __future__ import annotations

import ast
import io
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from chord_normalizer import cli as normalizer_cli
from tools.tims_to_melo import (
    convert_dcml,
    convert_hooktheory,
    convert_jht,
    convert_rock,
)
from tools.tims_to_melo.__main__ import (
    CONVERT_FORMATS,
    SUBCOMMANDS,
    main as unified_main,
)


REPOSITORY = Path(__file__).resolve().parents[2]
NORMALIZER_SCRIPT = REPOSITORY / "tools" / "chord_normalizer" / "cli.py"

INPUT_LINES = (
    '{"token_id":"ok","mode":"Do-mode","notes_nGen":[-2,2,-1],'
    '"analytical_root_nGen":-2}\n'
    "not-json\n"
    '{"token_id":"tims","mode":"Do-mode","notes_nGen":[-2,2,-1],'
    '"tonic_nGen":-2}\n'
    "\n"
)

EXPECTED_RECORDS = (
    {
        "analytical_root_from": "stated",
        "analytical_root_nGen": -2,
        "candidates": [],
        "folds": 0,
        "melo_full": "Do5",
        "melo_identity": "Do5",
        "melo_result": "Named",
        "mode": "Do-mode",
        "notes_nGen": [-2, 2, -1],
        "shape_root_from": "notes",
        "token_id": "ok",
    },
    {
        "candidates": [],
        "detail": "line 2 is not JSON: Expecting value: line 1 column 1 (char 0)",
        "folds": 0,
        "melo_full": None,
        "melo_identity": None,
        "melo_result": "Unparseable",
    },
    {
        "candidates": [],
        "detail": (
            "ValueError: tonic_nGen is TiMS source evidence, not native MeloPresto "
            "chord input; translate it through chord_normalizer.adapter first"
        ),
        "folds": 0,
        "melo_full": None,
        "melo_identity": None,
        "melo_result": "Unparseable",
        "mode": "Do-mode",
        "notes_nGen": [-2, 2, -1],
        "token_id": "tims",
        "tonic_nGen": -2,
    },
)


def _normalizer(*arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(NORMALIZER_SCRIPT), *arguments],
        input=INPUT_LINES,
        capture_output=True,
        text=True,
        check=False,
    )


def _expected_stdout() -> str:
    return "".join(
        json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n"
        for record in EXPECTED_RECORDS
    )


def test_normalizer_stream_bytes_are_a_campaign_oracle() -> None:
    result = _normalizer()
    assert result.returncode == 0
    assert result.stdout == _expected_stdout()
    assert result.stderr == ""


def test_normalizer_summary_does_not_change_stream_bytes() -> None:
    result = _normalizer("--summary")
    assert result.returncode == 0
    assert result.stdout == _expected_stdout()
    assert result.stderr == '{"Named": 1, "Unparseable": 2, "folds": 0}\n'


def test_normalizer_summary_counts_each_record_before_the_stream_advances(
    monkeypatch,
    capsys,
) -> None:
    shared_record: dict[str, object] = {}

    def changing_stream(_lines):
        shared_record.update(melo_result="Named", folds=1)
        yield shared_record
        shared_record.clear()
        shared_record.update(melo_result="Unparseable", folds=2)
        yield shared_record

    monkeypatch.setattr(normalizer_cli, "run", changing_stream)
    assert normalizer_cli.main(["--summary"]) == 0
    printed = capsys.readouterr()
    assert json.loads(printed.err) == {
        "Named": 1,
        "Unparseable": 1,
        "folds": 3,
    }


def test_normalizer_main_characterizes_in_memory_stream_execution(
    monkeypatch,
) -> None:
    source = io.StringIO(INPUT_LINES)
    sink = io.StringIO()
    diagnostics = io.StringIO()
    monkeypatch.setattr(normalizer_cli.sys, "stdin", source)
    monkeypatch.setattr(normalizer_cli.sys, "stdout", sink)
    monkeypatch.setattr(normalizer_cli.sys, "stderr", diagnostics)

    assert normalizer_cli.main(["--summary"], prog="melo-chord-normalizer") == 0
    assert sink.getvalue() == _expected_stdout()
    assert diagnostics.getvalue() == (
        '{"Named": 1, "Unparseable": 2, "folds": 0}\n'
    )


def test_normalizer_module_front_door_runs_the_same_stream() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "tools.chord_normalizer"],
        input=INPUT_LINES,
        capture_output=True,
        text=True,
        check=False,
        cwd=REPOSITORY,
    )
    assert result.returncode == 0
    assert result.stdout == _expected_stdout()
    assert result.stderr == ""


def test_normalizer_module_help_names_the_supported_front_door() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "tools.chord_normalizer", "--help"],
        capture_output=True,
        text=True,
        check=False,
        cwd=REPOSITORY,
    )
    assert result.returncode == 0
    assert result.stdout.startswith("usage: python -m tools.chord_normalizer ")
    assert "JSON Lines input; default stdin" in result.stdout
    assert result.stderr == ""


def test_normalizer_types_non_object_json_and_continues_the_stream() -> None:
    valid = {
        "token_id": "after-invalid-values",
        "mode": "Do-mode",
        "notes_nGen": [-2, 2, -1],
        "analytical_root_nGen": -2,
    }
    result = subprocess.run(
        [sys.executable, "-m", "tools.chord_normalizer"],
        input='[]\n"text"\n7\ntrue\nnull\n' + json.dumps(valid) + "\n",
        capture_output=True,
        text=True,
        check=False,
        cwd=REPOSITORY,
    )
    assert result.returncode == 0
    records = [json.loads(line) for line in result.stdout.splitlines()]
    assert [record["melo_result"] for record in records] == [
        "Unparseable",
        "Unparseable",
        "Unparseable",
        "Unparseable",
        "Unparseable",
        "Named",
    ]
    assert [record["detail"] for record in records[:5]] == [
        "line 1 is a JSON array; expected an object",
        "line 2 is a JSON string; expected an object",
        "line 3 is a JSON number; expected an object",
        "line 4 is a JSON boolean; expected an object",
        "line 5 is JSON null; expected an object",
    ]
    assert records[-1]["token_id"] == "after-invalid-values"
    assert records[-1]["melo_full"] == "Do5"
    assert result.stderr == ""


def test_normalizer_refuses_to_overwrite_its_input(tmp_path: Path) -> None:
    corpus = tmp_path / "tokens.jsonl"
    original = INPUT_LINES.encode("utf-8")
    corpus.write_bytes(original)

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "tools.chord_normalizer",
            "--input",
            str(corpus),
            "--output",
            str(corpus),
        ],
        capture_output=True,
        text=True,
        check=False,
        cwd=REPOSITORY,
    )

    assert result.returncode == 2
    assert "--input and --output must be different files" in result.stderr
    assert corpus.read_bytes() == original

    alias = tmp_path / "output-alias.jsonl"
    alias.symlink_to(corpus)
    aliased_result = subprocess.run(
        [
            sys.executable,
            "-m",
            "tools.chord_normalizer",
            "--input",
            str(corpus),
            "--output",
            str(alias),
        ],
        capture_output=True,
        text=True,
        check=False,
        cwd=REPOSITORY,
    )
    assert aliased_result.returncode == 2
    assert corpus.read_bytes() == original

    hard_link = tmp_path / "output-hard-link.jsonl"
    hard_link.hardlink_to(corpus)
    hard_link_result = subprocess.run(
        [
            sys.executable,
            "-m",
            "tools.chord_normalizer",
            "--input",
            str(corpus),
            "--output",
            str(hard_link),
        ],
        capture_output=True,
        text=True,
        check=False,
        cwd=REPOSITORY,
    )
    assert hard_link_result.returncode == 2
    assert corpus.read_bytes() == original


def test_normalizer_reports_an_unopenable_destination_without_a_traceback(
    tmp_path: Path,
) -> None:
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "tools.chord_normalizer",
            "--output",
            str(tmp_path),
        ],
        input=INPUT_LINES,
        capture_output=True,
        text=True,
        check=False,
        cwd=REPOSITORY,
    )

    assert result.returncode == 2
    assert "cannot open output" in result.stderr
    assert "Traceback" not in result.stderr


def test_normalizer_stops_cleanly_when_a_pipe_consumer_closes(tmp_path: Path) -> None:
    corpus = tmp_path / "large.jsonl"
    corpus.write_text((INPUT_LINES.splitlines()[0] + "\n") * 20_000, encoding="utf-8")
    process = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "tools.chord_normalizer",
            "--input",
            str(corpus),
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        cwd=REPOSITORY,
    )
    assert process.stdout is not None
    assert process.stderr is not None
    assert process.stdout.readline()
    process.stdout.close()
    returncode = process.wait(timeout=10)
    stderr = process.stderr.read()

    assert returncode == 1
    assert stderr == ""


def test_normalizer_reports_a_midstream_output_failure_without_escaping(
    monkeypatch,
) -> None:
    class FullDestination(io.StringIO):
        def write(self, text: str) -> int:
            raise OSError(28, "No space left on device")

    source = io.StringIO(INPUT_LINES)
    diagnostics = io.StringIO()
    monkeypatch.setattr(normalizer_cli.sys, "stdin", source)
    monkeypatch.setattr(normalizer_cli.sys, "stdout", FullDestination())
    monkeypatch.setattr(normalizer_cli.sys, "stderr", diagnostics)

    assert normalizer_cli.main([], prog="melo-chord-normalizer") == 1
    assert diagnostics.getvalue() == (
        "melo-chord-normalizer: error: stream I/O failed: "
        "[Errno 28] No space left on device\n"
    )


def test_normalizer_reports_a_final_output_flush_failure_without_escaping(
    monkeypatch,
) -> None:
    class FlushFailingDestination:
        def __enter__(self) -> io.StringIO:
            return io.StringIO()

        def __exit__(self, *_exception) -> None:
            raise OSError(28, "No space left on device")

    def open_failing_destination(_path, *_arguments, **_keywords):
        return FlushFailingDestination()

    diagnostics = io.StringIO()
    monkeypatch.setattr(normalizer_cli.pathlib.Path, "open", open_failing_destination)
    monkeypatch.setattr(normalizer_cli.sys, "stdin", io.StringIO(INPUT_LINES))
    monkeypatch.setattr(normalizer_cli.sys, "stderr", diagnostics)

    assert normalizer_cli.main(
        ["--output", "destination.jsonl"],
        prog="melo-chord-normalizer",
    ) == 1
    assert diagnostics.getvalue() == (
        "melo-chord-normalizer: error: stream I/O failed: "
        "[Errno 28] No space left on device\n"
    )


def test_normalizer_does_not_escape_when_the_diagnostic_stream_fails(
    monkeypatch,
) -> None:
    class FullDiagnostics(io.StringIO):
        def write(self, text: str) -> int:
            raise OSError(28, "No space left on device")

    monkeypatch.setattr(normalizer_cli.sys, "stdin", io.StringIO(INPUT_LINES))
    monkeypatch.setattr(normalizer_cli.sys, "stdout", io.StringIO())
    monkeypatch.setattr(normalizer_cli.sys, "stderr", FullDiagnostics())

    assert normalizer_cli.main(
        ["--summary"],
        prog="melo-chord-normalizer",
    ) == 1


def test_normalizer_reports_a_closed_output_stream_without_escaping(
    monkeypatch,
) -> None:
    class ClosedDestination(io.StringIO):
        def write(self, text: str) -> int:
            raise ValueError("I/O operation on closed file")

    diagnostics = io.StringIO()
    monkeypatch.setattr(normalizer_cli.sys, "stdin", io.StringIO(INPUT_LINES))
    monkeypatch.setattr(normalizer_cli.sys, "stdout", ClosedDestination())
    monkeypatch.setattr(normalizer_cli.sys, "stderr", diagnostics)

    assert normalizer_cli.main([], prog="melo-chord-normalizer") == 1
    assert diagnostics.getvalue() == (
        "melo-chord-normalizer: error: stream I/O failed: "
        "I/O operation on closed file\n"
    )


def test_normalizer_does_not_escape_when_summary_stderr_is_closed(
    monkeypatch,
) -> None:
    class ClosedDiagnostics(io.StringIO):
        def write(self, text: str) -> int:
            raise ValueError("I/O operation on closed file")

    monkeypatch.setattr(normalizer_cli.sys, "stdin", io.StringIO(INPUT_LINES))
    monkeypatch.setattr(normalizer_cli.sys, "stdout", io.StringIO())
    monkeypatch.setattr(normalizer_cli.sys, "stderr", ClosedDiagnostics())

    assert normalizer_cli.main(
        ["--summary"],
        prog="melo-chord-normalizer",
    ) == 1


def test_normalizer_does_not_hide_an_unrelated_value_error(monkeypatch) -> None:
    def defective_run(_lines):
        raise ValueError("synthetic logic defect")
        yield

    monkeypatch.setattr(normalizer_cli, "run", defective_run)
    monkeypatch.setattr(normalizer_cli.sys, "stdin", io.StringIO(INPUT_LINES))
    monkeypatch.setattr(normalizer_cli.sys, "stdout", io.StringIO())
    monkeypatch.setattr(normalizer_cli.sys, "stderr", io.StringIO())

    with pytest.raises(ValueError, match="synthetic logic defect"):
        normalizer_cli.main([], prog="melo-chord-normalizer")


def test_normalizer_preserves_unicode_and_types_a_partial_final_line() -> None:
    valid = (
        '{"token_id":"unicode-♭","mode":"Do-mode",'
        '"notes_nGen":[-2,2,-1],"analytical_root_nGen":-2}'
    )
    result = subprocess.run(
        [sys.executable, "-m", "tools.chord_normalizer"],
        input=valid + '\n{"mode"',
        capture_output=True,
        text=True,
        check=False,
        cwd=REPOSITORY,
    )

    records = [json.loads(line) for line in result.stdout.splitlines()]
    assert result.returncode == 0
    assert records[0]["token_id"] == "unicode-♭"
    assert records[0]["melo_result"] == "Named"
    assert records[1]["melo_result"] == "Unparseable"
    assert records[1]["detail"].startswith("line 2 is not JSON:")
    assert result.stderr == ""


def test_normalizer_rejects_nonstandard_json_constants_and_continues() -> None:
    source = "\n".join(
        [
            '{"mode":"Do-mode","notes_nGen":[NaN]}',
            '{"mode":"Do-mode","notes_nGen":[Infinity]}',
            '{"mode":"Do-mode","notes_nGen":[-Infinity]}',
            '{"mode":"Do-mode","notes_nGen":[-2,2,-1],"analytical_root_nGen":-2}',
        ]
    )
    result = subprocess.run(
        [sys.executable, "-m", "tools.chord_normalizer"],
        input=source + "\n",
        capture_output=True,
        text=True,
        check=False,
        cwd=REPOSITORY,
    )

    records = [json.loads(line) for line in result.stdout.splitlines()]
    assert result.returncode == 0
    assert [record["melo_result"] for record in records] == [
        "Unparseable",
        "Unparseable",
        "Unparseable",
        "Named",
    ]
    assert [record["detail"] for record in records[:3]] == [
        "line 1 is not JSON: non-standard constant NaN",
        "line 2 is not JSON: non-standard constant Infinity",
        "line 3 is not JSON: non-standard constant -Infinity",
    ]
    assert result.stderr == ""


def test_normalizer_rejects_duplicate_json_keys_and_continues() -> None:
    source = "\n".join(
        [
            '{"mode":"Do-mode","mode":"La-mode","notes_nGen":[-2,2,-1]}',
            '{"metadata":{"source":"first","source":"second"},"mode":"Do-mode","notes_nGen":[-2,2,-1]}',
            '{"mode":"Do-mode","notes_nGen":[-2,2,-1],"analytical_root_nGen":-2}',
        ]
    )
    result = subprocess.run(
        [sys.executable, "-m", "tools.chord_normalizer"],
        input=source + "\n",
        capture_output=True,
        text=True,
        check=False,
        cwd=REPOSITORY,
    )

    records = [json.loads(line) for line in result.stdout.splitlines()]
    assert result.returncode == 0
    assert [record["melo_result"] for record in records] == [
        "Unparseable",
        "Unparseable",
        "Named",
    ]
    assert [record["detail"] for record in records[:2]] == [
        "line 1 is not JSON: duplicate object key 'mode'",
        "line 2 is not JSON: duplicate object key 'source'",
    ]
    assert result.stderr == ""


def test_normalizer_reports_invalid_utf8_input_without_a_traceback(
    tmp_path: Path,
) -> None:
    source = tmp_path / "invalid-utf8.jsonl"
    source.write_bytes(b"\xff\n")

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "tools.chord_normalizer",
            "--input",
            str(source),
        ],
        capture_output=True,
        text=True,
        check=False,
        cwd=REPOSITORY,
    )

    assert result.returncode == 1
    assert result.stdout == ""
    assert result.stderr.startswith(
        "python -m tools.chord_normalizer: error: input is not valid UTF-8: "
    )
    assert "Traceback" not in result.stderr


def test_normalizer_reports_unencodable_stdout_without_a_traceback(
    tmp_path: Path,
) -> None:
    source = tmp_path / "unicode.jsonl"
    source.write_text(
        '{"token_id":"unicode-♭","mode":"Do-mode",'
        '"notes_nGen":[-2,2,-1],"analytical_root_nGen":-2}\n',
        encoding="utf-8",
    )
    environment = dict(os.environ)
    environment["PYTHONIOENCODING"] = "ascii"

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "tools.chord_normalizer",
            "--input",
            str(source),
        ],
        capture_output=True,
        text=True,
        check=False,
        cwd=REPOSITORY,
        env=environment,
    )

    assert result.returncode == 1
    assert result.stdout == ""
    assert result.stderr.startswith(
        "python -m tools.chord_normalizer: error: output cannot encode Unicode: "
    )
    assert "Traceback" not in result.stderr


def test_normalizer_file_handoff_keeps_data_and_summary_separate(
    tmp_path: Path,
) -> None:
    source = tmp_path / "native-chords.jsonl"
    destination = tmp_path / "named-chords.jsonl"
    source.write_text(INPUT_LINES, encoding="utf-8")

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "tools.chord_normalizer",
            "--input",
            str(source),
            "--output",
            str(destination),
            "--summary",
        ],
        capture_output=True,
        text=True,
        check=False,
        cwd=REPOSITORY,
    )

    assert result.returncode == 0
    assert result.stdout == ""
    assert result.stderr == '{"Named": 1, "Unparseable": 2, "folds": 0}\n'
    assert destination.read_text(encoding="utf-8") == _expected_stdout()


def test_tims_evidence_does_not_silently_enter_the_native_stream() -> None:
    tims = {
        "token_id": "source-frame",
        "mode": "Do-mode",
        "notes_nGen": [-2, 2, -1],
        "tonic_nGen": -2,
    }
    native = {
        "token_id": "native-frame",
        "mode": "Do-mode",
        "notes_nGen": [-2, 2, -1],
        "analytical_root_nGen": -2,
    }
    result = subprocess.run(
        [sys.executable, "-m", "tools.chord_normalizer"],
        input=json.dumps(tims) + "\n" + json.dumps(native) + "\n",
        capture_output=True,
        text=True,
        check=False,
        cwd=REPOSITORY,
    )

    records = [json.loads(line) for line in result.stdout.splitlines()]
    assert result.returncode == 0
    assert [record["melo_result"] for record in records] == [
        "Unparseable",
        "Named",
    ]
    assert (
        "translate it through chord_normalizer.adapter first"
        in records[0]["detail"]
    )
    assert records[1]["melo_full"] == "Do5"
    assert result.stderr == ""


def test_unified_front_door_preserves_delegate_report_channels(
    monkeypatch,
    capsys,
) -> None:
    def report_stage(arguments: list[str]) -> int:
        assert arguments == ["--synthetic"]
        print('{"report": true}')
        print("synthetic diagnostic", file=sys.stderr)
        return 7

    monkeypatch.setitem(SUBCOMMANDS["dispose"], "entry", report_stage)
    assert unified_main(["dispose", "--synthetic"]) == 7
    printed = capsys.readouterr()
    assert printed.out == '{"report": true}\n'
    assert printed.err == "synthetic diagnostic\n"


@pytest.mark.parametrize(
    ("converter", "source_arguments"),
    [
        (convert_dcml, ["--source-root", "synthetic-source"]),
        (convert_rock, ["--source-root", "synthetic-source"]),
        (convert_jht, ["--source", "synthetic-source.json"]),
        (convert_hooktheory, ["--source", "synthetic-source.json.gz"]),
    ],
)
def test_converters_refuse_a_summary_that_overwrites_an_authority_partition(
    converter,
    source_arguments: list[str],
    monkeypatch,
    tmp_path: Path,
    capsys,
) -> None:
    authority = tmp_path / "authority"
    partition = authority / "data" / "chord-tokens.json"
    partition.parent.mkdir(parents=True)
    sentinel = b"canonical partition sentinel\n"
    partition.write_bytes(sentinel)
    monkeypatch.setattr(converter, "convert", lambda *_args, **_kwargs: {"synthetic": True})

    with pytest.raises(SystemExit) as exit_info:
        converter.main(
            [
                *source_arguments,
                "--authority-root",
                str(authority),
                "--summary-output",
                str(partition),
            ]
        )

    assert exit_info.value.code == 2
    assert partition.read_bytes() == sentinel
    printed = capsys.readouterr()
    assert printed.out == ""
    assert "--summary-output must not overwrite an authority partition" in printed.err


@pytest.mark.parametrize(
    ("converter", "source_kind", "source_name"),
    [
        (convert_dcml, "directory", "source-metadata.tsv"),
        (convert_rock, "directory", "source-song.txt"),
        (convert_jht, "file", "treebank.json"),
        (convert_hooktheory, "file", "hooktheory.json.gz"),
    ],
)
def test_converters_refuse_a_summary_that_overwrites_source_data(
    converter,
    source_kind: str,
    source_name: str,
    monkeypatch,
    tmp_path: Path,
    capsys,
) -> None:
    source = tmp_path / "source"
    if source_kind == "directory":
        source.mkdir()
        victim = source / source_name
        source_arguments = ["--source-root", str(source)]
    else:
        victim = source.with_name(source_name)
        source_arguments = ["--source", str(victim)]
    sentinel = b"source-data sentinel\n"
    victim.write_bytes(sentinel)
    monkeypatch.setattr(converter, "convert", lambda *_args, **_kwargs: {"synthetic": True})

    with pytest.raises(SystemExit) as exit_info:
        converter.main(
            [
                *source_arguments,
                "--authority-root",
                str(tmp_path / "authority"),
                "--summary-output",
                str(victim),
            ]
        )

    assert exit_info.value.code == 2
    assert victim.read_bytes() == sentinel
    printed = capsys.readouterr()
    assert printed.out == ""
    assert "--summary-output must not overwrite source data" in printed.err


@pytest.mark.parametrize(
    ("converter", "source_kind"),
    [
        (convert_dcml, "directory"),
        (convert_rock, "directory"),
        (convert_jht, "file"),
        (convert_hooktheory, "file"),
    ],
)
def test_converters_refuse_authority_output_that_overwrites_source_data(
    converter,
    source_kind: str,
    monkeypatch,
    tmp_path: Path,
    capsys,
) -> None:
    source_root = tmp_path / "source"
    authority = (
        source_root / "derived-authority"
        if source_kind == "directory"
        else tmp_path / "authority"
    )
    victim = authority / "data" / "chord-tokens.json"
    victim.parent.mkdir(parents=True)
    sentinel = b"source-data sentinel\n"
    victim.write_bytes(sentinel)
    source_arguments = (
        ["--source-root", str(source_root)]
        if source_kind == "directory"
        else ["--source", str(victim)]
    )

    def destructive_convert(_source, authority_root, **_kwargs):
        (authority_root / "data" / "chord-tokens.json").write_bytes(b"replaced\n")
        return {"synthetic": True}

    monkeypatch.setattr(converter, "convert", destructive_convert)

    with pytest.raises(SystemExit) as exit_info:
        converter.main(
            [
                *source_arguments,
                "--authority-root",
                str(authority),
                "--summary-output",
                str(tmp_path / "summary.json"),
            ]
        )

    assert exit_info.value.code == 2
    assert victim.read_bytes() == sentinel
    printed = capsys.readouterr()
    assert printed.out == ""
    assert "--authority-root must not overwrite source data" in printed.err


@pytest.mark.parametrize(
    ("converter", "source_arguments"),
    [
        (convert_dcml, ["--source-root", "synthetic-source"]),
        (convert_rock, ["--source-root", "synthetic-source"]),
        (convert_jht, ["--source", "synthetic-source.json"]),
        (convert_hooktheory, ["--source", "synthetic-source.json.gz"]),
    ],
)
def test_converter_report_broken_pipe_returns_one(
    converter,
    source_arguments: list[str],
    monkeypatch,
    tmp_path: Path,
) -> None:
    monkeypatch.setattr(converter, "convert", lambda *_args, **_kwargs: {"synthetic": True})

    def broken_print(*_args, **_kwargs) -> None:
        raise BrokenPipeError

    monkeypatch.setattr("builtins.print", broken_print)
    assert (
        converter.main(
            [
                *source_arguments,
                "--authority-root",
                str(tmp_path / "authority"),
                "--summary-output",
                str(tmp_path / "summary.json"),
            ]
        )
        == 1
    )


def test_unified_converter_contains_invalid_source_utf8(tmp_path: Path) -> None:
    source = tmp_path / "treebank.json"
    source.write_bytes(b"{\xff}\n")
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "tools.tims_to_melo",
            "convert",
            "--format",
            "jht",
            "--source",
            str(source),
            "--authority-root",
            str(tmp_path / "authority"),
            "--summary-output",
            str(tmp_path / "summary.json"),
        ],
        capture_output=True,
        text=True,
        check=False,
        cwd=REPOSITORY,
    )

    assert result.returncode == 1
    assert result.stdout == ""
    assert result.stderr == (
        "python3 -m tools.tims_to_melo convert --format jht: "
        "input is not valid UTF-8\n"
    )


def test_unified_converter_contains_invalid_source_json(tmp_path: Path) -> None:
    source = tmp_path / "treebank.json"
    source.write_text("{not json}\n", encoding="utf-8")
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "tools.tims_to_melo",
            "convert",
            "--format",
            "jht",
            "--source",
            str(source),
            "--authority-root",
            str(tmp_path / "authority"),
            "--summary-output",
            str(tmp_path / "summary.json"),
        ],
        capture_output=True,
        text=True,
        check=False,
        cwd=REPOSITORY,
    )

    assert result.returncode == 1
    assert result.stdout == ""
    assert result.stderr == (
        "python3 -m tools.tims_to_melo convert --format jht: "
        "input is not valid JSON\n"
    )


def test_research_readme_states_the_cli_composition_boundary() -> None:
    readme = (REPOSITORY / "research" / "tims_to_melopresto" / "README.md").read_text(
        encoding="utf-8"
    )
    assert "## CLI (Command-Line Interface) composition contract" in readme
    assert "stdout is a report, not a chord-record stream" in readme
    assert "tonic_nGen" in readme
    assert "chord_normalizer.adapter" in readme
    assert "must not be piped" in readme


def test_pure_normalizer_has_no_tims_to_melo_import() -> None:
    package = REPOSITORY / "tools" / "chord_normalizer"
    imported: set[str] = set()
    for path in package.rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module:
                imported.add(node.module)
    assert not any(name.startswith("tools.tims_to_melo") for name in imported)


def test_unified_pipeline_registries_are_the_campaign_oracle() -> None:
    assert tuple(SUBCOMMANDS) == ("evidence", "convert", "dispose", "parity")
    assert tuple(CONVERT_FORMATS) == ("dcml", "rock", "jht", "hooktheory")
