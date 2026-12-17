# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Tests of the AAP (Audio Plugins For Android) measuring tool.

The expected UMP (Universal MIDI Packet) words are written out by hand from
the MIDI 1.0, MPE (MIDI Polyphonic Expression) and MIDI 2.0 specifications.
The analysis tests use synthetic recordings whose onset and pitch are known.

Run: python -m pytest sdk/conformance/realtime-export/android-aap -q
"""
import json
import os
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent))

import aap_analyze  # noqa: E402
import aap_claims  # noqa: E402
import aap_plan  # noqa: E402
import aap_ump  # noqa: E402
import run_part2_e2e as e2e  # noqa: E402

SR = 48000


def sine(hz, seconds, amplitude=0.5):
    t = np.arange(int(seconds * SR)) / SR
    return amplitude * np.sin(2 * np.pi * hz * t)


# --- UMP words, by hand from the specifications ---------------------------

def test_midi1_note_on_and_off_in_ump():
    # Message type 2, group 0, status 0x9, channel 0, key 60 (0x3C), velocity 100 (0x64).
    assert aap_ump.midi1_note_on(0, 60, 100) == [0x20903C64]
    # Status 0x8, channel 3, key 69 (0x45), velocity 0.
    assert aap_ump.midi1_note_off(3, 69) == [0x20834500]


def test_midi1_pitch_bend_is_least_significant_byte_first():
    # 14-bit value 8245 = 64 * 128 + 53: least significant 7 bits 53 (0x35), most significant 64 (0x40).
    assert aap_ump.midi1_pitch_bend(1, 8245) == [0x20E13540]
    # Centre is 8192: 0x00, 0x40.
    assert aap_ump.midi1_pitch_bend(0, 8192) == [0x20E00040]


def test_bend14_for_cents():
    # 31 cents of a 48-semitone range: 8192 + round(0.31 / 48 * 8192) = 8192 + 53.
    assert aap_ump.bend14_for_cents(31.0, 48) == 8245
    # 31 cents of a 2-semitone range: 8192 + round(0.31 / 2 * 8192) = 8192 + 1270.
    assert aap_ump.bend14_for_cents(31.0, 2) == 9462
    assert aap_ump.bend14_for_cents(0.0, 48) == 8192
    # The cents a 14-bit value stands for, so a report can state what was really sent.
    assert abs(aap_ump.cents_of_bend14(8245, 48) - 31.0547) < 1e-3


def test_mpe_configuration_message_lower_zone():
    # RPN (Registered Parameter Number) 6 on channel 0 with 15 member channels:
    # controller 101 = 0, controller 100 = 6, controller 6 = 15.
    assert aap_ump.mpe_configuration(15) == [0x20B06500, 0x20B06406, 0x20B0060F]
    # RPN 0 (pitch bend range) on channel 1 set to 48 (0x30) semitones.
    assert aap_ump.midi1_rpn(1, 0, 0, 48) == [0x20B16500, 0x20B16400, 0x20B10630]


def test_midi2_note_on_plain_and_with_pitch_attribute():
    # Message type 4, status 0x9, channel 0, note 60, attribute type 0; velocity 0xC000, attribute 0.
    assert aap_ump.midi2_note_on(0, 60, 0xC000) == [0x40903C00, 0xC0000000]
    # Attribute type 3 is Pitch 7.9: 7 bits of semitone and 9 bits of fraction.
    # 60.31 semitones: 60 << 9 = 0x7800, round(0.31 * 512) = 159 = 0x9F.
    assert aap_ump.midi2_note_on(0, 60, 0xC000, pitch_semitones=60.31) == [0x40903C03, 0xC000789F]
    assert aap_ump.midi2_note_off(0, 60) == [0x40803C00, 0x00000000]


def test_midi2_per_note_pitch_bend():
    # Status 0x6, channel 2, note 69 (0x45); centre is 0x80000000.
    assert aap_ump.midi2_per_note_pitch_bend(2, 69, 0.0) == [0x40624500, 0x80000000]
    # +31 cents of a 48-semitone range: 0x80000000 + round(0.31 / 48 * 2**31) = 0x80000000 + 13869165.
    assert aap_ump.midi2_per_note_pitch_bend(2, 69, 31.0) == [0x40624500, 0x80000000 + 13869165]


def test_midi2_registered_per_note_controller_pitch_7_25():
    # Status 0x0, note 60, registered per-note controller 3 (Pitch 7.25):
    # 7 bits of semitone and 25 bits of fraction. 60.5 semitones = 60 << 25 | 1 << 24.
    assert aap_ump.midi2_per_note_pitch_7_25(0, 60, 60.5) == [0x40003C03, (60 << 25) | (1 << 24)]


def test_midi2_channel_pitch_bend_and_registered_controller():
    # Status 0xE, channel 1, +31 cents of 48 semitones.
    assert aap_ump.midi2_pitch_bend(1, 31.0, 48) == [0x40E10000, 0x80000000 + 13869165]
    # Registered controller (status 0x2), bank 0, index 6, on channel 0; a 7-bit
    # value 15 sits in the top 7 bits of the 32-bit data word: 15 << 25.
    assert aap_ump.midi2_rpn(0, 0, 6, 15 << 25) == [0x40200006, 0x1E000000]


def test_words_to_bytes_native_order_and_whole_packets():
    data = aap_ump.words_to_bytes([0x20903C64, 0x40903C00, 0xC0000000])
    assert len(data) == 12
    assert int.from_bytes(data[0:4], sys.byteorder) == 0x20903C64
    assert aap_ump.is_whole_packets([0x20903C64, 0x40903C00, 0xC0000000])
    assert not aap_ump.is_whole_packets([0x40903C00])  # half of a 64-bit packet


# --- the measurement plan ---------------------------------------------------

def test_pitch_plan_covers_note_set_and_releases_every_note():
    plan = aap_plan.pitch_plan("example.package")
    assert plan["sample_rate"] == SR and plan["block_frames"] == 256
    carriers = {case["carrier"] for case in plan["cases"]}
    assert {"midi1_notes", "mpe_mcm_bend_before", "mpe_mcm_bend_after", "mpe_nomcm_bend_before",
            "mpe_nomcm_bend_after", "midi2_note_pitch_attribute", "midi2_per_note_bend_before",
            "midi2_per_note_bend_after", "midi2_per_note_pitch_7_25"} <= carriers
    for case in plan["cases"]:
        kinds = [segment["kind"] for segment in case["segments"]]
        for kind in ("plain", "offset", "pair", "held_change"):
            assert kinds.count(kind) == 3, (case["carrier"], kind)  # three octaves
        if case["carrier"] == "mpe_mcm_rpn0_bend_after":
            # The configuration message, then the range on channels 1 and 2, before any note.
            assert case["events"][0] == {"block": 0, "words": [0x20B06500, 0x20B06406, 0x20B0060F,
                                                              0x20B16500, 0x20B16400, 0x20B10630,
                                                              0x20B26500, 0x20B26400, 0x20B20630]}
        blocks = [event["block"] for event in case["events"]]
        assert blocks == sorted(blocks)
        assert blocks[-1] < case["duration_blocks"]
        for event in case["events"]:
            assert aap_ump.is_whole_packets(event["words"])
            assert all(0 <= word <= 0xFFFFFFFF for word in event["words"])
        ons, offs = aap_plan.count_note_ons_and_offs(case["events"])
        assert ons == offs and ons >= 15


def test_pitch_plan_can_name_a_preset():
    plan = aap_plan.pitch_plan("example.package", preset_index=7)
    assert all(case["preset_index"] == 7 for case in plan["cases"])
    assert all("preset_index" not in case for case in aap_plan.pitch_plan("example.package")["cases"])
    assert aap_plan.presets_plan("example.package")["cases"][0]["list_presets"] is True


def test_pitch_plan_intended_cents():
    plan = aap_plan.pitch_plan("example.package")
    case = next(c for c in plan["cases"] if c["carrier"] == "mpe_mcm_bend_before")
    by_kind = {}
    for segment in case["segments"]:
        by_kind.setdefault(segment["kind"], segment)
    assert by_kind["plain"]["intended_cents"] == [0.0]
    assert by_kind["offset"]["intended_cents"] == [31.0]
    assert by_kind["pair"]["intended_cents"] == [-31.0, 50.0]
    assert by_kind["held_change"]["intended_cents"] == [0.0]
    assert by_kind["held_change"]["intended_cents_late"] == [40.0]


def test_timing_plan_run_sizes():
    plan = aap_plan.timing_plan("example.package", long_seconds=600)
    names = [case["name"] for case in plan["cases"]]
    assert names == ["timing_isolated", "timing_fast_1", "timing_fast_2", "timing_fast_3", "timing_long"]
    by_name = {case["name"]: case for case in plan["cases"]}
    assert all(case["mode"] == "realtime" for case in plan["cases"])
    assert len(by_name["timing_isolated"]["onsets"]) == 50
    for name in ("timing_fast_1", "timing_fast_2", "timing_fast_3"):
        onsets = by_name[name]["onsets"]
        assert len([o for o in onsets if not o["warm_up"]]) == 200
        gaps = np.diff([o["block"] for o in onsets]) * 256 / SR
        assert abs(float(np.mean(gaps)) - 0.125) < 0.006  # eight onsets a second
    assert len(by_name["timing_long"]["onsets"]) >= 4700
    for onset in by_name["timing_long"]["onsets"][:20]:
        assert 0.0 <= onset["phase"] < 1.0


# --- analysis of recordings -------------------------------------------------

def test_measured_cents_of_a_known_tone():
    key_hz = 440.0 * 2 ** ((60 - 69) / 12)
    x = sine(key_hz * 2 ** (31.0 / 1200), 0.6)
    observed = aap_analyze.peaks_near(x, key_hz, SR)
    assert len(observed) == 1 and abs(observed[0] - 31.0) < 0.05


def test_two_notes_on_one_key_are_told_apart():
    key_hz = 220.0
    x = sine(key_hz * 2 ** (-31.0 / 1200), 1.6) + sine(key_hz * 2 ** (50.0 / 1200), 1.6)
    observed = aap_analyze.peaks_near(x, key_hz, SR, n=2)
    assert len(observed) == 2
    assert abs(observed[0] + 31.0) < 0.5 and abs(observed[1] - 50.0) < 0.5


def test_silence_has_no_pitch():
    assert aap_analyze.peaks_near(np.zeros(SR), 440.0, SR) == []


def test_first_sounding_sample_of_a_known_onset():
    x = np.concatenate([np.zeros(12345), sine(440.0, 0.2, 0.3)[1:]])
    assert aap_analyze.first_sounding_sample(x, start=0) == 12345
    assert aap_analyze.first_sounding_sample(np.zeros(1000), start=0) is None
    # Searching from a later start skips what sounded before it.
    y = np.concatenate([sine(440.0, 0.05, 0.3), np.zeros(5000), sine(440.0, 0.05, 0.3)[1:]])
    assert aap_analyze.first_sounding_sample(y, start=3000) == 2400 + 5000


def test_release_level_in_decibels():
    x = np.concatenate([sine(440.0, 1.0, 0.5), np.zeros(SR)])
    level = aap_analyze.release_db(x, sustain=(int(0.3 * SR), int(0.9 * SR)), tail=(int(1.6 * SR), int(1.9 * SR)))
    assert level <= -100.0
    y = sine(440.0, 2.0, 0.5)  # a note that never stops
    assert aap_analyze.release_db(y, sustain=(int(0.3 * SR), int(0.9 * SR)), tail=(int(1.6 * SR), int(1.9 * SR))) > -1.0


def test_onset_times_from_block_stamps():
    # Blocks of 256 frames; block n starts processing at start[n] and returns at end[n] (nanoseconds).
    start = np.arange(10) * 5_333_333
    end = start + 400_000
    # An event submitted at 1.0 ms that entered block 1, first sounding 300 frames
    # after that block's first frame, lies in block 2: heard by the host at end[2].
    time_ms = aap_analyze.submit_to_sound_ms(submit_ns=1_000_000, event_block=1, onset_frames=300,
                                             block_frames=256, block_end_ns=end)
    assert abs(time_ms - (end[2] - 1_000_000) / 1e6) < 1e-9


def test_timing_statistics():
    values = list(range(1, 101))  # 1..100 ms
    stats = aap_analyze.timing_stats(values)
    assert stats["count"] == 100 and stats["worst"] == 100
    assert abs(stats["median"] - 50.5) < 1e-9
    assert abs(stats["p95"] - 95.05) < 1e-6 and abs(stats["p99"] - 99.01) < 1e-6
    assert stats["median_ci95"][0] <= stats["median"] <= stats["median_ci95"][1]


def test_note_presence_by_alternating_keys():
    # Two alternating keys; the third note is missing from the recording.
    keys = [57, 76, 57, 76]
    parts = []
    for index, key in enumerate(keys):
        hz = 440.0 * 2 ** ((key - 69) / 12)
        tone = sine(hz, 0.06) if index != 2 else np.zeros(int(0.06 * SR))
        parts += [tone, np.zeros(int(0.065 * SR))]
    x = np.concatenate(parts)
    starts = [i * int(0.125 * SR) for i in range(4)]
    present = aap_analyze.notes_present(x, SR, starts, keys, int(0.06 * SR))
    assert present == [True, True, False, True]


# --- claims against measurements ---------------------------------------------

def test_claims_are_checked_against_the_measurements():
    summary = {"apps": {"app": {"pitch": {"verdicts": {
        "carrier_a": {"plain": 0.0, "offset": 0.06, "pair": 0.2, "held_change": 0.16, "followed": True},
        "carrier_b": {"plain": 0.0, "offset": 31.0, "pair": None, "held_change": 40.0, "followed": False}}}}}}

    def claims(carrier, note_set, shows):
        return {"profiles": [{"profile_id": "p", "measured_app": "app", "facts": [
            {"domain": "microtuning", "key": "k", "value": shows,
             "evidence": [{"carrier": carrier, "note_set": note_set, "shows": shows}]}]}]}

    assert aap_claims.failures(claims("carrier_a", "pair", True), summary) == []
    assert aap_claims.failures(claims("carrier_b", "offset", False), summary) == []
    assert aap_claims.failures(claims("carrier_b", "pair", False), summary) == []  # one pitch where two were meant
    assert len(aap_claims.failures(claims("carrier_b", "offset", True), summary)) == 1
    assert len(aap_claims.failures(claims("carrier_a", "pair", False), summary)) == 1
    assert len(aap_claims.failures(claims("carrier_c", "pair", True), summary)) == 1
    # A readiness case may stand as evidence, and a named pitch run other than the first.
    summary["apps"]["app"]["ready"] = {"cases": {"ready_note": {"sounds": True}}}
    summary["apps"]["app"]["pitch_preset_3"] = summary["apps"]["app"]["pitch"]
    ready = {"profiles": [{"profile_id": "p", "measured_app": "app", "facts": [
        {"domain": "protocols", "key": "k", "value": True, "evidence": [{"ready_case": "ready_note", "shows": True}]}]}]}
    assert aap_claims.failures(ready, summary) == []
    named = claims("carrier_a", "pair", True)
    named["profiles"][0]["facts"][0]["evidence"][0]["run"] = "pitch_preset_3"
    assert aap_claims.failures(named, summary) == []
    named["profiles"][0]["facts"][0]["evidence"][0]["run"] = "pitch_preset_9"
    assert len(aap_claims.failures(named, summary)) == 1


def test_a_claim_names_the_build_the_record_holds():
    # The host library's listing in the record states the package and the plug-in identifier.
    summary = {"apps": {"app": {"discovery": {"package": "org.example.app", "plugins": [{"plugin_id": "id-1"}]},
                                "ready": {"cases": {"ready_note": {"sounds": True}}}}}}

    def claims(package, plugin_id):
        return {"profiles": [{"profile_id": "p", "measured_app": "app", "plugin": {"package": package, "plugin_id": plugin_id},
                              "facts": [{"domain": "protocols", "key": "k", "value": True,
                                         "evidence": [{"ready_case": "ready_note", "shows": True}]}]}]}

    assert aap_claims.failures(claims("org.example.app", "id-1"), summary) == []
    assert len(aap_claims.failures(claims("org.example.other", "id-1"), summary)) == 1
    assert len(aap_claims.failures(claims("org.example.app", "id-2"), summary)) == 1


# --- receiver profiles from the claims ----------------------------------------

JAMMER_BUILD = Path(__file__).resolve().parents[3] / "examples/melopresto-jammer-kotlin/app/build.gradle.kts"
SYNTH_IN_JAMMER = "melopresto-synth-in-jammer-0-1"


def jammer_version():
    """MeloPresto Jammer's versionName and versionCode, as its app build states them."""
    return _generator().jammer_version()


