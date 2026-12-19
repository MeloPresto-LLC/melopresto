#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Build Lessons/staff_cross_field/Staff_Across_Field.html: the staff laid across the button-field.

A one-octave Do-bounded MeloPresto Staff is laid across a button-field of four row-pairs of 21 note-buttons.
From each tip of its crescent clef and from each scale dot runs an isotone: a line through the centre of every
note-button that sounds one pitch in the tuning shown. As the width of the M5 changes, the staff and its isotones
turn; the button-field does not change.

Every fact is the Kernel's, from tools/jammer_lessons_export: the note-buttons' places, the note names, and each
note's height in each of nine tunings. This script checks what the page relies on:

1. A note's height is linear in the width of the M5: interpolating between the two outermost tunings gives the
   Kernel's own height at each of the other tunings.
2. On the button-field, height is one affine function of place in each tuning.
3. In 12-edo, the note-buttons that sound Do0's pitch are Do0 and one Ty.
4. Each note's frequency in a tuning agrees with its height in that tuning.

At each stop of the animation the page names and plays, one at a time from flatward to sharpward, the notes that
sound the pitch of Do0. Each is sung by MeloSinger's core (tools/jammer_lessons_voice), which sings a note-class's
own syllable, at the Kernel's frequency for that note in that tuning; with --verify the pitch of every encoded
clip is measured.

Usage, from the repository root:
    python3 Lessons/staff_cross_field/build_staff_across_field.py

The page's sentences are read from captions.txt; the recorded narration of them from narration/ (checked by
Lessons/crescent_clef_satb/narration.py).
    NODE_PATH=$(npm root -g) python3 Lessons/staff_cross_field/build_staff_across_field.py --verify --shots <directory>
"""
import argparse
import base64
import json
import math
import pathlib
import re
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "crescent_clef_satb"))
from narration import narration, page_part
ROOT = HERE.parent.parent
WORKSPACE = ROOT / "Libraries" / "melo"
TEMPLATE = HERE / "Staff_Across_Field.template.html"
OUTPUT = HERE / "Staff_Across_Field.html"
# The rounding of a note-button's centre (a thousandth of a pixel) times the steepest pitch slope on the field.
PLACE_TOLERANCE_CENTS = 0.02
VOICE_TOOL = ROOT / "tools" / "jammer_lessons_voice" / "Cargo.toml"
# Where the animation pauses, from the top of the slider down.
STOPS = ("5-edo", "12-edo", "7-edo")
SUNG_SECONDS = 0.75
# The pitch of a sung note may differ from the Kernel's frequency by this many cents.
PITCH_TOLERANCE_CENTS = 5.0
# The page's sentences, from captions.txt, by the name the page knows each by: one for each stop, the glide, the turn
# back and the close. Every one of them is narrated (narration-script.json), in this order.
SENTENCES = {"cross.top": "5-edo", "cross.moving": "moving", "cross.twelve": "12-edo", "cross.bottom": "7-edo", "cross.back": "back", "cross.three": "three"}


# A sentence that ends naturally fades out: in its last 30 ms the voice is quiet. Of this page's recordings, five end
# at no more than 0.05 of their peak; the one whose last word was cut ends at 0.36.
CUT_END_SECONDS = 0.03
CUT_END_SHARE = 0.15


def end_loudness(flac: pathlib.Path) -> float:
    """The loudest sample of a recording's last CUT_END_SECONDS of sound, as a share of its loudest sample."""
    import array
    raw = run(["ffmpeg", "-v", "error", "-i", str(flac), "-ac", "1", "-f", "f32le", "-"]).stdout
    samples = array.array("f"); samples.frombytes(raw)
    end = len(samples)
    while end > 0 and abs(samples[end - 1]) <= 1e-3:
        end -= 1
    rate = int(run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=sample_rate", "-of", "csv=p=0", str(flac)], text=True).stdout.strip())
    peak = max((abs(v) for v in samples[:end]), default=0.0)
    return max((abs(v) for v in samples[max(0, end - int(rate * CUT_END_SECONDS)):end]), default=0.0) / peak if peak else 1.0


def words() -> dict:
    """The sentences of captions.txt by their names. Stops if one is missing, or holds the word that sounds like the
    number two."""
    entries, key = {}, None
    for line in (HERE / "captions.txt").read_text(encoding="utf-8").split("\n"):
        found = re.match(r"\[([a-z0-9.\-]+)\]$", line.strip())
        if found:
            key = found.group(1)
        elif key and re.match(r"(caption|note): ", line):
            entries[key] = line.split(": ", 1)[1].strip()
    missing = [k for k in list(SENTENCES) + ["narration.credit"] if not entries.get(k)]
    if missing:
        sys.exit(f"captions.txt lacks {missing}")
    for key, sentence in entries.items():
        if re.search(r"\btoo\b", sentence, re.I):
            sys.exit(f"captions.txt [{key}]: the word that sounds like the number two; write \"also\"")
    return entries


def export_kernel() -> dict:
    proc = subprocess.run(["cargo", "run", "-q", "-p", "jammer-lessons-export", "--", "--cross"], cwd=WORKSPACE, capture_output=True, text=True)
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr)
        sys.exit("exporter failed: a check on the exported Kernel facts did not hold")
    return json.loads(proc.stdout)


