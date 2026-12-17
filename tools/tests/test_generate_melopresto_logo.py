# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""The logo of the MeloPresto Music System carries the version as its subscript.

Needs the Rust toolchain (the geometry comes from the Kernel through
`melo-api`) and Roboto Medium from the Android SDK; skipped where the font is
absent.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location("logo", ROOT / "tools/generate_melopresto_logo.py")
logo = importlib.util.module_from_spec(SPEC)
sys.modules["logo"] = logo
SPEC.loader.exec_module(logo)


def font_or_skip() -> Path:
    try:
        return logo.find_font(None)
    except SystemExit:
        pytest.skip("Roboto-Medium.ttf is not in the Android SDK on this machine")


def test_version_zero_is_mp_subscript_zero():
    design = logo.Design(logo.kernel_geometry(0), font_or_skip())
    assert design.label == "Mp₀"
    assert "version 0" in design.svg("square")


def test_a_later_version_changes_only_the_label():
    font = font_or_skip()
    first, later = logo.Design(logo.kernel_geometry(0), font), logo.Design(logo.kernel_geometry(12), font)
    assert later.label == "Mp₁₂"
    assert later.outline_path == first.outline_path
    assert later.label_path != first.label_path


def test_the_app_resources_match_version_zero():
    design = logo.Design(logo.kernel_geometry(0), font_or_skip())
    for name, text in logo.android_resources(design).items():
        assert (logo.APP_RES / name).read_text(encoding="utf-8") == text, name


def test_a_negative_version_is_refused():
    with pytest.raises(Exception):
        logo.kernel_geometry(-1)


def test_iphone_app_packages_a_full_size_opaque_icon():
    import json
    import struct

    ios = ROOT / "sdk/examples/melopresto-jammer-kotlin/iosApp"
    project = (ios / "Project.yml").read_text()
    assert "- path: Assets.xcassets" in project
    assert "ASSETCATALOG_COMPILER_APPICON_NAME: AppIcon" in project
    catalog = ios / "Assets.xcassets/AppIcon.appiconset"
    images = json.loads((catalog / "Contents.json").read_text())["images"]
    image = next(i for i in images if i["platform"] == "ios" and i["idiom"] == "universal")
    assert image["size"] == "1024x1024"
    png = (catalog / image["filename"]).read_bytes()
    assert png.startswith(b"\x89PNG\r\n\x1a\n")
    assert struct.unpack(">IIBB", png[16:26]) == (1024, 1024, 8, 2)  # RGB, no alpha