def test_the_profile_of_melopresto_synth_in_jammer_was_measured_on_the_version_jammer_builds():
    """MeloPresto Synth ships inside MeloPresto Jammer's package, so its AAP identity is Jammer's package and version.

    A receiver profile matches exactly the build that was measured: when Jammer's version changes, the plug-in
    must be measured again and its profile regenerated, or the selection stops recognising it."""
    name, code = jammer_version()
    claims = json.loads((Path(__file__).parent / "part1-claims.json").read_text())
    claim = next(claim for claim in claims["profiles"] if claim["profile_id"] == SYNTH_IN_JAMMER)
    plugin = claim["plugin"]
    profile = json.loads((Path(__file__).resolve().parents[3] / "realtime-export/profiles" / f"{SYNTH_IN_JAMMER}.json").read_text())
    measured = (plugin["version_name"], plugin["version_code"])
    assert plugin["package"] == "com.melopresto.jammer" and plugin["plugin_id"] == "urn:org.melopresto/synth"
    assert measured == (name, code) and profile["endpoint_match"]["firmware_prefix"] == f"{name} ({code})", (
        f"MeloPresto Jammer now builds version {name} ({code}), but MeloPresto Synth inside it was measured on "
        f"{measured[0]} ({measured[1]}) (profile {SYNTH_IN_JAMMER}, firmware {profile['endpoint_match']['firmware_prefix']}). "
        + _generator().ROUTE)


SYNTH_PLUGIN_BUILD = Path(__file__).resolve().parents[3] / "examples/melopresto-jammer-kotlin/synth-plugin/build.gradle.kts"


def _closure_tool():
    sys.path.insert(0, str(Path(__file__).resolve().parents[4] / "tools"))
    import rust_source_closure
    return rust_source_closure


def _synth_claim_plugin():
    claims = json.loads((Path(__file__).parent / "part1-claims.json").read_text())
    return next(claim for claim in claims["profiles"] if claim["profile_id"] == SYNTH_IN_JAMMER)["plugin"]


def test_the_source_digest_of_melopresto_synth_is_stable_and_covers_its_closure():
    """The digest the claim records (tools/rust_source_closure.py synth-digest, which MeloPresto Jammer's
    packaging also runs) is the same on every call, is taken over every source folder of the plug-in's
    closure and its extra sources, and the claim states one. Whether the sources now are the measured ones
    is not checked here: see test_melopresto_synth_was_measured_on_the_sources_now."""
    import re
    tool = _closure_tool()
    meta = tool.metadata()
    assert tool.synth_digest(meta) == tool.synth_digest(meta)
    roots = tool.paths(tool.SYNTH_PACKAGE, tool.SYNTH_EXTRA, meta)
    files = tool.files(roots)
    for root in roots:
        if Path(root).is_dir() and any(path.is_file() for path in Path(root).iterdir()):
            assert any(Path(root) in path.parents for path in files), f"no source of {root} is in the digest"
    assert re.fullmatch(r"[0-9a-f]{64}", _synth_claim_plugin().get("source_digest") or ""), "the claim states no source_digest"
    plugin_build = SYNTH_PLUGIN_BUILD.read_text()
    assert 'load(file("../iosApp/ReleaseVersion.xcconfig").reader())' in plugin_build
    assert 'getProperty("MARKETING_VERSION").trim()' in plugin_build


@pytest.mark.skipif(os.environ.get("MELO_CHECK_SYNTH_SOURCES") != "1",
                    reason="compares the measured sources with the sources now; run with MELO_CHECK_SYNTH_SOURCES=1")
def test_melopresto_synth_was_measured_on_the_sources_now():
    """The release gate's comparison, for a human: the claim's source digest is the digest of the sources now.
    MELO_CHECK_SYNTH_SOURCES=1 python -m pytest sdk/conformance/realtime-export/android-aap/test_android_aap.py -k sources_now"""
    now = _closure_tool().synth_digest()
    measured = _synth_claim_plugin().get("source_digest")
    assert measured == now, (
        f"MeloPresto Synth's sources have changed since profile {SYNTH_IN_JAMMER} was measured (digest {measured}, now {now}). "
        + _generator().ROUTE)


def test_no_claim_or_profile_names_the_retired_separate_plug_in_app():
    claims = (Path(__file__).parent / "part1-claims.json").read_text()
    profiles = Path(__file__).resolve().parents[3] / "realtime-export/profiles"
    assert "org.melopresto.synth.aap" not in claims
    assert len(list(profiles.glob("*.json"))) > 20
    assert not [path.name for path in profiles.glob("*.json") if "org.melopresto.synth.aap" in path.read_text()]

def _generator():
    sys.path.insert(0, str(Path(__file__).parent.parent / "probe"))
    import probe_to_facts
    return probe_to_facts


def test_the_stored_claims_make_one_profile_per_measured_build():
    facts, profiles = _generator().build_aap()
    assert sorted(profiles) == ["dexed-aap-0-9", "melopresto-singer-in-jammer-0-1", "melopresto-synth-in-jammer-0-1", "ob-xf-aap-0-9",
                                "odin2-aap-0-9", "surge-xt-aap-0-9"]
    # MeloPresto Singer, the second plug-in of the same library and package: MeloPresto Support, 32 voices.
    singer = profiles["melopresto-singer-in-jammer-0-1"]
    assert singer["endpoint_match"]["stable_id_prefix"] == "com.melopresto.jammer/urn:org.melopresto/singer"
    assert singer["category"] == "melo_compatible" and singer["voice_count"] == 32
    assert {(fact["domain"], fact["key"]): fact["value"] for fact in singer["facts"]} == {
        ("protocols", "aap_midi_ump"): True, ("protocols", "midi2"): True, ("microtuning", "melo_native_midi2"): True}
    surge = profiles["surge-xt-aap-0-9"]
    # The build is known by its package and plug-in identifier, and by the package's version name and code.
    assert surge["endpoint_match"] == {"stable_id_prefix": "org.androidaudioplugin.ports.juce.surge_xt/aap-juce-surge-xt",
                                       "firmware_prefix": "1.0.0 (60)", "route_prefix": "aap"}
    assert surge["schema_version"] == "melo-receiver-profile/v2"
    stated = {(fact["domain"], fact["key"]): fact["value"] for fact in surge["facts"]}
    assert stated[("protocols", "aap_midi_ump")] is True
    assert stated[("microtuning", "mpe")] is True
    assert stated[("microtuning", "mpe_pitch_bend_range_semitones")] == 48
    assert stated[("microtuning", "midi2_per_note_pitch_bend")] is False
    # Each fact names the stored measurement that shows it.
    mpe = next(fact for fact in surge["facts"] if fact["key"] == "mpe")
    assert ("sdk/conformance/realtime-export/android-aap/results/part1-summary.json"
            "#apps.surge_xt.pitch.verdicts.mpe_mcm_bend_after.pair") in mpe["evidence"]
    ready = next(fact for fact in surge["facts"] if fact["key"] == "aap_midi_ump")
    assert ready["evidence"].endswith("part1-summary.json#apps.surge_xt.ready.cases.ready_note")
    # The facts file keeps what was observed beside each statement.
    row = next(row for row in facts["surge-xt-aap-0-9"]["facts"] if row["key"] == "mpe")
    assert row["evidence"][0]["worst_error_cents"] == 0.06 and row["evidence"][0]["shows"] is True
    # No AAP profile names a desktop plug-in or leaves its route open.
    for profile in profiles.values():
        assert profile["endpoint_match"]["route_prefix"] == "aap"
        assert profile["endpoint_match"]["stable_id_prefix"].startswith(("org.androidaudioplugin.ports.juce.", "com.melopresto.jammer/"))
    # MeloPresto Synth, the AAP plug-in in MeloPresto Jammer's package, is known by Jammer's package and version.
    synth = {(fact["domain"], fact["key"]): fact["value"] for fact in profiles["melopresto-synth-in-jammer-0-1"]["facts"]}
    assert synth[("microtuning", "mpe")] is True and synth[("microtuning", "mpe_enable")] == "configuration_message"
    assert synth[("microtuning", "melo_native_midi2")] is True
    name, code = jammer_version()
    assert profiles["melopresto-synth-in-jammer-0-1"]["endpoint_match"] == {
        "stable_id_prefix": "com.melopresto.jammer/urn:org.melopresto/synth", "firmware_prefix": f"{name} ({code})", "route_prefix": "aap"}
    # Dexed was shown on a chosen preset, and its profile says so in its evidence.
    dexed_mpe = next(fact for fact in profiles["dexed-aap-0-9"]["facts"] if fact["key"] == "mpe")
    assert "#apps.dexed.pitch_preset_16.verdicts.channel_bend_range24_after.offset" in dexed_mpe["evidence"]


def test_a_claim_the_measurements_contradict_makes_no_profile():
    generator = _generator()
    claims = json.loads((Path(__file__).parent / "part1-claims.json").read_text())
    odin = next(claim for claim in claims["profiles"] if claim["profile_id"] == "odin2-aap-0-9")
    next(fact for fact in odin["facts"] if fact["key"] == "mpe")["evidence"][0]["shows"] = True
    try:
        generator.build_aap(claims)
    except SystemExit as refusal:
        assert "odin2-aap-0-9" in str(refusal)
    else:
        raise AssertionError("a contradicted claim was accepted")