def affine_fit(points: list) -> tuple:
    """Least squares for cents = a*x + b*y + c over (x, y, cents)."""
    sxx = sum(x * x for x, _, _ in points); sxy = sum(x * y for x, y, _ in points); sx = sum(x for x, _, _ in points)
    syy = sum(y * y for _, y, _ in points); sy = sum(y for _, y, _ in points); n = len(points)
    sxp = sum(x * p for x, _, p in points); syp = sum(y * p for _, y, p in points); sp = sum(p for _, _, p in points)
    m = [[sxx, sxy, sx, sxp], [sxy, syy, sy, syp], [sx, sy, n, sp]]
    for i in range(3):
        pivot = m[i][i]
        m[i] = [v / pivot for v in m[i]]
        for r in range(3):
            if r != i:
                m[r] = [v - m[r][i] * w for v, w in zip(m[r], m[i])]
    return m[0][3], m[1][3], m[2][3]


def kernel_errors(kernel: dict) -> list:
    errors = []
    cross, tunings = kernel["cross"], sorted(kernel["staff"]["tunings"], key=lambda t: t["generator_cents"])
    cells = {c["label"]: c for c in cross["cells"]}
    narrow, wide = tunings[0], tunings[-1]
    if len(cells) != 84 or sorted({c["nGen"] for c in cells.values()}) != list(range(-10, 11)):
        errors.append("the button-field is not four row-pairs of 21 note-buttons")
    for tuning in tunings:
        share = (tuning["generator_cents"] - narrow["generator_cents"]) / (wide["generator_cents"] - narrow["generator_cents"])
        for label in cells:
            between = narrow["cross_cents"][label] + share * (wide["cross_cents"][label] - narrow["cross_cents"][label])
            if abs(between - tuning["cross_cents"][label]) > 1e-6:
                errors.append(f"{tuning['name']}: the height of {label} is not linear in the width of the M5")
        a, b, c = affine_fit([(cell["cx"], cell["cy"], tuning["cross_cents"][label]) for label, cell in cells.items()])
        worst = max(abs(a * cell["cx"] + b * cell["cy"] + c - tuning["cross_cents"][label]) for label, cell in cells.items())
        if worst > PLACE_TOLERANCE_CENTS:
            errors.append(f"{tuning['name']}: height is not an affine function of place on the button-field (off by {worst:.4f} cents)")
    # The tonnetz: every edge joins two Re[Even] note-buttons of the field.
    for edge in cross["edges"]:
        if edge["interval"] not in ("M5", "M3", "m3") or not (cells[edge["from"]]["even"] and cells[edge["to"]]["even"]):
            errors.append(f"the edge from {edge['from']} to {edge['to']} is not an M5, an M3 or an m3 between Re[Even] note-buttons")
    if sum(cell["even"] for cell in cells.values()) * 2 != len(cells):
        errors.append("Re[Even] is not half of the button-field")
    twelve = next(t for t in tunings if t["name"] == "12-edo")["cross_cents"]
    with_do = sorted(label for label in cells if abs(twelve[label] - twelve["Do₀"]) < 1e-6)
    if len(with_do) != 2 or {cells[label]["name"] for label in with_do} != {"Do", "Ty"}:
        errors.append(f"in 12-edo the note-buttons that sound Do₀'s pitch are {with_do}, not Do₀ and one Ty")
    for tuning in tunings:
        cents, hertz = tuning["cross_cents"], tuning["cross_hertz"]
        for label in cells:
            if label not in hertz or abs(1200.0 * math.log2(hertz[label] / hertz["Do₀"]) - (cents[label] - cents["Do₀"])) > 1e-3:
                errors.append(f"{tuning['name']}: the frequency of {label} does not agree with its height")
    if cross["staff_notes"][0] != "Do₋₁" or cross["staff_notes"][-1] != "Do₀" or len(cross["staff_notes"]) != 8:
        errors.append("the staff is not the octave from Do₋₁ to Do₀")
    return errors


