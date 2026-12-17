#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Build Lessons/FaTi_Traversal.html from the Kernel exporter and the lesson contracts.

1. Runs the Rust exporter (`tools/lesson_geometry_export`), which reaches the
   Kernel only through `melo-api`, checks what it exports and exits non-zero on
   a failed check.
2. Builds the two lesson scenes from the exported Kernel facts. A scene states,
   for each interval-arrow, only its interval, its direction and its starting
   note; the page derives every endpoint from the Kernel's interval vectors.
3. Checks the scenes against Lessons/lesson-contracts.json (the interval-arrow
   contract of RULES/MeloPresto_Animatics.md) and stops on any violation.
4. Embeds the three JSON blocks into Lessons/FaTi_Traversal.template.html.
5. Optionally (--verify) loads the page headless with Playwright, runs every
   step of both lessons at two screen sizes, proves that broken scenes are
   refused, and writes screenshots.

Usage, from the repository root:
    python3 Lessons/build_lessons.py
    NODE_PATH=$(npm root -g) python3 Lessons/build_lessons.py --verify --shots <directory>
"""
import argparse
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
HERE = ROOT / "Lessons"
WORKSPACE = ROOT / "Libraries" / "melo"
TEMPLATE = HERE / "FaTi_Traversal.template.html"
OUTPUT = HERE / "FaTi_Traversal.html"
CONTRACTS = HERE / "lesson-contracts.json"
PLACEHOLDERS = ("__KERNEL_JSON__", "__CONTRACTS_JSON__", "__SCENES_JSON__")
LESSONS = ("FaTi_Diatonic_Traversal", "FaTi_Interval_Traversal")
ARROW_KEYS = {"id", "interval", "direction", "from"}


def export_kernel() -> dict:
    proc = subprocess.run(
        ["cargo", "run", "-q", "-p", "lesson-geometry-export"],
        cwd=WORKSPACE, capture_output=True, text=True,
    )
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr)
        sys.exit("exporter failed: a check on the exported Kernel facts did not hold")
    return json.loads(proc.stdout)


def lattice(note: dict) -> dict:
    return {"nPer": note["nPer"], "nGen": note["nGen"]}


def build_scenes(kernel: dict) -> dict:
    """The two lesson scenes, from the exported Kernel facts."""
    chain = kernel["chain"]
    seconds = [
        {"id": f"second-{index + 1}", "interval": step, "direction": 1, "from": lattice(chain["notes"][index])}
        for index, step in enumerate(chain["steps"])
    ]
    modes = kernel["modes"]
    return {
        "FaTi_Diatonic_Traversal": {
            "arrows": seconds,
            "steps": [{"tonic": lattice(mode["tonic"]), "mode": mode["mode"]} for mode in modes],
        },
        "FaTi_Interval_Traversal": {
            "steps": [
                {
                    "tonic": lattice(mode["tonic"]),
                    "mode": mode["mode"],
                    "arrows": [
                        {"id": f"fan-{mode['tonic']['name']}-{arrow['interval']}", "interval": arrow["interval"],
                         "direction": 1, "from": lattice(mode["tonic"])}
                        for arrow in mode["fan"]
                    ],
                }
                for mode in modes
            ],
        },
    }


class Kernel:
    """Look-ups on the exported Kernel facts."""

    def __init__(self, data: dict):
        self.vectors = data["intervals"]
        self.cells = {(cell["nPer"], cell["nGen"]): cell for cell in data["cells"]}
        self.by_name = {(cell["name"], cell["octave"]): cell for cell in data["cells"]}

    def named(self, pair) -> tuple[int, int] | None:
        cell = self.by_name.get((pair[0], pair[1]))
        return None if cell is None else (cell["nPer"], cell["nGen"])

    def end(self, arrow: dict) -> tuple[int, int]:
        vector = self.vectors[arrow["interval"]]
        return (arrow["from"]["nPer"] + arrow["direction"] * vector["nPer"],
                arrow["from"]["nGen"] + arrow["direction"] * vector["nGen"])


def start_of(arrow: dict) -> tuple[int, int]:
    return (arrow["from"]["nPer"], arrow["from"]["nGen"])


def arrow_errors(arrow, where: str, kernel: Kernel) -> list[str]:
    if not isinstance(arrow, dict):
        return [f"{where}: not an interval-arrow"]
    errors = [f'{where}: "{key}" is not allowed; an interval-arrow states only its interval, direction and starting note'
              for key in arrow if key not in ARROW_KEYS]
    if arrow.get("interval") not in kernel.vectors:
        errors.append(f"{where}: unknown interval {arrow.get('interval')}")
    if arrow.get("direction") not in (1, -1) or isinstance(arrow.get("direction"), bool):
        errors.append(f"{where}: direction must be 1 or -1")
    start = arrow.get("from")
    if (not isinstance(start, dict) or set(start) != {"nPer", "nGen"}
            or not all(isinstance(start[key], int) and not isinstance(start[key], bool) for key in ("nPer", "nGen"))):
        errors.append(f"{where}: the starting note is a lattice note (nPer, nGen)")
    if errors:
        return errors
    if start_of(arrow) not in kernel.cells:
        errors.append(f"{where}: no note-button at the starting note")
    if kernel.end(arrow) not in kernel.cells:
        errors.append(f"{where}: no note-button at the end note")
    return errors


def construction_errors(arrows, required: dict, where: str, kernel: Kernel) -> list[str]:
    """Violations of one ordered construction: count, identity, direction, continuity, start and end."""
    if not isinstance(arrows, list):
        return [f"{where}s: missing"]
    errors = []
    if len(arrows) != len(required["steps"]):
        errors.append(f"{where}s: {len(arrows)} arrows drawn, {len(required['steps'])} constituent intervals required")
    for index, arrow in enumerate(arrows):
        errors += arrow_errors(arrow, f"{where} {index + 1}", kernel)
    if errors:
        return errors
    first, last = kernel.named(required["from"]), kernel.named(required["to"])
    if first is None or last is None:
        return [f"{where}s: the contract names a note that has no note-button"]
    if start_of(arrows[0]) != first:
        errors.append(f"{where}s: the construction starts on {required['from'][0]}{required['from'][1]}")
    for index, arrow in enumerate(arrows):
        interval, direction = required["steps"][index]
        if arrow["interval"] != interval or arrow["direction"] != direction:
            errors.append(f"{where} {index + 1}: must be one {interval}, found {arrow['interval']}")
        if index and start_of(arrow) != kernel.end(arrows[index - 1]):
            errors.append(f"{where} {index + 1}: does not start where arrow {index} ends")
    if kernel.end(arrows[-1]) != last:
        errors.append(f"{where}s: the construction must end on {required['to'][0]}{required['to'][1]}")
    return errors


def traversal_tonics(contracts: dict, kernel: Kernel) -> tuple[list[tuple[int, int]], list[str]]:
    """The tonics the contract requires: the traversal's starting note and the note after each of its steps."""
    required = contracts["traversal"]
    at = kernel.named(required["from"])
    if at is None:
        return [], ["contract: the traversal starts on a note that has no note-button"]
    tonics = [at]
    for interval, direction in required["steps"]:
        vector = kernel.vectors.get(interval)
        if vector is None:
            return [], [f"contract: unknown traversal interval {interval}"]
        at = (at[0] + direction * vector["nPer"], at[1] + direction * vector["nGen"])
        tonics.append(at)
    errors = []
    if len({interval for interval, _ in required["steps"]} | {direction for _, direction in required["steps"]}) != 2:
        errors.append("contract: the traversal is one stack of one interval in one direction")
    if at != kernel.named(required["to"]):
        errors.append(f"contract: the traversal must end on {required['to'][0]}{required['to'][1]}")
    return tonics, errors