def test_checking_refuses_an_aap_profile_without_a_passing_end_to_end_result(tmp_path):
    generator = _generator()
    ids = ["surge-xt-aap-0-9", "dexed-aap-0-9", "odin2-aap-0-9", "ob-xf-aap-0-9", "melopresto-synth-in-jammer-0-1",
           "melopresto-singer-in-jammer-0-1"]
    stored = tmp_path / "part2-e2e.json"
    # Writing goes ahead before the end-to-end result exists; checking does not.
    generator.build_aap(e2e_file=stored)
    for results, problem in (
            (None, "does not exist"),
            ([{"profile_id": profile_id, "pass": True} for profile_id in ids[:3]], "ob-xf-aap-0-9"),
            ([{"profile_id": profile_id, "pass": True} for profile_id in ids[:4]], "melopresto-synth-in-jammer-0-1"),
            ([{"profile_id": profile_id, "pass": profile_id != "dexed-aap-0-9"} for profile_id in ids], "dexed-aap-0-9")):
        if results is not None:
            stored.write_text(json.dumps({"results": results}))
        try:
            generator.build_aap(strict=True, e2e_file=stored)
        except SystemExit as refusal:
            assert problem in str(refusal)
        else:
            raise AssertionError("a missing or failed end-to-end result was accepted")
    stored.write_text(json.dumps({"results": [{"profile_id": profile_id, "pass": True} for profile_id in ids]}))
    generator.build_aap(strict=True, e2e_file=stored)

# --- end-to-end: the shared code's words into the real apps -------------------

def test_the_note_set_asks_for_each_note_by_key_and_offset():
    script, segments = e2e.note_set((69,))
    assert script[0] == (0, {"op": "setup"})
    kinds = [segment["kind"] for segment in segments]
    assert kinds == ["plain", "offset", "pair", "held_change"]
    # Strength 100 / 127 is MIDI 1.0 velocity 100.
    start = segments[1]["on_block"]
    assert (start, {"op": "note_start", "voice": 2, "key_number": 69, "cents": 31.0, "strength": 100 / 127}) in script
    assert (segments[1]["off_block"], {"op": "note_end", "voice": 2}) in script
    # Two notes on one key at two offsets.
    pair = segments[2]
    assert pair["intended_cents"] == [-31.0, 50.0]
    assert [op for block, op in script if block == pair["on_block"]] == [
        {"op": "note_start", "voice": 3, "key_number": 69, "cents": -31.0, "strength": 100 / 127},
        {"op": "note_start", "voice": 4, "key_number": 69, "cents": 50.0, "strength": 100 / 127}]
    # A held note moved by 40 cents one second after it began: 1 s is 187.5 blocks of 256 frames, rounded to 188.
    held = segments[3]
    assert held["change_block"] == held["on_block"] + 188 and held["intended_cents_late"] == [40.0]
    assert (held["change_block"], {"op": "pitch_change", "voice": 5, "cents": 40.0}) in script
    # Every voice that starts also ends.
    starts = [op["voice"] for _, op in script if op["op"] == "note_start"]
    ends = [op["voice"] for _, op in script if op["op"] == "note_end"]
    assert sorted(starts) == sorted(ends) == [1, 2, 3, 4, 5]


def test_the_plan_holds_exactly_the_words_the_shared_code_printed():
    script = [(0, {"op": "setup"}), (94, {"op": "note_start"}), (94, {"op": "note_start"}), (469, {"op": "pitch_change"})]
    printed = {"events": [
        {"op": "setup", "packets": [{"words": [0x20B06500], "after_note_on": False}, {"words": [0x20B06406], "after_note_on": False}], "refused": None},
        {"op": "note_start", "packets": [{"words": [0x20914564], "after_note_on": False}, {"words": [0x20E16A40], "after_note_on": True}], "refused": None},
        {"op": "note_start", "packets": [], "refused": None},
        {"op": "pitch_change", "packets": [], "refused": "this route sets pitch only at note start"}]}
    events, refused = e2e.plan_events(script, printed)
    # One entry per block, the packets in the order printed; the bend marked to follow its Note On comes after it.
    assert events == [{"block": 0, "words": [0x20B06500, 0x20B06406]}, {"block": 94, "words": [0x20914564, 0x20E16A40]}]
    assert refused == [{"block": 469, "op": "pitch_change", "reason": "this route sets pitch only at note start"}]
    # A packet marked to follow a Note On that does not come after one in its block is refused, not sent.
    printed["events"][1]["packets"].reverse()
    try:
        e2e.plan_events(script, printed)
    except SystemExit as refusal:
        assert "after_note_on" in str(refusal)
    else:
        raise AssertionError("a bend marked to follow its Note On was placed before it")


def test_key_numbers_alone_means_note_ons_and_note_offs_only():
    # Message type 2, status 0x9 and 0x8: Note On and Note Off.
    assert e2e.only_key_numbers([0x20904564, 0x20804500])
    assert e2e.only_key_numbers([])
    # A pitch bend (status 0xE), a control change (0xB) and a MIDI 2.0 word (message type 4) are not key numbers.
    assert not e2e.only_key_numbers([0x20904564, 0x20E13540])
    assert not e2e.only_key_numbers([0x20B06500])
    assert not e2e.only_key_numbers([0x40904500, 0x80000000])


def test_what_counts_as_a_pass_for_each_selected_route():
    followed = {"plain": 0.0, "offset": 0.06, "pair": 0.2, "held_change": 0.16}
    # A route that carries each note's pitch passes when all four note sets sound within 1 cent.
    assert e2e.run_passes("mpe", followed, sent_key_numbers_alone=False) is True
    assert e2e.run_passes("mpe", {**followed, "held_change": 1.01}, sent_key_numbers_alone=False) is False
    assert e2e.run_passes("mpe", {**followed, "pair": None}, sent_key_numbers_alone=False) is False
    # Key numbers alone pass when the plain key sounds as one pitch and nothing but key numbers was sent.
    keys = {"plain": 2.4, "offset": 31.0, "pair": None, "held_change": 40.0}
    assert e2e.run_passes("key_number_only", keys, sent_key_numbers_alone=True) is True
    assert e2e.run_passes("key_number_only", keys, sent_key_numbers_alone=False) is False
    assert e2e.run_passes("key_number_only", {**keys, "plain": None}, sent_key_numbers_alone=True) is False


def test_the_version_android_states_is_read_from_its_package_listing():
    listing = "    versionCode=130 minSdk=29 targetSdk=36\n    versionName=1.0.0\n    signatures=PackageSignatures{...}\n"
    assert e2e.package_version(listing) == ("1.0.0", 130)


def shipped_synth_record():
    """The Part 1 record of the MeloPresto Synth build that ships: the app its claim names, which
    must be the plug-in in MeloPresto Jammer's package, never a stored record of a retired build."""
    claims = json.loads((Path(__file__).parent / "part1-claims.json").read_text())
    claim = next(claim for claim in claims["profiles"] if claim["profile_id"] == SYNTH_IN_JAMMER)
    summary = json.loads((Path(__file__).parent / "results" / "part1-summary.json").read_text())
    record = summary["apps"][claim["measured_app"]]
    assert record["discovery"]["package"] == claim["plugin"]["package"] == "com.melopresto.jammer", "the record read is not the build that ships"
    return record


def test_melopresto_synth_in_jammer_reports_its_mapping_policy():
    """What AAP's service reported to the measuring host for MeloPresto Synth in MeloPresto Jammer's
    package: CC | ACC (3), the value the library-text provider stores in the :synth process where the
    service reads it. Measured on the emulator."""
    cases = shipped_synth_record()["ready"]["cases"]
    assert {name: case["midi_mapping_policy"] for name, case in cases.items()} == {
        "ready_note": 3, "ready_kill": 3, "ready_after_kill": 3}


# --- MeloPresto Support ---------------------------------------------------------

def test_the_native_performance_holds_each_kind_and_releases_every_note():
    script, segments = aap_plan.native_script()
    kinds = [segment["kind"] for segment in segments]
    # Six note-buttons at three octaves, then the three held-note cases, the key change last.
    assert kinds == ["lattice"] * 18 + ["blue_axis", "blue_axis_other", "key_change"]
    assert [(s["n_per"], s["n_gen"]) for s in segments[:6]] == [(-1, 0), (-1, 1), (-2, 3), (1, -3), (1, -2), (2, -5)]
    assert (segments[18]["n_per"], segments[18]["n_gen"]) == (3, -5), "the Blue Note is Me"
    ops = [op for _, op in script]
    assert ops[0] == {"op": "state"}
    starts = [op["voice"] for op in ops if op["op"] == "note_start"]
    ends = [op["voice"] for op in ops if op["op"] == "note_end"]
    assert starts == ends == list(range(1, 22))
    # Each change one second into its note: the Blue Axis to its top, then back to rest after the note.
    by_block = {}
    for block, op in script:
        by_block.setdefault(block, []).append(op)
    blue = segments[18]
    assert by_block[blue["change_block"]] == [{"op": "motion", "arousal": 0.5, "blue_axis": 1.0, "motion_vibrato_intensity": 0.0, "tremolo_intensity": 0.0}]
    assert blue["change_block"] - blue["on_block"] == aap_plan.blocks(1.0)
    assert by_block[blue["off_block"]][-1]["blue_axis"] == 0.0
    assert by_block[segments[-1]["change_block"]] == [{"op": "key_change", "n_per": 0, "n_gen": 1}]


def test_the_native_plan_holds_the_shared_codes_words_and_pitches():
    script = [(0, {"op": "state"}), (10, {"op": "note_start", "voice": 1}), (20, {"op": "motion"}), (30, {"op": "note_end", "voice": 1})]
    segments = [{"kind": "blue_axis", "voice": 1, "on_block": 10, "off_block": 30, "change_block": 20}]
    printed = {"events": [
        {"packets": [{"words": [0x5000_0100, 1, 2, 3]}], "sounding": []},
        {"packets": [{"words": [0x5000_0000, 4, 5, 6]}, {"words": [0x4090_3C00, 0xE666_0001]}], "sounding": [{"voice": 1, "hz": 314.6}]},
        {"packets": [{"words": [0x5000_0000, 7, 8, 9]}], "sounding": [{"voice": 1, "hz": 334.8}]},
        {"packets": [{"words": [0x4080_3C00, 0x0000_0001]}], "sounding": []},
    ]}
    plan = aap_plan.native_plan("org.example", script, segments, printed, preset_index=12)
    case = plan["cases"][0]
    assert case["preset_index"] == 12
    assert case["events"] == [{"block": 0, "words": [0x5000_0100, 1, 2, 3]},
                              {"block": 10, "words": [0x5000_0000, 4, 5, 6, 0x4090_3C00, 0xE666_0001]},
                              {"block": 20, "words": [0x5000_0000, 7, 8, 9]},
                              {"block": 30, "words": [0x4080_3C00, 0x0000_0001]}]
    assert (case["segments"][0]["expected_hz_early"], case["segments"][0]["expected_hz_late"]) == (314.6, 334.8)


def test_melopresto_support_passes_when_every_kind_sounds_within_a_cent():
    worst = {"lattice": 0.04, "blue_axis": 0.01, "blue_axis_other": 0.05, "key_change": 0.12}
    assert e2e.run_passes("melopresto_support", worst, False)
    assert not e2e.run_passes("melopresto_support", {**worst, "key_change": 1.2}, False)
    assert not e2e.run_passes("melopresto_support", {**worst, "blue_axis": None}, False)


def test_a_second_emulator_is_told_apart_by_android_serial(monkeypatch):
    import subprocess

    import run_measure
    listing = "List of devices attached\nPHONE00000001\tdevice\nemulator-5554\tdevice\nemulator-5560\tdevice\n"
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 0, stdout=listing))
    monkeypatch.delenv("ANDROID_SERIAL", raising=False)
    try:
        run_measure.emulator_serial()
        raise AssertionError("two emulators and no ANDROID_SERIAL must be refused")
    except SystemExit:
        pass
    monkeypatch.setenv("ANDROID_SERIAL", "emulator-5554")
    assert run_measure.emulator_serial() == "emulator-5554"
    for refused in ("PHONE00000001", "emulator-5570"):
        monkeypatch.setenv("ANDROID_SERIAL", refused)
        try:
            run_measure.emulator_serial()
            raise AssertionError(f"{refused} must be refused")
        except SystemExit:
            pass


def test_notes_after_a_stated_state_are_found_and_judged():
    import run_part3_jammer as part3
    read = [
        {"block": 10, "read": [{"state": {}}, {"event": {"kind": "note_on", "voice": 1, "n_per": 0, "n_gen": 0}}]},
        {"block": 12, "read": [{"event": {"kind": "note_off", "voice": 1}}]},
        {"block": 30, "read": [{"event": {"kind": "note_on", "voice": 2, "n_per": 0, "n_gen": 0}}]},
        {"block": 40, "read": [{"event": {"kind": "note_off", "voice": 2}}, {"state": {}}]},
        {"block": 45, "read": [{"event": {"kind": "note_on", "voice": 1, "n_per": 0, "n_gen": 0}}]},
        {"block": 47, "read": [{"event": {"kind": "note_off", "voice": 1}}]},
    ]
    order = part3.note_spans(read)
    audio = np.zeros(60 * 256)
    audio[45 * 256:50 * 256] = 0.1
    audio[10 * 256:15 * 256] = 0.1
    chosen = part3.early_case(order, audio, 256, SR, 0)
    assert (chosen["stream_ms_after_the_state"], chosen["pass"]) == (0.0, True)
    restated = part3.early_case(order, audio, 256, SR, 1)
    # Five blocks of 256 frames at 48 kHz: 26.7 ms.
    assert (restated["stream_ms_after_the_state"], restated["notes_before_still_held_at_the_state"], restated["pass"]) == (26.7, 0, True)
    # A note that began before the second state and had not ended there fails the case.
    read[3]["read"] = [{"state": {}}]
    assert not part3.early_case(part3.note_spans(read), audio, 256, SR, 1)["pass"]


