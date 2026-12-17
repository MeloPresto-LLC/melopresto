# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""The notices of the AAP (Audio Plugins For Android) host library that a MeloPresto Jammer package carries."""
import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import stage_jammer_aap_notices as stage  # noqa: E402


def test_the_repository_texts_are_the_recorded_ones(tmp_path):
    staged = stage.stage(stage.SOURCE, tmp_path / "notices")
    assert sorted(path.name for path in staged.iterdir()) == ["aap-core-LICENSE.txt", "cmidi2-LICENSE.txt", "sources.json"]
    core = (staged / "aap-core-LICENSE.txt").read_text()
    assert core.startswith("Copyright (c) 2019-* Audio Plugins For Android developers")
    assert "Permission is hereby granted, free of charge" in core
    assert (staged / "cmidi2-LICENSE.txt").read_text().startswith("Copyright (c) 2020 Atsushi Eno")


def test_the_record_names_the_library_the_app_is_built_against():
    record = json.loads((stage.SOURCE / "sources.json").read_text())
    gradle = (ROOT / "sdk/examples/melopresto-jammer-kotlin/build.gradle.kts").read_text()
    assert record["library_sha256"] in gradle


def test_a_changed_text_is_refused(tmp_path):
    source = tmp_path / "source"
    shutil.copytree(stage.SOURCE, source)
    text = source / "aap-core-LICENSE.txt"
    text.write_text(text.read_text().replace("2019", "2020"))
    with pytest.raises(SystemExit) as refusal:
        stage.stage(source, tmp_path / "notices")
    assert "aap-core-LICENSE.txt" in str(refusal.value)
    assert not (tmp_path / "notices" / "aap").exists()


def test_a_missing_text_is_refused(tmp_path):
    source = tmp_path / "source"
    shutil.copytree(stage.SOURCE, source)
    (source / "cmidi2-LICENSE.txt").unlink()
    with pytest.raises(SystemExit) as refusal:
        stage.stage(source, tmp_path / "notices")
    assert "cmidi2-LICENSE.txt" in str(refusal.value)