def tonic_error(step, index: int, tonics: list, contracts: dict, where: str) -> str | None:
    found = step.get("tonic") if isinstance(step, dict) else None
    if index < len(tonics) and isinstance(found, dict) and (found.get("nPer"), found.get("nGen")) == tonics[index]:
        return None
    interval = contracts["traversal"]["steps"][0][0]
    return (f"{where}: the tonic is not the tonic the contract requires; "
            f"the tonics are one stack of {interval}s from {contracts['traversal']['from'][0]} up to {contracts['traversal']['to'][0]}")


def scene_errors(scenes: dict, contracts: dict, data: dict) -> list[str]:
    """Every violation of the interval-arrow contract; an empty list means the scenes may be built."""
    kernel = Kernel(data)
    errors = [f"unknown lesson {name}" for name in scenes if name not in LESSONS]
    tonics, traversal_errors = traversal_tonics(contracts, kernel)
    errors += traversal_errors
    if traversal_errors:
        return errors
    octave = kernel.vectors["P8"]

    # Lesson 1: one arrow-stack of seconds, built once. A step states only its tonic and
    # its mode, so only the tonic indicator moves.
    name = "FaTi_Diatonic_Traversal"
    scene, contract = scenes.get(name), contracts["lessons"][name]
    if not isinstance(scene, dict) or not isinstance(scene.get("arrows"), list) or not isinstance(scene.get("steps"), list):
        errors.append(f"{name}: missing arrows or steps")
    else:
        errors += [f'{name}: "{key}" is not allowed' for key in scene if key not in ("arrows", "steps")]
        before = len(errors)
        errors += construction_errors(scene["arrows"], contract["construction"], f"{name} arrow", kernel)
        if len(scene["steps"]) != len(tonics):
            errors.append(f"{name}: {len(tonics)} tonics required")
        if len(errors) == before:
            starts = [start_of(arrow) for arrow in scene["arrows"]]
            count = contract["steps_from_each_tonic"]
            for index, step in enumerate(scene["steps"]):
                where = f"{name} step {index + 1}"
                errors += [f'{where}: "{key}" is not allowed; only the tonic indicator moves'
                           for key in step if key not in ("tonic", "mode")]
                wrong = tonic_error(step, index, tonics, contracts, where)
                if wrong:
                    errors.append(wrong)
                    continue
                tonic = tonics[index]
                if tonic not in starts or starts.index(tonic) + count > len(scene["arrows"]):
                    errors.append(f"{where}: the arrow-stack does not hold {count} steps from the tonic")
                elif kernel.end(scene["arrows"][starts.index(tonic) + count - 1]) != (tonic[0] + octave["nPer"], tonic[1] + octave["nGen"]):
                    errors.append(f"{where}: the Circle of Seconds must close one P8 above the tonic")

    # Lesson 2: at each tonic, six interval-arrows from the tonic to the other six White Notes.
    name = "FaTi_Interval_Traversal"
    scene, contract = scenes.get(name), contracts["lessons"][name]
    if not isinstance(scene, dict) or not isinstance(scene.get("steps"), list):
        errors.append(f"{name}: missing steps")
    else:
        errors += [f'{name}: "{key}" is not allowed' for key in scene if key != "steps"]
        if len(scene["steps"]) != len(contract["fans"]) or len(contract["fans"]) != len(tonics):
            errors.append(f"{name}: {len(tonics)} tonics required")
        for index, step in enumerate(scene["steps"]):
            where = f"{name} step {index + 1}"
            errors += [f'{where}: "{key}" is not allowed' for key in step if key not in ("tonic", "mode", "arrows")]
            if index >= len(contract["fans"]) or index >= len(tonics):
                continue
            required = contract["fans"][index]
            tonic = tonics[index]
            if kernel.cells[tonic]["name"] != required["tonic"]:
                errors.append(f"contract: fan {index + 1} is for {required['tonic']}, and the traversal reaches {kernel.cells[tonic]['name']}")
                continue
            wrong = tonic_error(step, index, tonics, contracts, where)
            if wrong:
                errors.append(wrong)
                continue
            arrows = step.get("arrows")
            if not isinstance(arrows, list) or len(arrows) != len(required["intervals"]):
                errors.append(f"{where}: {len(required['intervals'])} interval-arrows required")
                continue
            before = len(errors)
            for position, arrow in enumerate(arrows):
                errors += arrow_errors(arrow, f"{where} arrow {position + 1}", kernel)
            if len(errors) > before:
                continue
            ends = set()
            for position, arrow in enumerate(arrows):
                if start_of(arrow) != tonic:
                    errors.append(f"{where} arrow {position + 1}: must start on the tonic")
                if arrow["interval"] != required["intervals"][position] or arrow["direction"] != 1:
                    errors.append(f"{where} arrow {position + 1}: must be one {required['intervals'][position]} upward, found {arrow['interval']}")
                end = kernel.cells[kernel.end(arrow)]
                if not end["white"]:
                    errors.append(f"{where} arrow {position + 1}: must end on a White Note")
                ends.add((end["nPer"], end["nGen"]))
            if len(ends) != len(arrows):
                errors.append(f"{where}: two arrows end on one note")
    return errors