def test_a_refused_state_is_read_from_the_log_with_its_own_words():
    import run_measure
    log = ("11-24 16:00:00.000 I MeloPrestoSynth: MeloPresto Support: stated state 1 prepared the synthesizer and the receiving port\n"
           "11-24 16:00:01.000 I MeloPrestoSynth: MeloPresto Support: stated state 2 was refused: the stated state cannot be read: expected value\n")
    assert run_measure.refused_states(log) == [{"generation": 2, "why": "the stated state cannot be read: expected value"}]
    assert run_measure.refused_states("") == []


def test_isolated_notes_carry_the_words_they_are_given():
    case = aap_plan.isolated_timing_case("timing_isolated_x", "org.example", lambda i: [0x100 + i], lambda i: [0x200 + i], setup_words=[7, 8])
    assert case["events"][0] == {"block": 0, "phase": 0.0, "words": [7, 8]}
    ons = [event for event in case["events"] if "onset" in event]
    assert [event["words"] for event in ons[:3]] == [[0x100], [0x101], [0x102]]
    offs = [event for event in case["events"][1:] if "onset" not in event]
    assert [event["words"] for event in offs[:3]] == [[0x200], [0x201], [0x202]]
    assert len(case["onsets"]) == aap_plan.ISOLATED_ONSETS
    script = aap_plan.native_timing_script()
    assert script[0][1] == {"op": "state"} and len(script) == 2 + 2 * aap_plan.ISOLATED_ONSETS


def test_notes_after_a_state_are_timed_in_wall_time():
    import run_part3_jammer as part3
    ms = 1_000_000
    state = 1_000 * ms
    # Hand-overs to the plug-in: (block, clock, words). The state at block 10;
    # sixteen blocks are rendered at once at the opening, so block 26 is handed
    # 5 ms after the state, block 27 at 30 ms.
    handovers = [(10, state, 300), (26, state + 5 * ms, 20), (27, state + 30 * ms, 20), (40, state + 70 * ms, 20)]
    notes = [{"on_block": 26, "off_block": 30}, {"on_block": 27, "off_block": 33}, {"on_block": 40, "off_block": 45}]
    # The driver sent notes at 2, 25 and 64 ms: each handed within 6 ms of being sent.
    good = part3.notes_after_state(state, [state - 18 * ms, state + 2 * ms, state + 25 * ms, state + 64 * ms], handovers, notes, limit_ms=20.0)
    assert [round(row["handed_ms"] - row["sent_ms"], 1) for row in good["notes"]] == [3.0, 5.0, 6.0]
    assert good["pass"]
    # A note handed over late: sent at 2 ms, the first hand-over after it at 30 ms.
    late = part3.notes_after_state(state, [state + 2 * ms], [(10, state, 300), (27, state + 30 * ms, 20)], [{"on_block": 27, "off_block": 33}], limit_ms=20.0)
    assert not late["pass"] and late["notes"][0]["handed_ms"] == 30.0
    # A note that fits by block number (one block after the state) but not by
    # wall time: its block was handed 45 ms after it was sent.
    by_block = part3.notes_after_state(state, [state + 1 * ms], [(10, state, 300), (11, state + 46 * ms, 20)], [{"on_block": 11, "off_block": 15}], limit_ms=20.0)
    assert not by_block["pass"]
    # A note sent and never handed over, or never ended, fails.
    assert not part3.notes_after_state(state, [state + 2 * ms], handovers[:1], [], limit_ms=20.0)["pass"]
    assert not part3.notes_after_state(state, [state + 2 * ms], handovers, [{"on_block": 26, "off_block": None}], limit_ms=20.0)["pass"]


# --- the end-to-end record's history --------------------------------------------------------------

def test_merging_keeps_a_retired_builds_reading_only_when_marked_and_never_counts_it():
    known = ["a-1", "b-1"]
    measured = [{"profile_id": "b-1", "pass": True}]
    retired = {"profile_id": "old-1", "pass": False,
               "retired": {"reason": "the build no longer ships", "date": "2026-11-25"}}
    kept, passed = e2e.merged_results([{"profile_id": "a-1", "pass": True}, retired], measured, known)
    assert [r["profile_id"] for r in kept] == ["a-1", "b-1", "old-1"]
    assert passed is True, "a retired build's reading does not count toward the pass"
    # A result with no claim and no retirement mark is refused, as is a mark without a reason or date.
    for unmarked in ({"profile_id": "old-1", "pass": True},
                     {"profile_id": "old-1", "pass": True, "retired": {"reason": "gone"}},
                     {"profile_id": "old-1", "pass": True, "retired": {"date": "2026-11-25"}}):
        try:
            e2e.merged_results([unmarked], measured, known)
        except SystemExit as refusal:
            assert "old-1" in str(refusal)
        else:
            raise AssertionError(f"an unclaimed result was kept: {unmarked}")
    # The stored record marks the retired separate app's reading so.
    stored = json.loads((Path(__file__).parent / "results" / "part2-e2e.json").read_text())
    claims = json.loads((Path(__file__).parent / "part1-claims.json").read_text())
    claimed = {claim["profile_id"] for claim in claims["profiles"]}
    for result in stored["results"]:
        if result["profile_id"] not in claimed:
            assert result["retired"]["reason"] and result["retired"]["date"], result["profile_id"]


def test_a_claimed_build_without_a_result_fails_the_record():
    known = ["a-1", "b-1"]
    kept, passed = e2e.merged_results([], [{"profile_id": "b-1", "pass": True}], known)
    assert [r["profile_id"] for r in kept] == ["b-1"]
    assert passed is False, "the record passed although a-1, a claimed build, has no result"


def test_the_drivers_refuse_a_device_that_still_holds_the_retired_app():
    import run_measure
    import run_part3_jammer
    import run_phone_latency
    listing = "package:com.melopresto.jammer\npackage:org.melopresto.synth.aap\n"
    for module in (run_measure, run_part3_jammer, run_phone_latency):
        try:
            module.refuse_retired_app(listing)
        except SystemExit as refusal:
            assert "org.melopresto.synth.aap" in str(refusal) and "uninstall" in str(refusal)
        else:
            raise AssertionError(f"{module.__name__} ran with the retired app installed")
        module.refuse_retired_app("package:com.melopresto.jammer\n")


PARTS = {"lib/arm64-v8a/libmelopresto_synth_aap.so": b"arm64", "lib/armeabi-v7a/libmelopresto_synth_aap.so": b"v7",
         "assets/melo_sound_library.json": b'{"sounds":[]}', "aap_metadata.xml": b"<plugins/>"}
TOOLCHAIN = {"rustc": "rustc 1", "cargo": "cargo 1", "cargo_ndk": "cargo-ndk 1", "ndk": "28", "cargo_home_config_sha256": None}


def _sha(data):
    import hashlib
    return hashlib.sha256(data).hexdigest()


def _generator_in(tmp_path, monkeypatch, record=None, installed=None, e2e_installed=None):
    """The generator writing into a copy of this folder's claims and results under tmp_path."""
    generator = _generator()
    (tmp_path / "results").mkdir()
    (tmp_path / "part1-claims.json").write_text((Path(__file__).parent / "part1-claims.json").read_text())
    package = "com.melopresto.jammer"
    # Every plug-in of MeloPresto Jammer's package (MeloPresto Synth first) was measured on the same APK.
    summary = {"apps": {app: {"installed": {package: installed} if installed else None} for app in generator.TIED.values()}}
    (tmp_path / "results/part1-summary.json").write_text(json.dumps(summary))
    e2e = {"results": [{"profile_id": profile_id, "installed": {package: e2e_installed} if e2e_installed else None,
                        "identity": {"version_name": "0.1.0", "version_code": 1}, "pass": True} for profile_id in generator.TIED]}
    (tmp_path / "results/part2-e2e.json").write_text(json.dumps(e2e))
    monkeypatch.setattr(generator, "AAP", tmp_path)
    monkeypatch.setattr(generator, "BUILD_RECORD", tmp_path / "results/synth-build-record.json")
    if record:
        generator.BUILD_RECORD.write_text(json.dumps(record))
    return generator


def _record(apk_sha="a" * 64):
    return {"apk": "kept.apk", "apk_sha256": apk_sha, "source_digest": "d" * 64, "built_at_commit": "test-commit",
            "parts_sha256": {name: _sha(data) for name, data in PARTS.items()}, "toolchain": dict(TOOLCHAIN)}


def test_the_claim_is_stated_only_from_measurements_on_the_recorded_apk(tmp_path, monkeypatch):
    """state-synth-claim writes the build record into the claim only when the Part 1 summary and the
    end-to-end result name the record's APK as the one the device had installed."""
    generator = _generator_in(tmp_path, monkeypatch, record=_record(), installed="b" * 64, e2e_installed="a" * 64)
    with pytest.raises(SystemExit, match="part1-summary.json"):
        generator.state_synth_claim("2026-11-26")
    generator = _generator_in(tmp_path / "2", monkeypatch, record=_record(), installed="a" * 64, e2e_installed=None) if (tmp_path / "2").mkdir() is None else None
    with pytest.raises(SystemExit, match="part2-e2e.json"):
        generator.state_synth_claim("2026-11-26")
    generator = _generator_in(tmp_path / "3", monkeypatch, record=_record(), installed="a" * 64, e2e_installed="a" * 64) if (tmp_path / "3").mkdir() is None else None
    claims, _ = generator.state_synth_claim("2026-11-26")
    plugin = generator._synth_claim(claims)["plugin"]
    assert plugin["apk_sha256"] == "a" * 64 and plugin["parts_sha256"] == _record()["parts_sha256"] and plugin["toolchain"] == TOOLCHAIN
    assert generator._tie_problems(claims) == []
    plugin["source_digest"] = "e" * 64
    assert generator._tie_problems(claims), "a claim that is not the build record was taken as tied"


def test_a_digest_is_restated_only_when_every_part_rebuilds_identically_with_the_recorded_toolchain(tmp_path, monkeypatch):
    generator = _generator_in(tmp_path, monkeypatch, record=_record())
    claims = json.loads((tmp_path / "part1-claims.json").read_text())
    for claim in claims["profiles"]:
        if claim["profile_id"] in generator.TIED:
            claim["plugin"]["apk_sha256"] = "a" * 64
    (tmp_path / "part1-claims.json").write_text(json.dumps(claims))
    built = dict(PARTS)
    toolchain = dict(TOOLCHAIN)
    monkeypatch.setattr(generator, "_environment", lambda: {})
    monkeypatch.setattr(generator, "_toolchain", lambda env: dict(toolchain))
    monkeypatch.setattr(generator, "_built_here", lambda env: ("f" * 64, dict(built)))
    for name in PARTS:
        built[name] = b"changed"
        with pytest.raises(SystemExit, match="measure again"):
            generator.restate_synth_digest("2026-11-26")
        built[name] = PARTS[name]
    toolchain["rustc"] = "rustc 2"
    with pytest.raises(SystemExit, match="toolchain"):
        generator.restate_synth_digest("2026-11-26")
    toolchain["rustc"] = "rustc 1"
    claims, written = generator.restate_synth_digest("2026-11-26")
    record = json.loads(written[generator.BUILD_RECORD])
    assert record["source_digest"] == "f" * 64
    assert [claim["plugin"]["source_digest"] for claim in claims["profiles"] if claim["profile_id"] in generator.TIED] == ["f" * 64] * len(generator.TIED)


