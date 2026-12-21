#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Generate the root SYNTH_COMPATIBILITY.md from the real-time export conformance records.

Standard library only. Every fact in the generated tables is read from these
JSON records, never guessed or embellished:

  sdk/realtime-export/profiles/*.json
  sdk/conformance/realtime-export/android-aap/part1-claims.json
  sdk/conformance/realtime-export/results/stage1-facts.json
  sdk/conformance/realtime-export/results/stage2-facts.json
  sdk/conformance/realtime-export/results/stage4-facts.json
  sdk/conformance/realtime-export/results/score-clap-e2e.json
  sdk/conformance/realtime-export/results/android-usb-midi-mac-synths.json
  sdk/conformance/realtime-export/results/ios-usb-midi-mac-synths.json
  sdk/conformance/realtime-export/hosted-synth/hosted-results.json

A profile's own facts (domain, key, value) decide its "Verified Pitch
Carriers" and "Caveats" cells through the small fixed tables below; a field
this script cannot find in the records is written as "Not recorded" rather
than invented. A link in an evidence column is included only when the file
it names exists in this checkout.

Usage:
    python3 tools/generate_compatible_synths.py            (write SYNTH_COMPATIBILITY.md)
    python3 tools/generate_compatible_synths.py --check     (verify it is current; exit 1 if stale)
"""
from __future__ import annotations

import argparse
import difflib
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
PROFILES_DIR = ROOT / "sdk/realtime-export/profiles"
RESULTS_DIR = ROOT / "sdk/conformance/realtime-export/results"
PART1_CLAIMS = ROOT / "sdk/conformance/realtime-export/android-aap/part1-claims.json"
SCORE_CLAP_E2E = RESULTS_DIR / "score-clap-e2e.json"
CONFORMANCE_DIR = ROOT / "sdk/conformance/realtime-export"
HOSTED_RESULTS = CONFORMANCE_DIR / "hosted-synth/hosted-results.json"
ANDROID_USB_MIDI_MAC_RESULTS = RESULTS_DIR / "android-usb-midi-mac-synths.json"
IOS_USB_MIDI_MAC_RESULTS = RESULTS_DIR / "ios-usb-midi-mac-synths.json"
OUTPUT = ROOT / "SYNTH_COMPATIBILITY.md"

GENERATE_COMMAND = "python3 tools/generate_compatible_synths.py"
CHECK_COMMAND = "python3 tools/generate_compatible_synths.py --check"

NOT_RECORDED = "Not recorded"

ROUTE_LABELS = {
    "vst3": "VST3 plug-in (hosted)",
    "clap": "CLAP plug-in (hosted)",
    "aap": "AAP (Android audio plug-in)",
    "auv3": "AUv3 (iOS Audio Unit extension)",
}

CATEGORY_LABELS = {
    "melo_compatible": "MeloPresto-native route",
    "legacy": "Legacy protocol",
}

HOSTED_CATEGORY_ORDER = {
    "standalone": 0,
    "clap": 1,
    "vst3": 2,
}

# Status strings recorded in live USB-MIDI conformance JSON -> human-readable
# Result & Date prefix. Third-party default patches and generic-MPE negative
# controls render as clear non-failure labels, never "FAIL".
LIVE_STATUS_LABELS = {
    "pass": "PASS",
    "fail": "FAIL",
    "not_applicable": "Not applicable (third-party default)",
    "requires_named_profile": "Requires named profile",
    "mac_control_pass": "PASS (Mac-side control)",
    "mac_control_solo_pass": "Solos PASS, chord not passed (Mac-side control)",
}

# (domain, key) -> label shown in "Verified Pitch Carriers" when the fact's
# recorded value is boolean True.
BOOLEAN_CARRIERS: list[tuple[tuple[str, str], str]] = [
    (("microtuning", "vst3_note_on_tuning"), "VST3 Note Expression tuning (note-on)"),
    (("microtuning", "vst3_tuning_expression"), "VST3 tuning note expression (continuous)"),
    (("microtuning", "clap_tuning_expression"), "CLAP tuning note expression"),
    (("microtuning", "mpe"), "MPE per-note pitch bend"),
    (("microtuning", "mts"), "MTS (MIDI Tuning Standard) bulk dump"),
    (("microtuning", "mts_esp_client"), "MTS-ESP client"),
    (("microtuning", "melo_native_midi2"), "MeloPresto Support native MIDI 2.0 state"),
    (("microtuning", "midi2_note_on_pitch"), "MIDI 2.0 Note On Pitch 7.9"),
    (("microtuning", "midi2_per_note_pitch_bend"), "MIDI 2.0 per-note pitch bend"),
    (("microtuning", "midi2_registered_per_note_pitch"), "MIDI 2.0 Pitch 7.25 registered per-note controller"),
]

# (domain, key) -> formatter shown whenever the fact is present, regardless of its value.
VALUE_CARRIERS: list[tuple[tuple[str, str], Any]] = [
    (
        ("microtuning", "channel_pitch_bend_range_semitones"),
        lambda value: f"Whole-plug-in pitch bend ({value} semitones, not per note)",
    ),
]

# (domain, key, value) -> caveat text. Each line is tied to one specific recorded fact value.
CAVEAT_RULES: list[tuple[tuple[str, str], Any, str]] = [
    (
        ("ordering", "mpe_pitch_bend_follows_note_on"),
        False,
        "A pitch bend for a note can arrive before that note's Note On, not only after it.",
    ),
    (
        ("microtuning", "mpe_enable"),
        "already_on",
        "MPE (MIDI Polyphonic Expression) is already enabled; a configuration message is neither needed nor honored.",
    ),
    (
        ("microtuning", "mpe_enable"),
        "receiver_setting",
        "MPE (MIDI Polyphonic Expression) must be turned on by a setting in the receiver itself, not by a configuration message.",
    ),
    (
        ("microtuning", "mpe_pitch_bend_range_settable"),
        False,
        "The MPE (MIDI Polyphonic Expression) pitch-bend range is fixed and cannot be changed by RPN (Registered Parameter Number) 0.",
    ),
    (
        ("ordering", "note_identity"),
        "key",
        "Two notes sounded together on the same key are not told apart; the second can overwrite the first's pitch.",
    ),
    (
        ("ordering", "note_identity"),
        "note_id",
        "Notes are told apart by note identifier rather than by MIDI channel and key.",
    ),
    (
        ("microtuning", "mts_esp_held_note_follows"),
        False,
        "A note already sounding does not follow a later MTS-ESP retuning; only a new note picks up the change.",
    ),
    (
        ("microtuning", "mts_esp_per_channel"),
        False,
        "One MTS-ESP table is shared across every MIDI channel; the plug-in does not keep a separate table per channel.",
    ),
    (
        ("ordering", "mts_esp_note_identity"),
        "key",
        "As an MTS-ESP client, two notes sounded together on the same key are not told apart.",
    ),
]


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def collect_measured_on() -> dict[str, str]:
    """profile_id -> measured_on, read from the stage*-facts.json and part1-claims.json records."""
    dates: dict[str, str] = {}
    for name in ("stage1-facts.json", "stage2-facts.json", "stage4-facts.json"):
        path = RESULTS_DIR / name
        if not path.exists():
            continue
        for profile_id, profile in load_json(path).get("profiles", {}).items():
            if profile.get("measured_on"):
                dates.setdefault(profile_id, profile["measured_on"])
    if PART1_CLAIMS.exists():
        for profile in load_json(PART1_CLAIMS).get("profiles", []):
            if profile.get("measured_on"):
                dates.setdefault(profile["profile_id"], profile["measured_on"])
    return dates


def collect_score_clap_confirmations() -> dict[str, tuple[str, int, int]]:
    """profile_id -> (plugin_file, passing runs, total runs), from score-clap-e2e.json."""
    confirmations: dict[str, tuple[str, int, int]] = {}
    if not SCORE_CLAP_E2E.exists():
        return confirmations
    for plugin in load_json(SCORE_CLAP_E2E).get("plugins", []):
        runs = plugin.get("runs", [])
        passing = sum(1 for run in runs if run.get("profile_ok"))
        confirmations[plugin["profile_id"]] = (plugin.get("plugin_file", NOT_RECORDED), passing, len(runs))
    return confirmations


def load_profiles() -> list[dict[str, Any]]:
    """Every receiver profile, sorted by profile_id for a deterministic row order."""
    profiles = []
    for path in sorted(PROFILES_DIR.glob("*.json")):
        doc = load_json(path)
        if "profile_id" in doc:
            profiles.append(doc)
    profiles.sort(key=lambda profile: profile["profile_id"])
    return profiles


def load_hosted_results() -> dict[str, Any]:
    """Load the hosted Linux/Windows CI conformance summary record."""
    if not HOSTED_RESULTS.exists():
        raise SystemExit(f"{_display(HOSTED_RESULTS)} is missing")
    doc = load_json(HOSTED_RESULTS)
    if doc.get("schema_version") != "melo-hosted-synth-conformance/v1":
        raise SystemExit(f"{_display(HOSTED_RESULTS)} has unexpected schema_version")
    entries = list(doc.get("entries", []))
    entries.sort(
        key=lambda entry: (
            HOSTED_CATEGORY_ORDER.get(entry.get("category", ""), 99),
            entry.get("id", ""),
        )
    )
    return {**doc, "entries": entries}


def load_android_usb_midi_mac_results() -> dict[str, Any]:
    """Load the live Android USB-MIDI to macOS synthesizer conformance record."""
    return _load_usb_midi_mac_results(ANDROID_USB_MIDI_MAC_RESULTS)


def load_ios_usb_midi_mac_results() -> dict[str, Any]:
    """Load the live iOS USB-MIDI to macOS synthesizer conformance record."""
    return _load_usb_midi_mac_results(IOS_USB_MIDI_MAC_RESULTS)


def _load_usb_midi_mac_results(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise SystemExit(f"{_display(path)} is missing")
    doc = load_json(path)
    if doc.get("schema_version") != "melo-live-usb-midi-conformance/v1":
        raise SystemExit(f"{_display(path)} has unexpected schema_version")
    entries = list(doc.get("entries", []))
    entries.sort(key=lambda entry: entry.get("id", ""))
    return {**doc, "entries": entries}


def route_label(route_prefix: str | None) -> str:
    if route_prefix is None:
        return "MIDI port"
    if route_prefix.startswith("osc"):
        return "OSC (direct)"
    return ROUTE_LABELS.get(route_prefix, route_prefix)


def fact_values(facts: list[dict[str, Any]]) -> dict[tuple[str, str], Any]:
    return {(fact["domain"], fact["key"]): fact.get("value") for fact in facts}


def verified_pitch_carriers(
    profile_id: str, facts: list[dict[str, Any]], score_clap: dict[str, tuple[str, int, int]]
) -> str:
    present = fact_values(facts)
    carriers = [label for key, label in BOOLEAN_CARRIERS if present.get(key) is True]
    carriers += [formatter(present[key]) for key, formatter in VALUE_CARRIERS if key in present]
    if profile_id in score_clap:
        plugin_file, passing, total = score_clap[profile_id]
        carriers.append(
            f"Confirmed again via MeloPresto Score's CLAP export of {plugin_file} ({passing}/{total} runs)"
        )
    if not carriers:
        return "None confirmed by a microtuning fact in these records"
    return "; ".join(carriers)


def caveats(facts: list[dict[str, Any]]) -> str:
    present = fact_values(facts)
    notes = [text for key, value, text in CAVEAT_RULES if present.get(key) == value]
    if not notes:
        return "None recorded for this route"
    return " ".join(notes)


def status_and_date(profile: dict[str, Any], measured_on: dict[str, str]) -> str:
    category = profile.get("category")
    label = CATEGORY_LABELS.get(category, category or NOT_RECORDED)
    date = measured_on.get(profile["profile_id"])
    return f"{label} — measured {date}" if date else f"{label} — date {NOT_RECORDED.lower()}"


def format_evidence_links(paths: list[str]) -> str:
    links: list[str] = []
    seen: set[str] = set()

    def add(path_text: str) -> None:
        if path_text.startswith("http://") or path_text.startswith("https://"):
            if path_text not in seen:
                seen.add(path_text)
                links.append(f"[{path_text}]({path_text})")
            return
        base = path_text.split("#", 1)[0]
        if not (ROOT / base).is_file():
            # A few profiles record evidence relative to the conformance
            # directory rather than the repository root.
            relative = CONFORMANCE_DIR / base
            if not relative.is_file():
                return
            base = relative.relative_to(ROOT).as_posix()
        if base in seen:
            return
        seen.add(base)
        links.append(f"[{Path(base).name}]({base})")

    for entry in paths:
        add(entry)
    return "; ".join(links) if links else NOT_RECORDED


def profile_and_evidence(profile: dict[str, Any]) -> str:
    paths = [f"sdk/realtime-export/profiles/{profile['profile_id']}.json"]
    paths.extend(profile.get("source_evidence", []))
    return format_evidence_links(paths)


def hosted_evidence(entry: dict[str, Any]) -> str:
    paths = ["sdk/conformance/realtime-export/hosted-synth/hosted-results.json"]
    paths.extend(entry.get("evidence", []))
    return format_evidence_links(paths)


def escape_cell(text: str) -> str:
    return text.replace("|", "\\|")


def build_table(profiles: list[dict[str, Any]], measured_on: dict[str, str], score_clap: dict[str, tuple[str, int, int]]) -> list[str]:
    header = ["Synthesizer", "Platform / Route", "Verified Pitch Carriers", "Status & Date", "Caveats", "Profile & Evidence"]
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    for profile in profiles:
        row = [
            profile.get("display_name", NOT_RECORDED),
            route_label(profile.get("endpoint_match", {}).get("route_prefix")),
            verified_pitch_carriers(profile["profile_id"], profile.get("facts", []), score_clap),
            status_and_date(profile, measured_on),
            caveats(profile.get("facts", [])),
            profile_and_evidence(profile),
        ]
        lines.append("| " + " | ".join(escape_cell(cell) for cell in row) + " |")
    return lines


def build_hosted_section(hosted: dict[str, Any]) -> list[str]:
    doc_path = hosted.get("documentation", "sdk/conformance/realtime-export/hosted-synth/README.md")
    workflow_path = hosted.get("workflow", ".github/workflows/synth-conformance-hosted.yml")
    scope = hosted.get("scope", {})
    lines = [
        "## Hosted Linux/Windows conformance (GitHub-hosted CI)",
        "",
        "These passes run unattended on GitHub-hosted `ubuntu-24.04` and",
        f"`windows-2025` runners via [`{workflow_path}`]({workflow_path}), as",
        f"documented in [`{doc_path}`]({doc_path}) and recorded in",
        "[`hosted-results.json`](sdk/conformance/realtime-export/hosted-synth/hosted-results.json).",
        "Versions listed here reflect the exact upstream releases pinned and",
        "verified in hosted CI (for example, Odin 2 v2.4.2 rather than the earlier",
        "2.4.1 local probe record above, JS80P 4.1.1 VST3, and Helm 0.9.0 on",
        "`windows-2025` VST3).",
        "",
    ]
    if scope.get("proves"):
        lines.append(f"- **What hosted CI proves:** {scope['proves']}")
    if scope.get("does_not_prove"):
        lines.append(f"- **What hosted CI does not prove:** {scope['does_not_prove']}")
    if scope.get("proves") or scope.get("does_not_prove"):
        lines.append("")

    header = [
        "Synthesizer",
        "Format / Route",
        "Hosted Runners",
        "Verified Routes (Offline Headless)",
        "Caveats",
        "CI Evidence",
    ]
    lines += ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    for entry in hosted.get("entries", []):
        runners = ", ".join(f"`{r}`" for r in entry.get("runners", [])) or NOT_RECORDED
        routes = "; ".join(entry.get("verified_routes", [])) or NOT_RECORDED
        notes = " ".join(entry.get("caveats", [])) or "None recorded for this hosted run"
        row = [
            entry.get("synthesizer", NOT_RECORDED),
            entry.get("format_route", NOT_RECORDED),
            runners,
            routes,
            notes,
            hosted_evidence(entry),
        ]
        lines.append("| " + " | ".join(escape_cell(cell) for cell in row) + " |")
    return lines


def build_android_usb_midi_section(usb_live: dict[str, Any]) -> list[str]:
    return _build_live_usb_midi_section(
        usb_live=usb_live,
        heading="## Live Android USB-MIDI conformance (macOS synthesizers)",
        device_phrase="an Android device sending MIDI 1.0 over USB-MIDI to macOS CoreMIDI hosts",
        results_path=ANDROID_USB_MIDI_MAC_RESULTS,
    )


def build_ios_usb_midi_section(usb_live: dict[str, Any]) -> list[str]:
    return _build_live_usb_midi_section(
        usb_live=usb_live,
        heading="## Live iOS USB-MIDI conformance (macOS synthesizers)",
        device_phrase="an iOS device sending MIDI 1.0 over USB-MIDI (IDAM) to macOS CoreMIDI hosts",
        results_path=IOS_USB_MIDI_MAC_RESULTS,
    )


def _build_live_usb_midi_section(
    usb_live: dict[str, Any],
    heading: str,
    device_phrase: str,
    results_path: Path,
) -> list[str]:
    scope = usb_live.get("scope", {})
    evidence_rel = _display(results_path)
    lines = [
        heading,
        "",
        "These live rows were measured with MeloPresto™ Jammer running on",
        f"{device_phrase}",
        "with synchronous digital audio capture, as recorded in",
        f"[`{results_path.name}`]({evidence_rel}).",
        "",
    ]
    if scope.get("proves"):
        lines.append(f"- **What live USB-MIDI proves:** {scope['proves']}")
    if scope.get("does_not_prove"):
        lines.append(f"- **What live USB-MIDI does not prove:** {scope['does_not_prove']}")
    if scope.get("proves") or scope.get("does_not_prove"):
        lines.append("")

    header = [
        "Synthesizer",
        "Format / Host",
        "Mode / Profile",
        "Result & Date",
        "Measured Pitch Accuracy",
        "Notes",
        "Evidence",
    ]
    lines += ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    date_measured = usb_live.get("date_measured", NOT_RECORDED)
    for entry in usb_live.get("entries", []):
        status_raw = str(entry.get("status", NOT_RECORDED))
        status_text = LIVE_STATUS_LABELS.get(status_raw, status_raw.upper())
        status_label = f"{status_text} — measured {date_measured}"
        row = [
            entry.get("synthesizer", NOT_RECORDED),
            entry.get("format_host", NOT_RECORDED),
            entry.get("mode_profile", NOT_RECORDED),
            status_label,
            entry.get("measured_pitch_summary", NOT_RECORDED),
            entry.get("notes", "None recorded for this live run"),
            format_evidence_links([evidence_rel]),
        ]
        lines.append("| " + " | ".join(escape_cell(cell) for cell in row) + " |")
    return lines


HOW_TO_TEST = """\
## How to test and add a synth

The tables above list every synthesizer currently measured against MeloPresto's
real-time microtonal pitch export. Adding a new row means measuring a real
build and recording the measurement, never editing this file by hand.

### Hosted VST3 or CLAP plug-ins (desktop)

1. Follow [`sdk/conformance/realtime-export/probe/README.md`](sdk/conformance/realtime-export/probe/README.md)
   to build `vst3_pitch_probe` / `clap_pitch_probe` and measure the plug-in
   with `measure_f0.py`.
2. Verify end to end with `run_e2e.py` (and, for MeloPresto Score, with
   `run_score_e2e.py`).
3. State each fact and its measurement in `stage1-claims.json` (VST3),
   `stage2-claims.json` (CLAP) or `stage4-claims.json` (MTS-ESP), beside the
   probe tools.
4. Run `sdk/conformance/realtime-export/probe/probe_to_facts.py`. It checks
   every claim against the stored measurements and, only when they hold,
   writes `sdk/conformance/realtime-export/results/stage<N>-facts.json` and
   the plug-in's profile in `sdk/realtime-export/profiles/`.

### Hosted AAP plug-ins (Android)

Follow [`sdk/conformance/realtime-export/android-aap/README.md`](sdk/conformance/realtime-export/android-aap/README.md):
measure the installed build with `run_measure.py`, check the claims in
`part1-claims.json` with `aap_claims.py`, then run
`sdk/conformance/realtime-export/probe/probe_to_facts.py` to write the facts
and the build's profile, and `run_part2_e2e.py` for the end-to-end result
each profile cites.

### Hosted Linux/Windows conformance (CI)

Follow [`sdk/conformance/realtime-export/hosted-synth/README.md`](sdk/conformance/realtime-export/hosted-synth/README.md)
to add a pinned, SHA-256-verified synthesizer build to
[`.github/workflows/synth-conformance-hosted.yml`](.github/workflows/synth-conformance-hosted.yml)
and record its verified routes in
[`sdk/conformance/realtime-export/hosted-synth/hosted-results.json`](sdk/conformance/realtime-export/hosted-synth/hosted-results.json).

### Regenerate this file

After the conformance records or profile files change, regenerate this file
from the repository root:

```sh
{generate_command}
```

CI enforces that the committed file matches the records with:

```sh
{check_command}
```

### Open a pull request

Commit the updated claims, facts, profile (or hosted conformance record) and
this regenerated file together, and open a pull request following
[`CONTRIBUTING.md`](CONTRIBUTING.md). Please credit the synthesizer project
by its own name and version, and describe only what was measured — these
tables, like the records they come from, state facts, not opinions, about the
third-party projects they list.
""".format(generate_command=GENERATE_COMMAND, check_command=CHECK_COMMAND)


def render(
    profiles: list[dict[str, Any]],
    measured_on: dict[str, str],
    score_clap: dict[str, tuple[str, int, int]],
    hosted: dict[str, Any],
    android_usb_live: dict[str, Any],
    ios_usb_live: dict[str, Any],
) -> str:
    lines = [
        "<!-- SPDX-FileCopyrightText: 2026 MeloPresto LLC -->",
        "<!-- SPDX-License-Identifier: CC-BY-4.0 -->",
        "<!--",
        "  GENERATED FILE - do not hand-edit.",
        f"  Regenerate: {GENERATE_COMMAND}",
        f"  Verify in CI: {CHECK_COMMAND}",
        "  Generator: tools/generate_compatible_synths.py",
        "  Sources: sdk/realtime-export/profiles/*.json,",
        "           sdk/conformance/realtime-export/android-aap/part1-claims.json,",
        "           sdk/conformance/realtime-export/results/stage1-facts.json,",
        "           sdk/conformance/realtime-export/results/stage2-facts.json,",
        "           sdk/conformance/realtime-export/results/stage4-facts.json,",
        "           sdk/conformance/realtime-export/results/score-clap-e2e.json,",
        "           sdk/conformance/realtime-export/results/android-usb-midi-mac-synths.json,",
        "           sdk/conformance/realtime-export/results/ios-usb-midi-mac-synths.json,",
        "           sdk/conformance/realtime-export/hosted-synth/hosted-results.json",
        "-->",
        "# Synthesizer real-time pitch-export compatibility with MeloPresto™",
        "",
        "MeloPresto™ thanks every synthesizer project named below for making",
        "microtonal real-time pitch export possible to measure and verify.",
        "",
        "**Scope of this document:** The tables below report specific real-time",
        "pitch-export measurements only, not full MeloPresto™ synthesizer",
        "compatibility. No synthesizer has yet passed the future",
        "**MeloPresto™ Synth Compatibility Test Suite**. All synthesizers",
        "currently listed in this document are **Uncertified**: they have been",
        "observed working through this project's current real-time pitch-export",
        "conformance harness only.",
        "",
        "Each row reports what was actually measured or verified in CI for that",
        "project's build, taken directly from this repository's conformance records "
        "(`sdk/realtime-export/profiles/`, `sdk/conformance/realtime-export/android-aap/part1-claims.json`, "
        "`sdk/conformance/realtime-export/results/stage1-facts.json`, `stage2-facts.json`, `stage4-facts.json`, "
        "`score-clap-e2e.json`, `android-usb-midi-mac-synths.json`, `ios-usb-midi-mac-synths.json`, and "
        "`sdk/conformance/realtime-export/hosted-synth/hosted-results.json`); "
        "it is generated, never hand-edited, so the tables can never drift from what was measured.",
        "",
        "A synthesizer's absence is not a claim that it fails; it means no",
        "measurement of it is recorded yet. See \"How to test and add a synth\" below.",
        "",
        "See [`COMPATIBLE_CONTROLLERS.md`](COMPATIBLE_CONTROLLERS.md) for the other",
        "side of this coin: what real-time controllers send, rather than what",
        "synthesizers accept.",
        "",
        "## Receiver profiles (local bench, probe and Android AAP records)",
        "",
    ]
    lines += build_table(profiles, measured_on, score_clap)
    lines += ["", *build_hosted_section(hosted)]
    lines += ["", *build_android_usb_midi_section(android_usb_live)]
    lines += ["", *build_ios_usb_midi_section(ios_usb_live)]
    lines += ["", HOW_TO_TEST.rstrip("\n")]
    return "\n".join(lines) + "\n"


def generate() -> str:
    profiles = load_profiles()
    measured_on = collect_measured_on()
    score_clap = collect_score_clap_confirmations()
    hosted = load_hosted_results()
    android_usb_live = load_android_usb_midi_mac_results()
    ios_usb_live = load_ios_usb_midi_mac_results()
    return render(profiles, measured_on, score_clap, hosted, android_usb_live, ios_usb_live)


def _display(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def check_output(content: str) -> None:
    """Raise SystemExit with a clear diff unless OUTPUT already holds `content`."""
    if not OUTPUT.exists():
        raise SystemExit(f"{_display(OUTPUT)} is missing; run {GENERATE_COMMAND}")
    current = OUTPUT.read_text(encoding="utf-8")
    if current != content:
        diff = "".join(
            difflib.unified_diff(
                current.splitlines(keepends=True),
                content.splitlines(keepends=True),
                fromfile=f"a/{_display(OUTPUT)}",
                tofile=f"b/{_display(OUTPUT)}",
            )
        )
        raise SystemExit(
            f"{_display(OUTPUT)} is stale relative to the conformance records; "
            f"run {GENERATE_COMMAND}\n{diff}"
        )
    print(f"{_display(OUTPUT)} matches the conformance records")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    content = generate()
    if args.check:
        check_output(content)
        return
    OUTPUT.write_text(content, encoding="utf-8")
    print(f"Generated {_display(OUTPUT)}")


if __name__ == "__main__":
    main()