def notes_named(kernel: dict, tuning: dict) -> list:
    """The note-buttons that sound the pitch of the staff's upper Do in this tuning, from flatward to sharpward."""
    cents, named = tuning["cross_cents"], kernel["cross"]["staff_notes"][-1]
    return [c["label"] for c in sorted(kernel["cross"]["cells"], key=lambda c: c["nGen"]) if abs(cents[c["label"]] - cents[named]) < 1e-6]


def run(command: list, **kwargs) -> subprocess.CompletedProcess:
    proc = subprocess.run(command, capture_output=True, **kwargs)
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr.decode() if isinstance(proc.stderr, bytes) else proc.stderr)
        sys.exit(f"failed: {' '.join(str(part) for part in command[:4])} …")
    return proc


def measured_cents_off(mp3: pathlib.Path, hz: float) -> float:
    """How far the encoded clip, as the page plays it, is from the frequency asked for."""
    try:
        import parselmouth
    except ImportError:
        sys.exit("--verify needs the project's Python environment (Praat through parselmouth) to measure the sung pitch")
    decoded = mp3.with_suffix(".check.wav")
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp3), str(decoded)])
    values = parselmouth.Sound(str(decoded)).to_pitch(pitch_floor=max(40.0, hz / 2.2), pitch_ceiling=hz * 2.2).selected_array["frequency"]
    voiced = sorted(v for v in values if v > 0)
    if len(voiced) < 5:
        sys.exit(f"a sung note at {hz:.2f} Hz: no pitch found")
    return 1200.0 * math.log2(voiced[len(voiced) // 2] / hz)


def sung_clips(kernel: dict, work: pathlib.Path, verify: bool) -> dict:
    """For each stop, MeloSinger's clip of each note that sounds Do0's pitch, at the Kernel's frequency in that tuning."""
    cells = {c["label"]: c for c in kernel["cross"]["cells"]}
    wanted = []
    for name in STOPS:
        tuning = next(t for t in kernel["staff"]["tunings"] if t["name"] == name)
        wanted += [(name, label, tuning["cross_hertz"][label]) for label in notes_named(kernel, tuning)]
    listing = [{"file": f"note{index:03d}", "hz": hz, "nGen": cells[label]["nGen"], "seconds": SUNG_SECONDS} for index, (_, label, hz) in enumerate(wanted)]
    run(["cargo", "run", "-q", "--release", "--manifest-path", str(VOICE_TOOL), "--", str(work)], input=json.dumps(listing).encode("utf-8"))
    clips, worst = {name: {} for name in STOPS}, 0.0
    for item, (name, label, hz) in zip(listing, wanted):
        wav, mp3 = work / f"{item['file']}.wav", work / f"{item['file']}.mp3"
        run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-ac", "1", "-codec:a", "libmp3lame", "-b:a", "64k", str(mp3)])
        if verify:
            off = measured_cents_off(mp3, hz)
            worst = max(worst, abs(off))
            if abs(off) > PITCH_TOLERANCE_CENTS:
                sys.exit(f"{name}: {label} is sung {off:+.2f} cents from the Kernel's {hz:.2f} Hz")
        clips[name][label] = {"hz": hz, "audio": "data:audio/mpeg;base64," + base64.b64encode(mp3.read_bytes()).decode("ascii")}
    if verify:
        print(f"sung notes: {len(wanted)} clips, each within {worst:.2f} cents of the Kernel's frequency: " + "; ".join(f"{name}: " + ", ".join(clips[name]) for name in STOPS), flush=True)
    return clips


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--verify", action="store_true", help="load the page headless and check what it draws")
    parser.add_argument("--shots", help="directory for the check's pictures")
    parser.add_argument("--narration-from", type=pathlib.Path, help="read the recordings from this folder instead of narration/ (for trying the page before the recordings exist)")
    args = parser.parse_args()
    said = words()
    kernel = export_kernel()
    errors = kernel_errors(kernel)
    if errors:
        sys.exit("\n".join(errors))
    # The page needs the field, the staff's glyphs and each tuning's heights; the rest of the export is left out.
    slim = {
        "cross": kernel["cross"],
        "staff": {
            "glyphs": kernel["staff"]["glyphs"],
            "tunings": [{"name": t["name"], "generator_cents": t["generator_cents"], "cross_cents": t["cross_cents"], "cross_hertz": t["cross_hertz"]} for t in kernel["staff"]["tunings"]],
        },
    }
    with tempfile.TemporaryDirectory() as work:
        clips = sung_clips(kernel, pathlib.Path(work), args.verify)
        # The narration: the recorded narration of the page's sentences, by the name the page knows each by.
        found = narration(HERE, "narration-script.json", list(SENTENCES), pathlib.Path(work) / "narration", args.narration_from)
        cut = [f"[{key}] {entry['recording']}.flac ends at {share:.2f} of its peak" for key, entry in found.items() for share in [end_loudness((args.narration_from or HERE / "narration") / f"{entry['recording']}.flac")] if share >= CUT_END_SHARE]
        if cut:
            sys.exit("a recording ends while the voice is still loud, so its last word is cut:\n  " + "\n  ".join(cut))
        voice, spoken = page_part(found)
    captions = {name: said[key] for key, name in SENTENCES.items()}
    narration_facts = {"voice": {SENTENCES[k]: v for k, v in voice.items()}, "seconds": {SENTENCES[k]: v for k, v in spoken.items()}, "credit": said["narration.credit"]}
    html = (TEMPLATE.read_text(encoding="utf-8")
            .replace("__KERNEL_JSON__", json.dumps(slim, ensure_ascii=False, separators=(",", ":")))
            .replace("__STOPS_JSON__", json.dumps(list(STOPS)))
            .replace("__SOUND_JSON__", json.dumps(clips, ensure_ascii=False, separators=(",", ":")))
            .replace("__CAPTIONS_JSON__", json.dumps(captions, ensure_ascii=False))
            .replace("__NARRATION_JSON__", json.dumps(narration_facts, ensure_ascii=False, separators=(",", ":"))))
    OUTPUT.write_text(html, encoding="utf-8")
    print(f"wrote {OUTPUT.relative_to(ROOT)}: {len(kernel['cross']['cells'])} note-buttons, {len(slim['staff']['tunings'])} tunings, {sum(len(c) for c in clips.values())} sung notes, {len(voice)} sentences narrated ({sum(spoken.values()):.1f} s), {len(html.encode('utf-8')) // 1024} KB", flush=True)
    if args.verify:
        command = ["node", str(HERE / "verify_staff_across_field.js"), str(OUTPUT)] + ([args.shots] if args.shots else [])
        if subprocess.run(command).returncode != 0:
            sys.exit("the browser check failed")


if __name__ == "__main__":
    main()