def test_the_build_is_recorded_only_when_the_apk_holds_what_these_sources_build(tmp_path, monkeypatch):
    """record-synth-build builds the APK itself; it refuses when that APK does not hold the libraries
    and the library asset built here, or Gradle wrote another metadata (a changed MeloPresto Sound
    library file is one way), and when the sources moved during the build."""
    import subprocess
    import types
    import zipfile
    generator = _generator_in(tmp_path, monkeypatch)
    jammer = tmp_path / "jammer"
    (jammer / "app/build/outputs/apk/debug").mkdir(parents=True)
    (jammer / "synth-plugin/build/generated/aapRes/xml").mkdir(parents=True)
    monkeypatch.setattr(generator, "JAMMER", jammer)
    monkeypatch.setattr(generator, "KEPT_APKS", tmp_path / "kept")
    monkeypatch.setattr(generator, "REPO", tmp_path)
    monkeypatch.setattr(generator, "CLAIM_TARGET", tmp_path / "target/melopresto-synth-claim")
    monkeypatch.setattr(generator, "_environment", lambda: {})
    monkeypatch.setattr(generator, "_toolchain", lambda env: dict(TOOLCHAIN))
    monkeypatch.setattr(generator, "_fresh_target", lambda: None)
    monkeypatch.setattr(generator, "_build_parts", lambda env: dict(PARTS))
    digests = iter(["d" * 64] * 100)
    monkeypatch.setattr(generator, "_synth_digest", lambda: next(digests))
    apk_contents = dict(PARTS)
    metadata = {"text": PARTS["aap_metadata.xml"]}

    def gradle_and_git(command, **_):
        if command[0] == "./gradlew":
            with zipfile.ZipFile(jammer / "app/build/outputs/apk/debug/app-debug.apk", "w") as z:
                for name, data in apk_contents.items():
                    if name != "aap_metadata.xml":
                        z.writestr(name, data)
            (jammer / "synth-plugin/build/generated/aapRes/xml/aap_metadata.xml").write_bytes(metadata["text"])
        return types.SimpleNamespace(stdout="0" * 40 if command[:2] == ["git", "rev-parse"] else "")
    monkeypatch.setattr(subprocess, "run", gradle_and_git)
    apk_contents["assets/melo_sound_library.json"] = b'{"sounds":["another"]}'
    with pytest.raises(SystemExit, match="assets/melo_sound_library.json"):
        generator.record_synth_build("2026-11-26")
    apk_contents["assets/melo_sound_library.json"] = PARTS["assets/melo_sound_library.json"]
    apk_contents["lib/armeabi-v7a/libmelopresto_synth_aap.so"] = b"stale"
    with pytest.raises(SystemExit, match="armeabi-v7a"):
        generator.record_synth_build("2026-11-26")
    apk_contents["lib/armeabi-v7a/libmelopresto_synth_aap.so"] = PARTS["lib/armeabi-v7a/libmelopresto_synth_aap.so"]
    metadata["text"] = b"<other/>"
    with pytest.raises(SystemExit, match="aap_metadata.xml"):
        generator.record_synth_build("2026-11-26")
    metadata["text"] = PARTS["aap_metadata.xml"]
    digests = iter(["d" * 64, "e" * 64])
    monkeypatch.setattr(generator, "_synth_digest", lambda: next(digests))
    with pytest.raises(SystemExit, match="changed while it was built"):
        generator.record_synth_build("2026-11-26")
    monkeypatch.setattr(generator, "_synth_digest", lambda: "d" * 64)
    written, record = generator.record_synth_build("2026-11-26")
    assert record["parts_sha256"] == _record()["parts_sha256"] and record["source_digest"] == "d" * 64
    assert record["apk_sha256"] == _sha((jammer / "app/build/outputs/apk/debug/app-debug.apk").read_bytes())
    assert list(written) == [generator.BUILD_RECORD], "record-synth-build wrote more than the build record"


def test_the_builds_refuse_a_cargo_configuration_and_clear_the_overrides(tmp_path, monkeypatch):
    generator = _generator()
    workspace = tmp_path / "Libraries/melo"
    (workspace / ".cargo").mkdir(parents=True)
    monkeypatch.setattr(generator, "WORKSPACE", workspace)
    (tmp_path / "Libraries/.cargo").mkdir()
    (tmp_path / "Libraries/.cargo/config.toml").write_text("[build]\nrustflags = ['-Cdebuginfo=0']\n")
    with pytest.raises(SystemExit, match="Cargo configuration"):
        generator._environment()
    (tmp_path / "Libraries/.cargo/config.toml").unlink()
    monkeypatch.setenv("RUSTFLAGS", "-Copt-level=0")
    monkeypatch.setenv("CARGO_BUILD_TARGET_DIR", "/elsewhere")
    monkeypatch.setenv("RUSTC_WRAPPER", "sccache")
    env = generator._environment()
    assert "RUSTFLAGS" not in env and "RUSTC_WRAPPER" not in env and "CARGO_BUILD_TARGET_DIR" not in env
    assert env["CARGO_TARGET_DIR"] == str(generator.CLAIM_TARGET)


def test_jammers_library_is_built_by_the_one_build_program_with_no_feature(tmp_path, monkeypatch):
    """The synth-plugin module builds the library with tools/build_melopresto_synth_aap.py and nothing
    else (the program record-synth-build runs too); that program's cargo-ndk command names no feature
    (the plug-in crate's test-hooks feature is for its tests only)."""
    generator = _generator()
    generator._check_gradle_builds_what_is_built_here()
    program = generator._build_program()
    assert program.command("out")[:2] == ["cargo", "ndk"] and "--release" in program.command("out")
    # A module that runs cargo itself again, or another program, is refused.
    doctored = tmp_path / "build.gradle.kts"
    text = generator.SYNTH_PLUGIN_BUILD.read_text()
    line = 'commandLine("python3", buildMeloPrestoSynthAapProgram.asFile.absolutePath, "--out", generatedJniLibs.get().asFile.absolutePath)'
    assert line in text
    doctored.write_text(text.replace(line, 'commandLine("cargo", "ndk", "-t", "arm64-v8a", "-o", generatedJniLibs.get().asFile.absolutePath, "build", "--release")'))
    monkeypatch.setattr(generator, "SYNTH_PLUGIN_BUILD", doctored)
    with pytest.raises(SystemExit, match="build_melopresto_synth_aap.py alone"):
        generator._check_gradle_builds_what_is_built_here()
    doctored.write_text(text.replace("tools/build_melopresto_synth_aap.py", "tools/another.py"))
    with pytest.raises(SystemExit, match="build program"):
        generator._check_gradle_builds_what_is_built_here()
    # A build program that names a feature, or loses the fixed path or a remapping, is refused.
    doctored.write_text(text)
    for attribute, value, problem in (("NDK_BUILD", [*program.NDK_BUILD, "--features", "test-hooks"], "feature"),
                                      ("REMAPPED", {"alias": "/melopresto"}, None)):
        monkeypatch.setattr(program, attribute, value)
        with pytest.raises((SystemExit, KeyError), match=problem):
            generator._check_gradle_builds_what_is_built_here()
        monkeypatch.undo()
        monkeypatch.setattr(generator, "SYNTH_PLUGIN_BUILD", doctored)
    monkeypatch.setattr(program, "environment", lambda env, alias=None: {"CARGO_ENCODED_RUSTFLAGS": "-Copt-level=3"})
    with pytest.raises(SystemExit, match="fixed path"):
        generator._check_gradle_builds_what_is_built_here()


def test_the_build_program_builds_through_one_fixed_path_and_holds_it_for_itself(tmp_path, monkeypatch):
    """The library's bytes must not depend on where the checkout is: the program points one fixed
    link at the checkout, gives cargo the workspace's manifest by that link, remaps the link and
    Cargo's home in what rustc writes, and removes the link afterwards. The build record's toolchain
    block states this, so a change of it is a change of toolchain."""
    import subprocess
    generator = _generator()
    program = generator._build_program()
    assert str(program.ALIAS) == "/tmp/melopresto-synth-aap-src", "the fixed path is the same on every computer"
    alias, lock, root = tmp_path / "alias", tmp_path / "alias.lock", tmp_path / "checkout"
    (root / "Libraries/melo").mkdir(parents=True)
    seen = {}

    def cargo(command, cwd=None, env=None, check=None):
        seen.update(command=command, cwd=Path(cwd), env=env, link=os.readlink(alias))
    monkeypatch.setattr(subprocess, "run", cargo)
    program.build(tmp_path / "out", env={"CARGO_HOME": "/home/someone/.cargo", "RUSTFLAGS": "-Copt-level=0"}, alias=alias, lock=lock, root=root)
    assert seen["link"] == str(root) and not alias.exists() and not alias.is_symlink()
    assert seen["command"] == ["cargo", "ndk", "-t", "armeabi-v7a", "-t", "arm64-v8a", "-P", "29", "-o", str(tmp_path / "out"), "build",
                               "--manifest-path", str(alias / "Libraries/melo/Cargo.toml"), "--release", "-p", "melopresto-synth-aap",
                               "--lib", "--locked", "--offline"]
    assert seen["cwd"] == alias / "Libraries/melo"
    assert seen["env"]["CARGO_ENCODED_RUSTFLAGS"].split("\x1f") == [f"--remap-path-prefix={alias}=/melopresto",
                                                                    "--remap-path-prefix=/home/someone/.cargo=/cargo"]
    assert "RUSTFLAGS" not in seen["env"]
    # A link left by a build that was killed is replaced; anything else at the path is refused.
    alias.symlink_to(tmp_path)
    program.build(tmp_path / "out", env={}, alias=alias, lock=lock, root=root)
    assert seen["link"] == str(root)
    alias.mkdir()
    with pytest.raises(SystemExit, match="not this program's link"):
        program.build(tmp_path / "out", env={}, alias=alias, lock=lock, root=root)
    # The toolchain block of a build record states the fixed path and the remappings.
    monkeypatch.undo()
    stated = generator._build_program().PATH_INDEPENDENCE
    assert stated["built_through"] == "/tmp/melopresto-synth-aap-src" and len(stated["rustflags"]) == 2
    import inspect
    assert '"path_independence": _build_program().PATH_INDEPENDENCE' in inspect.getsource(generator._toolchain)


def test_the_claims_and_the_files_made_from_them_are_written_together_or_not_at_all(tmp_path, monkeypatch):
    generator = _generator()
    first, second = tmp_path / "claims.json", tmp_path / "facts.json"
    first.write_text("old claims")
    second.write_text("old facts")
    real = Path.write_text

    def failing(self, text, *arguments, **keywords):
        if self.name.startswith("facts.json"):
            raise OSError("disk full")
        return real(self, text, *arguments, **keywords)
    monkeypatch.setattr(Path, "write_text", failing)
    with pytest.raises(OSError):
        generator.write_together({first: "new claims", second: "new facts"})
    monkeypatch.setattr(Path, "write_text", real)
    assert first.read_text() == "old claims" and second.read_text() == "old facts"
    assert not list(tmp_path.glob("*.writing"))


def test_an_app_is_taken_as_measured_on_one_apk_only_when_every_run_read_the_same_one():
    """run_plan reads the SHA-256 of the installed APK on the device before and after each run;
    collect states it for an app only when every run of the app read the same one."""
    pytest.importorskip("numpy")
    import run_measure
    one = {"installed": {"com.melopresto.jammer": "a" * 64}, "installed_changed": False}
    assert run_measure.installed_in([one, dict(one)]) == {"com.melopresto.jammer": "a" * 64}
    assert run_measure.installed_in([one, {"installed": {"com.melopresto.jammer": "b" * 64}, "installed_changed": False}]) is None
    assert run_measure.installed_in([one, {**one, "installed_changed": True}]) is None
    assert run_measure.installed_in([one, {"host_died": False}]) is None
    assert run_measure.installed_in([{"installed": {"com.melopresto.jammer": None}, "installed_changed": False}]) is None


def test_the_installed_apk_is_hashed_on_the_device_from_the_package_managers_path(monkeypatch):
    pytest.importorskip("numpy")
    import run_measure
    asked = []

    def shell(command, check=True):
        asked.append(command)
        if command.startswith("pm path com.melopresto.jammer"):
            return "package:/data/app/~~x/com.melopresto.jammer-y/base.apk\n"
        if command.startswith("pm path"):
            return ""
        return "a" * 64 + "  /data/app/~~x/com.melopresto.jammer-y/base.apk\n"
    monkeypatch.setattr(run_measure, "shell", shell)
    assert run_measure.installed_apks({"com.melopresto.jammer", "org.other"}) == {"com.melopresto.jammer": "a" * 64, "org.other": None}
    assert "sha256sum /data/app/~~x/com.melopresto.jammer-y/base.apk" in asked



def test_the_package_check_names_each_part_that_is_not_the_measured_builds(tmp_path, monkeypatch):
    """check-synth-package compares an APK, or a bundle's base module, with the build record's parts, and
    names each part that differs, with the recorded toolchain and the one in use."""
    import zipfile
    generator = _generator_in(tmp_path, monkeypatch, record=_record())
    monkeypatch.setattr(generator, "_toolchain_in_use", lambda: (dict(TOOLCHAIN), {"RUSTFLAGS": "-Copt-level=0"}, []))
    metadata = tmp_path / "aap_metadata.xml"
    metadata.write_bytes(PARTS["aap_metadata.xml"])
    for prefix, name in (("", "app.apk"), ("base/", "app.aab")):
        package = tmp_path / name
        with zipfile.ZipFile(package, "w") as z:
            for part, data in PARTS.items():
                if part != "aap_metadata.xml":
                    z.writestr(prefix + part, data)
        assert generator.check_synth_package(package, metadata) == []
        with zipfile.ZipFile(package, "w") as z:
            for part, data in PARTS.items():
                if part != "aap_metadata.xml":
                    z.writestr(prefix + part, b"opt-level 0" if part.endswith("arm64-v8a/libmelopresto_synth_aap.so") else data)
        problems = generator.check_synth_package(package, metadata)
        assert problems[0].startswith("lib/arm64-v8a/libmelopresto_synth_aap.so") and len([p for p in problems if p.startswith(("lib/", "assets/", "aap_"))]) == 1
        assert any("recorded toolchain" in p for p in problems) and any("RUSTFLAGS" in p for p in problems)
    metadata.write_bytes(b"<other/>")
    assert any(p.startswith("aap_metadata.xml") for p in generator.check_synth_package(package, metadata))


