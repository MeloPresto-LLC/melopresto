# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""COMPATIBLE_SYNTHS.md is generated from the conformance records, never hand-edited."""
import re

import pytest

from tools import generate_compatible_synths as gen

LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")


def test_generation_is_deterministic():
    assert gen.generate() == gen.generate() == gen.generate()


def test_check_passes_on_the_committed_file():
    gen.check_output(gen.generate())


def test_check_fails_when_the_file_is_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(gen, "OUTPUT", tmp_path / "COMPATIBLE_SYNTHS.md")
    with pytest.raises(SystemExit, match="is missing"):
        gen.check_output(gen.generate())


def test_check_fails_on_a_stale_or_hand_edited_file(tmp_path, monkeypatch):
    stale = tmp_path / "COMPATIBLE_SYNTHS.md"
    content = gen.generate()
    stale.write_text(content.replace("Actuate 1", "Actuate 1, hand-edited"), encoding="utf-8")
    monkeypatch.setattr(gen, "OUTPUT", stale)
    with pytest.raises(SystemExit, match="stale"):
        gen.check_output(content)


def test_every_linked_profile_and_evidence_path_exists():
    content = gen.generate()
    local_links = [
        target
        for target in LINK_RE.findall(content)
        if not target.startswith("http://") and not target.startswith("https://")
    ]
    assert local_links, "expected at least one local profile/evidence link"
    for target in local_links:
        assert (gen.ROOT / target).is_file(), f"linked path does not exist: {target}"


def test_every_profile_is_represented_exactly_once():
    content = gen.generate()
    profiles = gen.load_profiles()
    assert profiles, "expected at least one receiver profile"
    for profile in profiles:
        assert content.count(profile["display_name"]) >= 1
        assert content.count(f"sdk/realtime-export/profiles/{profile['profile_id']}.json)") == 1


def test_no_row_invents_data_beyond_the_records():
    """Every value-carrying cell traces to a fixed, auditable table, not free text."""
    for profile in gen.load_profiles():
        carriers = gen.verified_pitch_carriers(profile["profile_id"], profile.get("facts", []), {})
        if carriers != "None confirmed by a microtuning fact in these records":
            for fragment in carriers.split("; "):
                assert fragment in {label for _, label in gen.BOOLEAN_CARRIERS} or any(
                    fragment.startswith(prefix) for prefix in ("Whole-plug-in pitch bend",)
                )
