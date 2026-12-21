#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Generate the root COMPATIBLE_CONTROLLERS.md from the controller output profiles.

Standard library only (`jsonschema` is used only when already installed, to
validate the profiles more strictly; its absence falls back to this module's
own structural validation, never to skipping validation). Every fact in the
generated table is read from these JSON records, never guessed or embellished:

  sdk/realtime-export/controller-profiles/*.json
  sdk/realtime-export/controller-profiles/schema.json
  sdk/realtime-export/controller-profiles/standards.json

A profile's own facts (domain, key, value, evidence_status) decide its
"Output formats & pitch carriers" and "Lattice / 2D identity" cells through
the small fixed tables below; a profile with no facts recorded in any mode is
reported as "Not documented in the sources checked" rather than invented. A
link in the "Record & Sources" column is included only when the file or URL
it names exists in this checkout or is an http(s) URL.

Usage:
    python3 tools/generate_compatible_controllers.py            (write COMPATIBLE_CONTROLLERS.md)
    python3 tools/generate_compatible_controllers.py --check     (verify it is current; exit 1 if stale)
"""
from __future__ import annotations

import argparse
import difflib
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
CONTROLLER_PROFILES_DIR = ROOT / "sdk/realtime-export/controller-profiles"
SCHEMA_PATH = CONTROLLER_PROFILES_DIR / "schema.json"
STANDARDS_PATH = CONTROLLER_PROFILES_DIR / "standards.json"
SYNTH_PROFILES_DIR = ROOT / "sdk/realtime-export/profiles"
OUTPUT = ROOT / "COMPATIBLE_CONTROLLERS.md"

GENERATE_COMMAND = "python3 tools/generate_compatible_controllers.py"
CHECK_COMMAND = "python3 tools/generate_compatible_controllers.py --check"

NOT_RECORDED = "Not recorded"
NOT_DOCUMENTED = "Not documented in the sources checked"

# (domain, key) -> label shown in "Output formats & pitch carriers" when a
# fact's recorded value is boolean True.
BOOLEAN_CARRIERS: list[tuple[tuple[str, str], str]] = [
    (("protocols", "midi1"), "MIDI 1.0"),
    (("protocols", "midi2"), "MIDI 2.0"),
    (("protocols", "osc"), "OSC"),
    (("protocols", "sysex"), "SysEx"),
    (("microtuning", "mpe"), "MPE"),
    (("microtuning", "mts"), "MTS (MIDI Tuning Standard) bulk dump"),
    (("microtuning", "mts_esp_master"), "MTS-ESP master"),
    (("microtuning", "vst3_note_on_tuning"), "VST3 Note On tuning"),
    (("microtuning", "vst3_tuning_expression"), "VST3 tuning note expression"),
    (("microtuning", "clap_tuning_expression"), "CLAP tuning note expression"),
    (("microtuning", "melo_native_midi2"), "MeloPresto Support native MIDI 2.0 state"),
    (("microtuning", "midi2_note_on_pitch"), "MIDI 2.0 Note On Pitch 7.9"),
    (("microtuning", "midi2_per_note_pitch_bend"), "MIDI 2.0 per-note pitch bend"),
    (("microtuning", "midi2_registered_per_note_pitch"), "MIDI 2.0 Pitch 7.25 registered per-note controller"),
]

# (domain, key) -> formatter shown whenever the fact is present, regardless of its value.
VALUE_CARRIERS: list[tuple[tuple[str, str], Any]] = [
    (("microtuning", "mpe_pitch_bend_range_semitones"), lambda value: f"MPE pitch-bend range: {value} semitones"),
]

# (domain, key) -> label shown in "Lattice / 2D identity" when a fact's
# recorded value is boolean True.
IDENTITY_LABELS: list[tuple[tuple[str, str], str]] = [
    (("identity", "lattice_coordinates"), "Explicit lattice/grid coordinates"),
    (("identity", "raw_pad_ids"), "Raw pad/key indices"),
    (("identity", "channel_row_note_column"), "Channel = row, note = column"),
    (("identity", "channel_note_pair"), "Fixed channel+note pair, no tuning lookup"),
    (("identity", "invertible_note_encoding"), "Invertible single-note encoding of two coordinates"),
    (("identity", "per_string_note"), "Per-string note identity"),
    (("identity", "per_pad_note"), "Per-pad independent note assignment"),
]

EVIDENCE_LABELS = {
    "bench-measured": "Bench-measured",
    "spec-documented": "Spec-documented",
    "third-party-documented": "Third-party-documented",
    "not-documented": "Not documented",
}
EVIDENCE_PRIORITY = ["bench-measured", "spec-documented", "third-party-documented", "not-documented"]

ROUTE_LABELS = {
    "midi1": "MIDI 1.0 port",
    "midi1_din": "5-pin DIN MIDI OUT",
    "midi1_usb": "USB MIDI",
    "midi1_usb_port1": "USB MIDI, Port 1",
    "midi1_usb_port2": "USB MIDI, Port 2",
    "midi2_sysex8": "MIDI 2.0 (UMP with SysEx8 state)",
    "midi2_ump": "MIDI 2.0 (UMP)",
    "osc": "OSC",
    "vst3": "VST3 host note port",
    "clap": "CLAP host note port",
    "mts_esp": "MTS-ESP shared tuning table",
    "analog_only": "analog output only; no MIDI documented",
    "none": "no output to another device or app",
}

# Shared (domain, key) vocabulary with sdk/realtime-export/profiles/schema.json
# (the synth receiver profile schema): a controller fact and a synth fact at
# the same (domain, key) describe the same real-time concept from opposite
# ends of the wire, so they can be matched 1:1. See "Matching controllers to
# synths" below.
SHARED_VOCABULARY: list[tuple[str, str]] = [
    ("microtuning", "mpe"),
    ("microtuning", "mpe_pitch_bend_range_semitones"),
    ("microtuning", "mts"),
    ("microtuning", "vst3_note_on_tuning"),
    ("microtuning", "vst3_tuning_expression"),
    ("microtuning", "clap_tuning_expression"),
    ("microtuning", "melo_native_midi2"),
    ("microtuning", "midi2_note_on_pitch"),
    ("microtuning", "midi2_per_note_pitch_bend"),
    ("microtuning", "midi2_registered_per_note_pitch"),
    ("ordering", "note_identity"),
    ("ordering", "mpe_pitch_bend_follows_note_on"),
]


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


def iter_facts(profile: dict[str, Any]):
    for mode in profile.get("modes", []):
        yield from mode.get("facts", [])


def fact_values(profile: dict[str, Any]) -> dict[tuple[str, str], Any]:
    """The last-seen value for each (domain, key) across every mode, for table rendering."""
    values: dict[tuple[str, str], Any] = {}
    for fact in iter_facts(profile):
        values[(fact["domain"], fact["key"])] = fact["value"]
    return values


def evidence_statuses(profile: dict[str, Any]) -> list[str]:
    seen = {fact["evidence_status"] for fact in iter_facts(profile)}
    return [status for status in EVIDENCE_PRIORITY if status in seen]


def load_schema() -> dict[str, Any]:
    return load_json(SCHEMA_PATH)


def validate_profile_structurally(profile: dict[str, Any], schema: dict[str, Any]) -> list[str]:
    """A minimal structural check used only when the `jsonschema` package is unavailable."""
    errors = []
    for key in schema["required"]:
        if key not in profile:
            errors.append(f"missing required field {key!r}")
    if profile.get("schema_version") != "melo-controller-profile/v1":
        errors.append("schema_version must be 'melo-controller-profile/v1'")
    for mode in profile.get("modes", []):
        for field in ("mode_id", "display_name", "output_route", "facts"):
            if field not in mode:
                errors.append(f"mode missing required field {field!r}")
        for fact in mode.get("facts", []):
            for field in ("domain", "key", "value", "evidence_status"):
                if field not in fact:
                    errors.append(f"fact missing required field {field!r}")
            if fact.get("evidence_status") != "not-documented" and "source" not in fact:
                errors.append(f"fact {fact.get('domain')}/{fact.get('key')} needs a source unless not-documented")
    return errors


def validate_profiles(profiles: list[dict[str, Any]]) -> None:
    schema = load_schema()
    try:
        import jsonschema

        validator = jsonschema.Draft202012Validator(schema)
        for profile in profiles:
            errors = sorted(validator.iter_errors(profile), key=str)
            if errors:
                messages = "; ".join(e.message for e in errors)
                raise SystemExit(f"{profile.get('profile_id')} fails schema validation: {messages}")
    except ImportError:
        for profile in profiles:
            errors = validate_profile_structurally(profile, schema)
            if errors:
                raise SystemExit(f"{profile.get('profile_id')} fails structural validation: {'; '.join(errors)}")


def load_profiles() -> list[dict[str, Any]]:
    """Every controller profile, sorted by profile_id for a deterministic row order."""
    profiles = []
    for path in sorted(CONTROLLER_PROFILES_DIR.glob("*.json")):
        if path.name in ("schema.json", "standards.json"):
            continue
        doc = load_json(path)
        if "profile_id" in doc:
            profiles.append(doc)
    profiles.sort(key=lambda profile: profile["profile_id"])
    validate_profiles(profiles)
    return profiles


def output_formats_and_carriers(profile: dict[str, Any]) -> str:
    present = fact_values(profile)
    carriers = [label for key, label in BOOLEAN_CARRIERS if present.get(key) is True]
    carriers += [formatter(present[key]) for key, formatter in VALUE_CARRIERS if key in present]
    if not carriers:
        return NOT_DOCUMENTED
    return "; ".join(carriers)


def lattice_identity(profile: dict[str, Any]) -> str:
    present = fact_values(profile)
    labels = [label for key, label in IDENTITY_LABELS if present.get(key) is True]
    if not labels:
        return "No lattice/2D identity encoding documented"
    return "; ".join(labels)


def status_and_date(profile: dict[str, Any]) -> str:
    statuses = evidence_statuses(profile)
    label = "; ".join(EVIDENCE_LABELS[status] for status in statuses) if statuses else "Not documented"
    date = profile.get("date_checked", NOT_RECORDED)
    return f"{label} — checked {date}"


def caveats(profile: dict[str, Any]) -> str:
    notes = profile.get("caveats", [])
    if not notes:
        return "None recorded for this controller"
    return " ".join(notes)


def platform_and_route(profile: dict[str, Any]) -> str:
    default_modes = [mode for mode in profile.get("modes", []) if mode.get("default")]
    route = default_modes[0]["output_route"] if default_modes else profile["modes"][0]["output_route"]
    label = ROUTE_LABELS.get(route, route)
    return f"{profile['platform']} — default route: {label}"


def record_and_sources(profile: dict[str, Any]) -> str:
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
            return
        if base in seen:
            return
        seen.add(base)
        links.append(f"[{Path(base).name}]({base})")

    add(f"sdk/realtime-export/controller-profiles/{profile['profile_id']}.json")
    for entry in profile.get("source_evidence", []):
        add(entry)
    return "; ".join(links) if links else NOT_RECORDED


def escape_cell(text: str) -> str:
    return text.replace("|", "\\|")


def build_table(profiles: list[dict[str, Any]]) -> list[str]:
    header = [
        "Controller", "Platform / Output route", "Output formats & pitch carriers",
        "Status & date", "Lattice / 2D identity", "Caveats", "Record & Sources",
    ]
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    for profile in profiles:
        row = [
            profile.get("display_name", NOT_RECORDED),
            platform_and_route(profile),
            output_formats_and_carriers(profile),
            status_and_date(profile),
            lattice_identity(profile),
            caveats(profile),
            record_and_sources(profile),
        ]
        lines.append("| " + " | ".join(escape_cell(cell) for cell in row) + " |")
    return lines


def build_standards_section() -> list[str]:
    standards = load_json(STANDARDS_PATH)["standards"]
    lines = [
        "## Real-time pitch and expression standards reference",
        "",
        "| Standard | Summary | Citation |",
        "|---|---|---|",
    ]
    for standard in standards:
        lines.append(
            "| "
            + escape_cell(standard["name"])
            + " | "
            + escape_cell(standard["summary"])
            + " | "
            + f"[{standard['citation_url']}]({standard['citation_url']})"
            + " |"
        )
    return lines


MATCHING_SECTION = """\
## Matching controllers to synths

This table and [`SYNTH_COMPATIBILITY.md`](SYNTH_COMPATIBILITY.md) are two sides of the
same coin: one records what a controller sends, the other what a synthesizer
accepts. Both use the same `(domain, key, value)` fact vocabulary, drawn from
[`sdk/realtime-export/controller-profiles/schema.json`](sdk/realtime-export/controller-profiles/schema.json)
and [`sdk/realtime-export/profiles/schema.json`](sdk/realtime-export/profiles/schema.json),
so a controller's output fact and a synthesizer's input fact at the same
`(domain, key)` describe the same real-time concept from opposite ends of the
wire. To check whether a controller and a synthesizer can exchange pitch and
expression, look for an overlapping `(domain, key)` pair whose value agrees
on both sides, for example:

- `(microtuning, mpe)`: the controller must send MPE and the synthesizer must accept it.
- `(microtuning, mpe_pitch_bend_range_semitones)`: the controller's configured range must match what the synthesizer honors.
- `(microtuning, vst3_note_on_tuning)`, `(microtuning, vst3_tuning_expression)`, `(microtuning, clap_tuning_expression)`: a hosted plug-in route where the controller's chosen tuning mechanism must be one the plug-in's own profile confirms.
- `(microtuning, melo_native_midi2)`, `(microtuning, midi2_note_on_pitch)`, `(microtuning, midi2_per_note_pitch_bend)`, `(microtuning, midi2_registered_per_note_pitch)`: MIDI 2.0 per-note pitch mechanisms that both ends must confirm.
- `(ordering, note_identity)`: whether notes are told apart by MIDI channel and key, by a note identifier, or by key alone must agree on both sides for overlapping notes to behave as expected.
- `(ordering, mpe_pitch_bend_follows_note_on)`: on the synth side, this records whether that receiver needs (or was measured needing) its per-note pitch bend to arrive after the Note On (true) or tolerates or needs it before (false). A controller's value at the same key records the order its own output places them in by default; an adaptive sender may place the bend before the Note On instead whenever a specific destination's own fact says it needs that, so the recorded value describes the controller's default case, not one wire order guaranteed for every destination.

A controller's `identity` domain facts (lattice coordinates, raw pad indices,
channel/row/note/column encodings, invertible note encodings, per-string or
per-pad note assignment) have no equivalent `(domain, key)` on the synth side
today: no synth profile in this repository's receiver schema accepts a
lattice or 2D coordinate directly, which is why MeloPresto's own native modes
exist to carry that information outside the standard note-number channel.
"""


def render(profiles: list[dict[str, Any]]) -> str:
    lines = [
        "<!-- SPDX-FileCopyrightText: 2026 MeloPresto LLC -->",
        "<!-- SPDX-License-Identifier: CC-BY-4.0 -->",
        "<!--",
        "  GENERATED FILE - do not hand-edit.",
        f"  Regenerate: {GENERATE_COMMAND}",
        f"  Verify in CI: {CHECK_COMMAND}",
        "  Generator: tools/generate_compatible_controllers.py",
        "  Sources: sdk/realtime-export/controller-profiles/*.json,",
        "           sdk/realtime-export/controller-profiles/schema.json,",
        "           sdk/realtime-export/controller-profiles/standards.json",
        "-->",
        "# Controllers whose real-time output MeloPresto has documented",
        "",
        "MeloPresto thanks every controller project named below. This is the other",
        "side of the coin from [`SYNTH_COMPATIBILITY.md`](SYNTH_COMPATIBILITY.md): instead",
        "of what a synthesizer accepts, each row here reports what one controller",
        "(a hardware or software instrument a performer plays) sends, taken directly",
        "from this repository's controller output profiles",
        "(`sdk/realtime-export/controller-profiles/`); it is generated, never",
        "hand-edited, so the list can never drift from what those records state.",
        "",
        "A row's absence is not a claim that a controller fails or lacks a feature;",
        "it means no record of it exists yet here. A cell reading \"Not documented in",
        "the sources checked\" means exactly that: the sources this project checked,",
        "including the maker's own documentation, did not describe the feature,",
        "not that the controller necessarily lacks it.",
        "",
    ]
    lines += build_table(profiles)
    lines += ["", MATCHING_SECTION.rstrip("\n")]
    lines += ["", *build_standards_section()]
    lines += ["", HOW_TO_ADD.rstrip("\n")]
    return "\n".join(lines) + "\n"


HOW_TO_ADD = """\
## How to add a controller

Adding a row means recording what was found in the controller maker's own
documentation or source code (or clearly naming a third-party source, or
bench-measuring real output), never editing this file by hand.

1. Add or edit a file in `sdk/realtime-export/controller-profiles/`,
   following [`schema.json`](sdk/realtime-export/controller-profiles/schema.json)
   and the conventions in that directory's
   [`README.md`](sdk/realtime-export/controller-profiles/README.md).
2. Add a `.license` sidecar for any new file, matching the sidecars already
   in that directory.
3. Regenerate this file from the repository root:

   ```sh
   {generate_command}
   ```

CI enforces that the committed file matches the records with:

```sh
{check_command}
```

### Open a pull request

Commit the updated profile and this regenerated file together, and open a
pull request following [`CONTRIBUTING.md`](CONTRIBUTING.md). Please credit
the controller project by its own name, and describe only what the sources
documented or what was actually measured here — this table, like the
records it comes from, states facts, not opinions, about the third-party
projects it lists.
""".format(generate_command=GENERATE_COMMAND, check_command=CHECK_COMMAND)


def generate() -> str:
    profiles = load_profiles()
    return render(profiles)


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
            f"{_display(OUTPUT)} is stale relative to the controller profiles; "
            f"run {GENERATE_COMMAND}\n{diff}"
        )
    print(f"{_display(OUTPUT)} matches the controller profiles")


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