def test_the_generator_writes_nothing_for_a_claim_not_tied_to_its_measured_build(tmp_path, monkeypatch, capsys):
    """A plain run of the generator refuses, writing nothing, when the claim is not the build record: the
    committed claim, results and record, with the claim's digest pasted in by hand."""
    import shutil
    here = Path(__file__).parent
    generator = _generator()
    (tmp_path / "results").mkdir()
    for name in ("part1-claims.json", "results/part1-summary.json", "results/part2-e2e.json", "results/synth-build-record.json"):
        shutil.copyfile(here / name, tmp_path / name)
    monkeypatch.setattr(generator, "AAP", tmp_path)
    monkeypatch.setattr(generator, "BUILD_RECORD", tmp_path / "results/synth-build-record.json")
    monkeypatch.setattr(generator, "PROFILES", tmp_path / "profiles")
    claims = json.loads((tmp_path / "part1-claims.json").read_text())
    assert generator._tie_problems(claims) == [], "the committed files, as they are, are not tied"
    generator._synth_claim(claims)["plugin"]["source_digest"] = "e" * 64
    (tmp_path / "part1-claims.json").write_text(json.dumps(claims))
    before = {path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()}
    for arguments in (["probe_to_facts.py"], ["probe_to_facts.py", "--check"]):
        monkeypatch.setattr(sys, "argv", arguments)
        with pytest.raises(SystemExit) as refusal:
            generator.main()
        printed = capsys.readouterr().err
        assert refusal.value.code == generator.NOT_TIED_EXIT and printed.startswith(generator.NOT_TIED_MARKER)
        assert "record-synth-build" in printed and "state-synth-claim" in printed and "git checkout -- " in printed
    assert {path: path.read_bytes() for path in tmp_path.rglob("*") if path.is_file()} == before



def test_the_claim_is_stated_only_from_a_passing_end_to_end_result(tmp_path, monkeypatch):
    generator = _generator_in(tmp_path, monkeypatch, record=_record(), installed="a" * 64, e2e_installed="a" * 64)
    e2e = json.loads((tmp_path / "results/part2-e2e.json").read_text())
    e2e["results"][0]["pass"] = False
    (tmp_path / "results/part2-e2e.json").write_text(json.dumps(e2e))
    with pytest.raises(SystemExit, match="no passing end-to-end result"):
        generator.state_synth_claim("2026-11-26")
    e2e["results"][0]["pass"] = True
    (tmp_path / "results/part2-e2e.json").write_text(json.dumps(e2e))
    claims, _ = generator.state_synth_claim("2026-11-26")
    assert generator._synth_claim(claims)["plugin"]["version_name"] == "0.1.0"


def test_a_raised_version_is_measured_against_the_build_record_and_stated_by_state_synth_claim(tmp_path, monkeypatch):
    """The dry run of a version bump, after record-synth-build built version 0.1.1 (2): the end-to-end
    run expects the recorded APK's version, not the claim's 1.0.0 (3), and selects from profiles in
    which this build's profile matches it; state-synth-claim then writes 0.1.1 (2) into the claim."""
    import run_part2_e2e
    generator = _generator()
    monkeypatch.setattr(generator, "recorded_version", lambda: ("0.1.1", 2))
    monkeypatch.setitem(sys.modules, "probe_to_facts", generator)
    claim = generator._synth_claim(json.loads((Path(__file__).parent / "part1-claims.json").read_text()))
    assert (claim["plugin"]["version_name"], claim["plugin"]["version_code"]) == ("1.0.0", 3)
    expected = run_part2_e2e.expected_version(claim)
    assert expected == ("0.1.1", 2)
    profiles = run_part2_e2e.profiles_expecting(claim, expected, tmp_path / "profiles", generator.JAMMER_PACKAGE)
    assert json.loads((profiles / f"{SYNTH_IN_JAMMER}.json").read_text())["endpoint_match"]["firmware_prefix"] == "0.1.1 (2)"
    assert json.loads((profiles / f"{SYNTH_IN_JAMMER}.json").read_text())["endpoint_match"]["stable_id_prefix"] == "com.melopresto.jammer/urn:org.melopresto/synth"
    others = [p.name for p in profiles.iterdir() if p.name != f"{SYNTH_IN_JAMMER}.json"]
    assert others and all((profiles / name).read_text() == (run_part2_e2e.PROFILES / name).read_text() for name in others)
    other = next(c for c in json.loads((Path(__file__).parent / "part1-claims.json").read_text())["profiles"] if c["profile_id"] != SYNTH_IN_JAMMER)
    assert run_part2_e2e.expected_version(other) == (other["plugin"]["version_name"], other["plugin"]["version_code"])
    # The measurement of the new version, as run_part2_e2e writes it, then state-synth-claim.
    stated = _generator_in(tmp_path / "s", monkeypatch, record=_record(), installed="a" * 64, e2e_installed="a" * 64) if (tmp_path / "s").mkdir() is None else None
    e2e = json.loads((tmp_path / "s/results/part2-e2e.json").read_text())
    e2e["results"][0].update({"pass": True, "identity": {"version_name": "0.1.1", "version_code": 2, "version_expected": "0.1.1 (2)"}})
    (tmp_path / "s/results/part2-e2e.json").write_text(json.dumps(e2e))
    claims, _ = stated.state_synth_claim("2026-11-26")
    plugin = stated._synth_claim(claims)["plugin"]
    assert (plugin["version_name"], plugin["version_code"]) == ("0.1.1", 2) and stated._tie_problems(claims) == []


def test_the_recorded_version_is_read_from_the_apk_the_build_record_names():
    generator = _generator()
    record = json.loads(generator.BUILD_RECORD.read_text())
    if not (generator.REPO / record["apk"]).is_file():
        pytest.skip("the recorded APK is kept only where record-synth-build ran")
    claim = generator._synth_claim(json.loads((Path(__file__).parent / "part1-claims.json").read_text()))
    assert generator.recorded_version() == (claim["plugin"]["version_name"], claim["plugin"]["version_code"])


# --- every plug-in in MeloPresto Jammer's package is tied to the one build record ---------------

SECOND, SECOND_APP = "second-plug-in-in-jammer-test", "second_plug_in_in_jammer"


def _two_tied(tmp_path, monkeypatch, second_installed="a" * 64, second_e2e_installed="a" * 64, second_passes=True):
    """The generator over a copy of the claims with a second plug-in of MeloPresto Jammer's package
    (as MeloPresto Singer is, in the same library): its own claim, measurements and end-to-end result."""
    generator = _generator_in(tmp_path, monkeypatch, record=_record(), installed="a" * 64, e2e_installed="a" * 64)
    monkeypatch.setattr(generator, "TIED", {**generator.TIED, SECOND: SECOND_APP})
    claims = json.loads((tmp_path / "part1-claims.json").read_text())
    second = json.loads(json.dumps(generator._synth_claim(claims)))
    second.update({"profile_id": SECOND, "measured_app": SECOND_APP})
    second["plugin"].update({"name": "Second", "plugin_id": "urn:org.melopresto/second", "apk_sha256": "0" * 64})
    claims["profiles"].append(second)
    (tmp_path / "part1-claims.json").write_text(json.dumps(claims))
    package = "com.melopresto.jammer"
    summary = json.loads((tmp_path / "results/part1-summary.json").read_text())
    summary["apps"][SECOND_APP] = {"installed": {package: second_installed} if second_installed else None}
    (tmp_path / "results/part1-summary.json").write_text(json.dumps(summary))
    e2e = json.loads((tmp_path / "results/part2-e2e.json").read_text())
    e2e["results"] = [result for result in e2e["results"] if result["profile_id"] != SECOND]
    e2e["results"].append({"profile_id": SECOND, "installed": {package: second_e2e_installed} if second_e2e_installed else None,
                           "identity": {"version_name": "0.1.0", "version_code": 1}, "pass": second_passes})
    (tmp_path / "results/part2-e2e.json").write_text(json.dumps(e2e))
    return generator


def _claim(claims, profile_id):
    return next(claim for claim in claims["profiles"] if claim["profile_id"] == profile_id)


def test_every_plug_in_of_jammers_package_is_stated_from_the_one_build_record(tmp_path, monkeypatch):
    """One library holds every plug-in of the package, so there is one build record; state-synth-claim
    states it in each plug-in's claim, and only when each was measured on the record's APK and has a
    passing end-to-end result."""
    for name, keywords, problem in (("1", {"second_installed": "b" * 64}, SECOND_APP),
                                    ("2", {"second_e2e_installed": None}, SECOND),
                                    ("3", {"second_passes": False}, SECOND)):
        (tmp_path / name).mkdir()
        generator = _two_tied(tmp_path / name, monkeypatch, **keywords)
        with pytest.raises(SystemExit, match=problem):
            generator.state_synth_claim("2026-11-26")
    (tmp_path / "4").mkdir()
    generator = _two_tied(tmp_path / "4", monkeypatch)
    before = json.loads((tmp_path / "4/part1-claims.json").read_text())
    assert any(SECOND in problem for problem in generator._tie_problems(before)), "a second claim that is not the record was taken as tied"
    claims, _ = generator.state_synth_claim("2026-11-26")
    for profile_id in (SYNTH_IN_JAMMER, SECOND):
        plugin = _claim(claims, profile_id)["plugin"]
        assert plugin["apk_sha256"] == "a" * 64 and plugin["source_digest"] == "d" * 64
        assert plugin["parts_sha256"] == _record()["parts_sha256"] and plugin["toolchain"] == TOOLCHAIN
        assert _claim(claims, profile_id)["measured_on"] == "2026-11-26"
    assert generator._tie_problems(claims) == []
    # A tied plug-in with no claim at all is not tied.
    claims["profiles"] = [claim for claim in claims["profiles"] if claim["profile_id"] != SECOND]
    assert any(SECOND in problem and "no claim" in problem for problem in generator._tie_problems(claims))
    with pytest.raises(SystemExit, match="no claim"):
        (tmp_path / "4/part1-claims.json").write_text(json.dumps(claims))
        generator.state_synth_claim("2026-11-26")


def test_a_restated_digest_is_stated_in_every_tied_claim(tmp_path, monkeypatch):
    generator = _two_tied(tmp_path, monkeypatch)
    claims, _ = generator.state_synth_claim("2026-11-26")
    (tmp_path / "part1-claims.json").write_text(json.dumps(claims))
    monkeypatch.setattr(generator, "_environment", lambda: {})
    monkeypatch.setattr(generator, "_toolchain", lambda env: dict(TOOLCHAIN))
    monkeypatch.setattr(generator, "_built_here", lambda env: ("f" * 64, dict(PARTS)))
    claims, written = generator.restate_synth_digest("2026-11-27")
    assert json.loads(written[generator.BUILD_RECORD])["source_digest"] == "f" * 64
    assert [_claim(claims, profile_id)["plugin"]["source_digest"] for profile_id in (SYNTH_IN_JAMMER, SECOND)] == ["f" * 64] * 2
    assert generator._tie_problems(claims, json.loads(written[generator.BUILD_RECORD])) == []


def test_the_end_to_end_run_expects_the_recorded_version_for_every_tied_plug_in(monkeypatch):
    import run_part2_e2e
    generator = _generator()
    monkeypatch.setattr(generator, "recorded_version", lambda: ("0.1.1", 2))
    monkeypatch.setattr(generator, "TIED", {**generator.TIED, SECOND: SECOND_APP})
    monkeypatch.setitem(sys.modules, "probe_to_facts", generator)
    claim = {"profile_id": SECOND, "plugin": {"version_name": "0.1.0", "version_code": 1}}
    assert run_part2_e2e.expected_version(claim) == ("0.1.1", 2)
    assert run_part2_e2e.expected_version({**claim, "profile_id": "another"}) == ("0.1.0", 1)


def test_a_claim_may_state_how_many_notes_the_plug_in_sounds_at_once():
    """`voice_count` in a claim goes into the profile, after the policy for a note beyond it."""
    generator = _generator()
    claims = json.loads((Path(__file__).parent / "part1-claims.json").read_text())
    _, profiles = generator.build_aap(claims)
    assert profiles[SYNTH_IN_JAMMER]["voice_count"] == 16, "MeloPresto Synth's claim states its sixteen voices"
    assert list(profiles[SYNTH_IN_JAMMER])[5:7] == ["voice_allocation_policy", "voice_count"]
    assert "voice_count" not in profiles["dexed-aap-0-9"], "a claim that states none makes a profile that states none"
    assert '"voice_count": 16,' in generator.profile_text(profiles[SYNTH_IN_JAMMER])
    for refused in (0, 65, "16", 1.5, True):
        _claim(claims, SYNTH_IN_JAMMER)["voice_count"] = refused
        with pytest.raises(SystemExit, match="voice_count"):
            generator.build_aap(claims)


# --- a package with more than one plug-in: the one measured is named ---------------------------

