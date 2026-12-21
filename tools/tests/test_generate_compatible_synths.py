# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""SYNTH_COMPATIBILITY.md is generated from the conformance records, never hand-edited."""
import re

import pytest

from tools import generate_compatible_synths as gen

LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")


def test_output_path_is_synth_compatibility():
    assert gen.OUTPUT == gen.ROOT / "SYNTH_COMPATIBILITY.md"
    assert gen.OUTPUT.is_file()


def test_generation_is_deterministic():
    assert gen.generate() == gen.generate() == gen.generate()


def test_check_passes_on_the_committed_file():
    gen.check_output(gen.generate())


def test_check_fails_when_the_file_is_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(gen, "OUTPUT", tmp_path / "SYNTH_COMPATIBILITY.md")
    with pytest.raises(SystemExit, match="is missing"):
        gen.check_output(gen.generate())


def test_check_fails_on_a_stale_or_hand_edited_file(tmp_path, monkeypatch):
    stale = tmp_path / "SYNTH_COMPATIBILITY.md"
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


def test_framing_intro_states_scope_and_uncertified_status():
    content = gen.generate()
    intro = content.split("## Receiver profiles", 1)[0]
    normalized = " ".join(intro.split())
    assert "MeloPresto™" in content
    assert "real-time pitch-export measurements only" in normalized
    assert "No synthesizer has yet passed the future **MeloPresto™ Synth Compatibility Test Suite**" in normalized
    assert "All synthesizers currently listed in this document are **Uncertified**" in normalized
    assert "current real-time pitch-export conformance harness only" in normalized
    assert re.search(r"\bwhole[\s-]+tone", content, re.IGNORECASE) is None


def test_hosted_conformance_entries_are_rendered_and_linked():
    content = gen.generate()
    hosted = gen.load_hosted_results()
    entries = hosted["entries"]
    assert len(entries) == 15

    assert "## Hosted Linux/Windows conformance (GitHub-hosted CI)" in content
    assert "(sdk/conformance/realtime-export/hosted-synth/README.md)" in content
    assert "(.github/workflows/synth-conformance-hosted.yml)" in content
    assert "(sdk/conformance/realtime-export/hosted-synth/hosted-results.json)" in content
    assert "What hosted CI proves:" in content
    assert "What hosted CI does not prove:" in content

    profile_ids = {p["profile_id"] for p in gen.load_profiles()}
    by_id = {entry["id"]: entry for entry in entries}

    for entry in entries:
        assert entry["synthesizer"] in content
        for runner in entry["runners"]:
            assert f"`{runner}`" in content
        for path in entry["evidence"]:
            assert (gen.ROOT / path).is_file(), f"hosted evidence missing: {path}"
        if entry["related_profile_id"] is not None:
            assert entry["related_profile_id"] in profile_ids

    # Key hosted entries explicitly required by version and runner matrix.
    assert by_id["js80p-4-1-1-vst3"]["runners"] == ["ubuntu-24.04", "windows-2025"]
    assert by_id["js80p-4-1-1-vst3"]["category"] == "vst3"
    assert by_id["helm-0-9-0-vst3"]["runners"] == ["windows-2025"]
    assert by_id["helm-0-9-0-vst3"]["category"] == "vst3"
    assert by_id["odin2-2-4-2-clap"]["synthesizer"] == "Odin 2 v2.4.2"
    assert by_id["odin2-2-4-2-clap"]["runners"] == ["ubuntu-24.04", "windows-2025"]

    # Ensure Helm's rendered row lists windows-2025 only, not ubuntu-24.04.
    helm_lines = [line for line in content.splitlines() if line.startswith("| Helm 0.9.0 |")]
    assert len(helm_lines) == 1
    assert "`windows-2025`" in helm_lines[0]
    assert "`ubuntu-24.04`" not in helm_lines[0]

    # Ensure Odin 2 2.4.1 remains distinct from hosted 2.4.2.
    assert "| Odin 2 (2.4.1, CLAP) |" in content
    assert "| Odin 2 v2.4.2 |" in content


def test_live_android_usb_midi_section_is_rendered_and_linked():
    content = gen.generate()
    usb_live = gen.load_android_usb_midi_mac_results()
    entries = usb_live["entries"]
    assert len(entries) >= 8

    assert "## Live Android USB-MIDI conformance (macOS synthesizers)" in content
    assert "(sdk/conformance/realtime-export/results/android-usb-midi-mac-synths.json)" in content
    assert "What live USB-MIDI proves:" in content
    assert "What live USB-MIDI does not prove:" in content

    for entry in entries:
        assert entry["synthesizer"] in content
        assert entry["format_host"] in content
        assert entry["measured_pitch_summary"] in content


def test_live_ios_usb_midi_section_is_rendered_and_linked():
    content = gen.generate()
    usb_live = gen.load_ios_usb_midi_mac_results()
    entries = usb_live["entries"]
    assert len(entries) >= 8

    assert "## Live iOS USB-MIDI conformance (macOS synthesizers)" in content
    assert "(sdk/conformance/realtime-export/results/ios-usb-midi-mac-synths.json)" in content
    assert "What live USB-MIDI proves:" in content
    assert "What live USB-MIDI does not prove:" in content

    for entry in entries:
        assert entry["synthesizer"] in content
        assert entry["format_host"] in content
        assert entry["measured_pitch_summary"] in content


def test_non_failure_statuses_never_render_as_fail():
    content = gen.generate()
    # Non-failure status keys must map to explicit non-FAIL labels.
    for key in ("not_applicable", "requires_named_profile", "mac_control_pass", "mac_control_solo_pass"):
        label = gen.LIVE_STATUS_LABELS[key]
        assert "FAIL" not in label.upper()

    # Check rendered rows in both live USB-MIDI tables (Android + iOS = 2 each).
    js80p_blank_rows = 0
    obxf_generic_rows = 0
    obxf_control_rows = 0
    js80p_control_rows = 0
    for line in content.splitlines():
        if "| JS80P 4 | VST3 (Carla 2.5.10 on JACK, default Blank patch) |" in line:
            js80p_blank_rows += 1
            assert "Not applicable (third-party default) — measured" in line
            assert "| FAIL" not in line
        if "| OB-Xf Nightly 1.1 | CLAP (live JACK CLAP host) | LegacyMidi1Mpe / generic MPE" in line:
            obxf_generic_rows += 1
            assert "Requires named profile — measured" in line
            assert "| FAIL" not in line
        if "| OB-Xf Nightly 1.1 | CLAP (live JACK CLAP host, Mac-side control" in line:
            obxf_control_rows += 1
            assert "PASS (Mac-side control) — measured" in line
        if "| JS80P 4 | VST3 (Carla 2.5.10 on JACK, js80p-melo-mpe.js80p preset, Mac-side control" in line:
            js80p_control_rows += 1
            assert "Solos PASS, chord not passed (Mac-side control) — measured" in line
    assert js80p_blank_rows == 2
    assert obxf_generic_rows == 2
    assert obxf_control_rows == 2
    assert js80p_control_rows == 2

    # OB-Xf MIDI-port profile row must appear in the receiver profiles table.
    assert "| OB-Xf nightly on a MIDI port | MIDI port |" in content
    assert "(sdk/realtime-export/profiles/ob-xf-nightly-midi-port.json)" in content
    assert "(sdk/conformance/realtime-export/evidence/ob-xf-midi-port.md)" in content