def build() -> None:
    kernel = export_kernel()
    contracts = json.loads(CONTRACTS.read_text(encoding="utf-8"))
    scenes = build_scenes(kernel)
    errors = scene_errors(scenes, contracts, kernel)
    if errors:
        sys.exit("the lesson scenes break the interval-arrow contract:\n  " + "\n  ".join(errors))
    page = TEMPLATE.read_text(encoding="utf-8")
    for placeholder, value in zip(PLACEHOLDERS, (kernel, contracts, scenes)):
        if page.count(placeholder) != 1:
            sys.exit(f"template must contain {placeholder} exactly once")
        blob = json.dumps(value, separators=(",", ":"), sort_keys=True, ensure_ascii=False).replace("</", "<\\/")
        page = page.replace(placeholder, blob)
    OUTPUT.write_text(page, encoding="utf-8")
    print(f"wrote {OUTPUT.relative_to(ROOT)} ({OUTPUT.stat().st_size} bytes)")


def verify(shots: pathlib.Path | None) -> None:
    args = ["node", str(HERE / "verify_lessons.js"), str(OUTPUT)] + ([str(shots)] if shots else [])
    if subprocess.run(args).returncode != 0:
        sys.exit("headless verification failed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--shots", type=pathlib.Path)
    arguments = parser.parse_args()
    build()
    if arguments.verify:
        verify(arguments.shots)