def test_a_plan_names_the_plug_in_of_a_package_that_holds_more_than_one():
    """MeloPresto Jammer's package holds MeloPresto Synth and MeloPresto Singer in one service. A driver
    told `--plugin-id` names that plug-in in every case of every plan it hands the measuring host,
    which opens the plug-in by that identifier and refuses a package of several plug-ins that names none."""
    pytest.importorskip("numpy")
    import run_measure
    plan = aap_plan.readiness_plan("com.melopresto.jammer")
    assert all("plugin_id" not in case for case in plan["cases"])
    named = run_measure.for_plugin(plan, "urn:org.melopresto/singer")
    assert named["cases"] and all(case["plugin_id"] == "urn:org.melopresto/singer" for case in named["cases"])
    assert all("plugin_id" not in case for case in plan["cases"]), "the plan given was changed"
    assert run_measure.for_plugin(plan, None) == plan
    # A case that already names a plug-in keeps it.
    plan["cases"][0]["plugin_id"] = "urn:org.melopresto/synth"
    assert run_measure.for_plugin(plan, "urn:org.melopresto/singer")["cases"][0]["plugin_id"] == "urn:org.melopresto/synth"
    host = (Path(__file__).parent / "host/app/src/main/java/org/melopresto/conformance/aapmeasure/PlanRunner.java").read_text()
    assert 'findPlugin(packageName, spec.optString("plugin_id", ""))' in host
    assert "holds more than one plug-in" in host


def test_the_record_keeps_the_service_listing_of_the_plug_in_that_was_measured(tmp_path):
    """collect keeps, as an app's discovery, the service that lists the plug-in its cases ran, wherever
    that plug-in stands in the service's list."""
    pytest.importorskip("numpy")
    import run_measure
    services = [{"package": "org.other", "plugins": [{"plugin_id": "other"}]},
                {"package": "com.melopresto.jammer", "plugins": [{"plugin_id": "urn:org.melopresto/synth"}, {"plugin_id": "urn:org.melopresto/singer"}]}]
    notes = {"installed": {"com.melopresto.jammer": "a" * 64}, "installed_changed": False}
    for app, plugin_id in (("first", "urn:org.melopresto/synth"), ("second", "urn:org.melopresto/singer")):
        (tmp_path / app / "ready").mkdir(parents=True)
        (tmp_path / app / "ready/summary.json").write_text(json.dumps({
            "notes": notes, "discovery": {"services": services},
            "cases": {"ready_note": {"package": "com.melopresto.jammer", "plugin_id": plugin_id, "sounds": True}}}))
    record = run_measure.collect(tmp_path)
    for app in ("first", "second"):
        assert record["apps"][app]["discovery"]["package"] == "com.melopresto.jammer", app
    claims = {"profiles": [{"profile_id": "p", "measured_app": "second", "plugin": {"package": "com.melopresto.jammer", "plugin_id": "urn:org.melopresto/singer"},
                            "facts": [{"domain": "protocols", "key": "k", "value": True, "evidence": [{"ready_case": "ready_note", "shows": True}]}]}]}
    assert aap_claims.failures(claims, record) == []


def test_collecting_with_merge_replaces_only_the_apps_measured_again():
    pytest.importorskip("numpy")
    import run_measure
    stored = {"apps": {"dexed": {"ready": 1}, "melopresto_synth_in_jammer": {"ready": 2}}}
    merged = run_measure.merged_apps(stored, {"apps": {"melopresto_synth_in_jammer": {"ready": 3}, "melopresto_singer_in_jammer": {"ready": 4}}})
    assert merged == {"apps": {"dexed": {"ready": 1}, "melopresto_synth_in_jammer": {"ready": 3}, "melopresto_singer_in_jammer": {"ready": 4}}}
    assert stored["apps"]["melopresto_synth_in_jammer"] == {"ready": 2}
    with pytest.raises(SystemExit):
        run_measure.merged_apps(stored, {"apps": {}})


def test_every_plug_in_the_library_offers_has_a_tied_claim():
    """The generator's table of plug-ins in MeloPresto Jammer's package names exactly the identifiers the
    plug-in library offers (its two unique-id constants), so no plug-in ships without a claim tied to
    the build record."""
    import re
    generator = _generator()
    plugin = Path(__file__).resolve().parents[3] / "apps/melopresto-synth-aap/plugin/src"
    offered = set(re.findall(r'pub const (?:PLUGIN|SINGER)_UNIQUE_ID: &str = "([^"]+)"', (plugin / "plugin.rs").read_text() + (plugin / "singer.rs").read_text()
                             + (plugin / "metadata.rs").read_text() + (plugin / "lib.rs").read_text()))
    assert len(offered) == 2, offered
    claims = json.loads((Path(__file__).parent / "part1-claims.json").read_text())
    tied = {claim["plugin"]["plugin_id"] for claim in claims["profiles"] if claim["profile_id"] in generator.TIED}
    assert tied == offered
    assert all(claim["plugin"]["package"] == generator.JAMMER_PACKAGE for claim in claims["profiles"] if claim["profile_id"] in generator.TIED)


# --- MeloPresto Jammer makes no synthesizer's sound itself: what the screen driver waits for ---

def test_the_screen_driver_names_no_synthesizer_inside_the_app():
    import run_part3_jammer as part3
    assert "built_in" not in part3.APPS
    assert not any("built" in spec["label"].lower() for spec in part3.APPS.values())
    assert not hasattr(part3, "measure_built_in_run")
    # MeloPresto Singer as it is chosen on the menu, and as the app starts it by itself with nothing stored.
    assert part3.APPS["melopresto_synth"]["package"] == "com.melopresto.jammer"
    started = part3.APPS["melopresto_singer_as_started"]
    assert started["as_started"] and started["package"] == "com.melopresto.jammer" and started["tolerance_cents"] == 1.0
    assert "melopresto_singer_as_started" not in part3.GATED_APPS and "melopresto_synth" not in part3.GATED_APPS


def test_a_third_party_synthesizer_that_gives_way_is_read_from_the_notice_and_the_status():
    import run_part3_jammer as part3
    stopped = ["Synthesizer", "MeloPresto Singer, version 0.1.0 (1)", "Dexed AAP, version 1.0.0 (130)",
               "MeloPresto Singer plays. It is sent each note's lattice position, the tuning and the motion values (MeloPresto Support) (profile melopresto-singer-in-jammer-0-1).",
               "Dexed AAP stopped. MeloPresto Jammer went to MeloPresto Singer."]
    read = part3.gave_way(stopped)
    assert read == {"notice_on_screen": "Dexed AAP stopped. MeloPresto Jammer went to MeloPresto Singer.", "default_synth_plays": True}
    starting = part3.gave_way(stopped[:3] + ["Starting MeloPresto Singer. Notes are silent until it is ready.", stopped[-1]])
    assert starting["notice_on_screen"] and not starting["default_synth_plays"]
    assert part3.gave_way(["Dexed AAP plays. Each note is sent its own pitch."]) == {"notice_on_screen": None, "default_synth_plays": False}


def test_the_state_in_which_no_synthesizer_can_sound_is_read_from_its_notice_its_status_and_retry():
    import run_part3_jammer as part3
    silent = ["Synthesizer", "MeloPresto Singer, version 0.1.0 (1)",
              "No synthesizer plays. Notes are silent; each is still recorded and sent to a chosen MIDI destination.",
              "No synthesizer can sound: MeloPresto Singer stopped again. The button-field still plays, in silence: every note is recorded and "
              "sent to a chosen MIDI destination. Tap Retry to start MeloPresto Singer again.", "Retry"]
    read = part3.no_synthesizer(silent)
    assert read["notice_on_screen"].startswith("No synthesizer can sound: MeloPresto Singer stopped again.")
    assert read["status_says_no_synthesizer_plays"] and read["retry_is_offered"] and read["silent_state"]
    playing = part3.no_synthesizer(["MeloPresto Singer plays.", "MeloPresto Singer stopped, and MeloPresto Jammer started it again."])
    assert playing == {"notice_on_screen": None, "status_says_no_synthesizer_plays": False, "retry_is_offered": False, "silent_state": False}
    # The notice without the control, or the control without the notice, is not the state.
    assert not part3.no_synthesizer(silent[:-1])["silent_state"]
    assert not part3.no_synthesizer(["Retry"])["silent_state"]


def test_recorded_instances_are_told_apart_by_their_package():
    import run_part3_jammer as part3
    # A new start with nothing stored starts MeloPresto Singer by itself, so a run's recording holds its instance
    # beside the chosen synthesizer's; and MeloPresto Singer is started again when a third-party one stops.
    instances = [{"stem": "001", "facts": {"package": "com.melopresto.jammer"}},
                 {"stem": "002", "facts": {"package": "org.androidaudioplugin.ports.juce.dexed"}},
                 {"stem": "003", "facts": {"package": "com.melopresto.jammer"}}]
    assert [item["stem"] for item in part3.instances_of(instances, "org.androidaudioplugin.ports.juce.dexed")] == ["002"]
    assert [item["stem"] for item in part3.instances_of(instances, part3.JAMMER)] == ["001", "003"]
    assert part3.instances_of(instances, "org.example.none") == []


def test_the_lifecycle_cases_include_the_synthesizers_process_stopped_from_outside():
    import run_part3_jammer as part3
    assert {"plugin-stopped", "plugin-removed", "background", "takes-over-while-held", "midi-destination", "binding", "stale-window",
            "plugin-hangs", "synth-process-killed", "lesson-click",
            "stored-choice", "leave-and-return", "loud-click", "native-libraries", "audio-focus", "held-level"} == set(part3.LIFECYCLE_CASES)
    assert part3.SYNTH_PROCESS == "com.melopresto.jammer:synth"


def _lesson_click(rate, hz, level, seconds, decay_seconds=0.006):
    """A click as `engine/src/lesson_click.rs` computes it (`click_sample`), for the reader's tests."""
    import numpy as np
    frames = int(seconds * rate)
    n = np.arange(frames)
    t = n / rate
    return (level * np.exp(-t / decay_seconds) * (1.0 - n / frames) * np.sin(2 * np.pi * hz * t)).astype(np.float32)


def test_the_lesson_clicks_stated_facts_are_read_from_the_engines_source():
    import run_part3_jammer as part3
    facts = part3.lesson_click_facts()
    assert facts == {"seconds": 0.030, "click_hz": 1000.0, "accent_hz": 1500.0, "click_level": 0.35, "accent_level": 0.5}
    # The decay the test's own click uses is the engine's.
    assert "const CLICK_DECAY_SECONDS: f32 = 0.006;" in part3.LESSON_CLICK_SOURCE.read_text()


def test_an_ordinary_and_an_accented_click_in_a_silent_stream_are_found_and_pass():
    import numpy as np
    import run_part3_jammer as part3
    facts = part3.lesson_click_facts()
    for rate in (48_000, 44_100):
        stream = np.zeros(rate, dtype=np.float32)
        click = _lesson_click(rate, facts["click_hz"], facts["click_level"], facts["seconds"])
        accent = _lesson_click(rate, facts["accent_hz"], facts["accent_level"], facts["seconds"])
        stream[4_000:4_000 + len(click)] += click
        stream[30_000:30_000 + len(accent)] += accent
        bursts = part3.sound_bursts(stream, rate)
        assert len(bursts) == 2
        judged = part3.judge_clicks(bursts, rate, facts, taken_ons=0, taken_offs=0)
        assert judged["pass"], judged
        assert [click["kind"] for click in judged["clicks"]] == ["click", "accent"]
        # A note taken for a click is a failure, whatever the stream holds.
        assert not part3.judge_clicks(bursts, rate, facts, taken_ons=1, taken_offs=1)["pass"]


def test_a_stream_that_is_not_the_two_clicks_fails():
    import numpy as np
    import run_part3_jammer as part3
    facts = part3.lesson_click_facts()
    rate = 48_000
    assert part3.sound_bursts(np.zeros(rate, dtype=np.float32), rate) == []
    assert not part3.judge_clicks([], rate, facts, 0, 0)["pass"], "no click at all"
    stream = np.zeros(rate, dtype=np.float32)
    # A held note in place of a click: far longer than 30 ms.
    stream[4_000:28_000] += (0.3 * np.sin(2 * np.pi * 1000.0 * np.arange(24_000) / rate)).astype(np.float32)
    accent = _lesson_click(rate, facts["accent_hz"], facts["accent_level"], facts["seconds"])
    stream[36_000:36_000 + len(accent)] += accent
    judged = part3.judge_clicks(part3.sound_bursts(stream, rate), rate, facts, 0, 0)
    assert not judged["pass"] and not judged["clicks"][0]["no_longer_than_stated"]
    # A click at twice its stated level, and one at another pitch.
    for wrong in (_lesson_click(rate, facts["click_hz"], 2 * facts["click_level"], facts["seconds"]),
                  _lesson_click(rate, 700.0, facts["click_level"], facts["seconds"])):
        stream = np.zeros(rate, dtype=np.float32)
        stream[4_000:4_000 + len(wrong)] += wrong
        stream[30_000:30_000 + len(accent)] += accent
        assert not part3.judge_clicks(part3.sound_bursts(stream, rate), rate, facts, 0, 0)["pass"]


# --- Part 4 on the emulator, after MeloPresto Jammer's own sound production was removed: what the added cases read ---

PLAYS = "MeloPresto Singer plays. It is sent each note's lattice position, the tuning and the motion values (MeloPresto Support) (profile melopresto-singer-in-jammer-0-1)."
NONE_PLAYS = "No synthesizer plays. Notes are silent; each is still recorded and sent to a chosen MIDI destination."
NONE_CAN = ("No synthesizer can sound: MeloPresto Singer stopped again. The button-field still plays, in silence: every note is recorded and "
            "sent to a chosen MIDI destination. Tap Retry to start MeloPresto Singer again.")


def test_the_apps_store_of_choices_is_written_and_read_as_android_keeps_it():
    import run_part3_jammer as part3
    before = {"format": "jammer-outputs/2", "synth.identity": "built-in", "synth.label": "Built-in", "synth.preset": "-1"}
    xml = part3.store_xml(before)
    assert xml.startswith("<?xml version='1.0' encoding='utf-8' standalone='yes' ?>\n<map>\n") and xml.endswith("</map>\n")
    assert '    <string name="synth.identity">built-in</string>\n' in xml
    assert part3.parse_store(xml) == before
    # A value with a character XML reserves comes back as it went in.
    odd = {"synth.label": "A & B <x>"}
    assert "A &amp; B &lt;x&gt;" in part3.store_xml(odd) and part3.parse_store(part3.store_xml(odd)) == odd
    assert part3.parse_store("") == {}


def test_a_stored_choice_that_is_dropped_leaves_melopresto_synth_playing_and_nothing_that_names_it():
    import run_part3_jammer as part3
    menu = ["Synthesizer", "MeloPresto Singer, version 0.1.0 (1)", "Dexed AAP, version 1.0.0 (130)", PLAYS]
    good = part3.dropped_choice(menu, {"format": "jammer-outputs/3"})
    assert good["pass"] and good["default_synth_plays"] and not good["texts_that_name_the_stored_choice"] and not good["a_notice_says_a_synthesizer_gave_way"]
    # The fault this case is for: a notice that names what was stored.
    named = part3.dropped_choice(menu + ["Built-in is no longer installed. MeloPresto Jammer went to MeloPresto Singer."], {"format": "jammer-outputs/3"})
    assert not named["pass"] and named["texts_that_name_the_stored_choice"] and named["a_notice_says_a_synthesizer_gave_way"]
    # What was stored must be gone from the store, and the store must be under the rule in force.
    assert not part3.dropped_choice(menu, {"format": "jammer-outputs/3", "synth.identity": "built-in"})["pass"]
    assert not part3.dropped_choice(menu, {"format": "jammer-outputs/2"})["pass"]
    assert not part3.dropped_choice(["Synthesizer", NONE_PLAYS], {"format": "jammer-outputs/3"})["pass"]


def test_the_menus_state_says_whether_the_notice_and_retry_agree_with_what_sounds():
    import run_part3_jammer as part3
    playing = part3.menu_state(["Synthesizer", PLAYS, "MeloPresto Singer stopped, and MeloPresto Jammer started it again."])
    assert playing == {"status": PLAYS, "a_synthesizer_plays": True, "says_none_can_sound": False, "retry_is_offered": False,
                       "notice": "MeloPresto Singer stopped, and MeloPresto Jammer started it again.", "the_screen_agrees_with_itself": True}
    silent = part3.menu_state(["Synthesizer", NONE_PLAYS, NONE_CAN, "Retry"])
    assert silent["says_none_can_sound"] and silent["retry_is_offered"] and not silent["a_synthesizer_plays"] and silent["the_screen_agrees_with_itself"]
    assert silent["notice"] == NONE_CAN
    # The fault of round 2's item 2: a synthesizer plays, and the notice still says that none can, with no Retry.
    stale = part3.menu_state(["Synthesizer", PLAYS, NONE_CAN])
    assert stale["a_synthesizer_plays"] and stale["says_none_can_sound"] and not stale["the_screen_agrees_with_itself"]
    # Retry without the notice, the notice without Retry, and Retry while one plays are each a disagreement.
    assert not part3.menu_state([NONE_PLAYS, "Retry"])["the_screen_agrees_with_itself"]
    assert not part3.menu_state([NONE_PLAYS, NONE_CAN])["the_screen_agrees_with_itself"]
    assert not part3.menu_state([PLAYS, "Retry"])["the_screen_agrees_with_itself"]
    starting = part3.menu_state(["Starting MeloPresto Singer. Notes are silent until it is ready."])
    assert starting["status"].startswith("Starting") and not starting["a_synthesizer_plays"] and starting["the_screen_agrees_with_itself"]
    assert starting["notice"] is None


def test_the_native_libraries_of_a_process_are_read_from_its_memory_map():
    import run_part3_jammer as part3
    main_maps = """7a00000000-7a00100000 r--p 00000000 fe:2c 100 /data/app/~~x==/com.melopresto.jammer-y==/base.apk!/lib/arm64-v8a/libmelopresto_jammer_engine.so
7a00100000-7a00200000 r-xp 00100000 fe:2c 100 /data/app/~~x==/com.melopresto.jammer-y==/base.apk!/lib/arm64-v8a/libmelopresto_jammer_engine.so
7a10000000-7a10100000 r-xp 00000000 fe:2c 100 /data/app/~~x==/com.melopresto.jammer-y==/base.apk!/lib/arm64-v8a/libc++_shared.so
7b00000000-7b00100000 r-xp 00000000 fe:00 200 /system/lib64/libandroid_runtime.so
7c00000000-7c00100000 rw-p 00000000 00:00 0 [anon:libc_malloc]
"""
    synth_maps = main_maps.replace("libmelopresto_jammer_engine.so", "libmelopresto_synth_aap.so")
    assert part3.app_libraries(main_maps) == ["libc++_shared.so", "libmelopresto_jammer_engine.so"], "the mappings that are code, by the library's own name"
    # A library stored uncompressed in the package is mapped out of the package file: the map names the package and an offset.
    ranges = {"lib/arm64-v8a/libmelopresto_jammer_engine.so": {"offset": 0x2E70000, "length": 4255352, "stored": True},
              "lib/arm64-v8a/libmelopresto_synth_aap.so": {"offset": 0x3280000, "length": 2022432, "stored": True}}
    apk = "/data/app/~~x==/com.melopresto.jammer-y==/base.apk"
    from_the_package = f"""7a00000000-7a00200000 r--p 00000000 fe:2c 100 {apk}
7a10000000-7a10100000 r--p 02e70000 fe:2c 100 {apk}
7a10100000-7a10300000 r-xp 02f70000 fe:2c 100 {apk}
7a20000000-7a20004000 r--p 03280000 fe:2c 100 {apk}
"""
    assert part3.app_libraries(from_the_package, ranges) == ["libmelopresto_jammer_engine.so"], "the synthesizer's library is read here, and is not mapped as code"
    assert part3.app_libraries(from_the_package + f"7a30000000-7a30100000 r-xp 03300000 fe:2c 100 {apk}\n", ranges) == [
        "libmelopresto_jammer_engine.so", "libmelopresto_synth_aap.so"]
    assert part3.app_libraries(from_the_package) == [], "with no offsets known, the package's mappings name no library"
    judged = part3.judge_libraries(part3.app_libraries(main_maps), part3.app_libraries(synth_maps))
    assert judged["pass"] and judged["main_process_maps_the_synthesizers_library"] is False and judged["synth_process_maps_the_synthesizers_library"] is True
    # The fault: the main process maps the library that holds sound production.
    both = part3.judge_libraries(part3.app_libraries(main_maps + synth_maps), part3.app_libraries(synth_maps))
    assert not both["pass"] and both["main_process_maps_the_synthesizers_library"]
    assert not part3.judge_libraries(part3.app_libraries(main_maps), [])["pass"], "the synthesizer's process must be seen to map its library"
    assert not part3.judge_libraries([], part3.app_libraries(synth_maps))["pass"], "the main process must be seen to map the engine"


def test_a_tone_is_found_in_a_stream_under_other_sound_and_the_streams_peak_is_judged_against_full_scale():
    import run_part3_jammer as part3
    rate = 48000
    t = np.arange(rate) / rate
    chord = 0.3 * np.sin(2 * np.pi * 220 * t) + 0.3 * np.sin(2 * np.pi * 330 * t) + 0.2 * np.sin(2 * np.pi * 440 * t)
    click = np.zeros(rate)
    n = int(0.030 * rate)
    click[20000:20000 + n] = 0.5 * np.exp(-np.arange(n) / rate / 0.006) * np.sin(2 * np.pi * 1500 * np.arange(n) / rate)
    alone, with_click = part3.tone_level(chord, rate, 1500.0), part3.tone_level(chord + click, rate, 1500.0)
    assert alone < 0.01 and with_click > 0.05, (alone, with_click)
    judged = part3.judge_loud_click(chord, np.clip(chord + click, -1.0, 1.0), rate, {"accent_hz": 1500.0, "accent_level": 0.5, "seconds": 0.030})
    assert judged["pass"] and judged["no_sample_passes_full_scale"] and judged["the_accent_is_in_the_stream"]
    assert judged["highest_sample_with_the_click"] <= 1.0 and judged["highest_sample_of_the_note_alone"] == pytest.approx(float(np.max(np.abs(chord))))
    # The accent is found where it is, within a quarter of its length, and the note's level just before it is read there.
    assert abs(judged["accent_found_at_seconds"] - 20000 / rate) <= 0.030 / 4 + 1e-9
    assert 0.5 < judged["level_of_the_note_just_before_the_accent"] <= float(np.max(np.abs(chord))) + 1e-9
    assert judged["plain_sum_would_reach"] == pytest.approx(judged["level_of_the_note_just_before_the_accent"] + 0.5)
    # The fault: a sample past full scale.
    over = part3.judge_loud_click(chord, 1.3 * (chord + click), rate, {"accent_hz": 1500.0, "accent_level": 0.5, "seconds": 0.030})
    assert not over["pass"] and not over["no_sample_passes_full_scale"]
    # A recording with no click in it is not a pass either.
    assert not part3.judge_loud_click(chord, chord, rate, {"accent_hz": 1500.0, "accent_level": 0.5, "seconds": 0.030})["pass"]


def test_the_audio_focus_is_read_from_androids_own_statement_and_from_the_apps_log():
    import run_part3_jammer as part3
    dump = """Audio Focus stack entries (last is top of stack):
  source:android.os.BinderProxy@1 -- pack: com.example.other -- client: a -- gain: GAIN -- flags: -- loss: LOSS -- notified: true -- uid: 10001 -- attr: AudioAttributes: usage=USAGE_MEDIA content=CONTENT_TYPE_MUSIC -- sdk:36
  source:android.os.BinderProxy@2 -- pack: com.melopresto.jammer -- client: b -- gain: GAIN -- flags: -- loss: none -- notified: true -- uid: 10200 -- attr: AudioAttributes: usage=USAGE_GAME content=CONTENT_TYPE_MUSIC flags=0x800 tags= bundle=null -- sdk:36

 Focus owner by focus only (no ducking): false
"""
    entry = part3.focus_entry(dump, "com.melopresto.jammer")
    assert entry == {"gain": "GAIN", "loss": "none", "usage": "USAGE_GAME", "content": "CONTENT_TYPE_MUSIC", "top_of_the_stack": True}
    assert part3.focus_entry(dump, "com.example.other")["top_of_the_stack"] is False
    assert part3.focus_entry(dump, "org.example.none") is None
    log = "11-25 23:00:01.000  1  1 I JammerOutputs: audio focus change -2\n11-25 23:00:05.000  1  1 I JammerOutputs: audio focus change 1\nother line\n"
    assert part3.focus_changes(log) == [-2, 1]


def test_the_retry_control_is_found_by_its_whole_label_not_inside_the_notice_that_names_it():
    import run_part3_jammer as part3
    # As the screen lists them: the notice comes before the control, and the notice says "Tap Retry …".
    texts = [("Synthesizer", 540, 900), (NONE_PLAYS, 540, 1500), (NONE_CAN, 540, 1650), ("Retry", 160, 1800)]
    assert part3.find_text("Retry", texts)[0] == NONE_CAN, "a search for a part finds the notice"
    assert part3.find_exact("Retry", texts) == ("Retry", 160, 1800)
    assert part3.find_exact("Retry", texts[:-1]) is None


def test_the_synthesizer_with_none_stored_is_melopresto_singer_and_melopresto_synth_is_chosen_on_the_menu():
    import run_part3_jammer as part3
    assert part3.DEFAULT_SYNTH == "MeloPresto Singer" and part3.DEFAULT_SYNTH_PLAYS == "MeloPresto Singer plays."
    assert part3.WENT_TO_THE_DEFAULT_SYNTH == "MeloPresto Jammer went to MeloPresto Singer."
    assert part3.STARTED_AGAIN == "MeloPresto Singer stopped, and MeloPresto Jammer started it again."
    started = part3.APPS["melopresto_singer_as_started"]
    assert started["as_started"] and started["label"] == "MeloPresto Singer"
    assert part3.APPS["melopresto_synth"]["label"] == "MeloPresto Synth" and not part3.APPS["melopresto_synth"].get("as_started")
    assert part3.LIMITER_CEILING == 0.95
    assert not {"melopresto_synth", "melopresto_singer", "melopresto_singer_as_started"} & set(part3.GATED_APPS)
