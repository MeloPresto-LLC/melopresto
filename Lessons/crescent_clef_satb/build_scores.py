#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Write the page's two scores as MeloPresto Score files and export them with MeloPresto Score itself.

music.json holds the notes (MeloPresto note names) of a four-part setting and of a jazz lead sheet. This script
writes each as a native score on MeloPresto Staves, then runs MeloPresto Score headless to export the image (SVG)
and, with --audio, the sound. The page's pictures and sound are those exports: nothing is redrawn or resynthesized.

Usage, from the repository root:
    python3 Lessons/crescent_clef_satb/build_scores.py <output directory> [--audio]
"""
import argparse
import json
import math
import os
import pathlib
import subprocess
import sys
import zipfile

HERE = pathlib.Path(__file__).resolve().parent
MSCORE = pathlib.Path(os.environ.get("MELO_SCORE_BINARY", str(pathlib.Path.home() / "Applications" / "MeloPresto Score.app" / "Contents" / "MacOS" / "mscore")))
# MeloPresto Score draws without a screen through Qt's offscreen platform, which its bundle does not carry.
QT_PLATFORMS = "~/Qt/6.10.2/macos/plugins/platforms"
SUBSCRIPT = str.maketrans("₋₀₁₂₃₄₅₆₇₈₉", "-0123456789")
# The note-classes by their place on the Stack of Fifths, Re at 0 (Nomenclature.md, "Naming follows from M5 alone").
N_GEN = {"Fe": -10, "De": -9, "Se": -8, "Ra": -7, "Le": -6, "Me": -5, "Te": -4, "Fa": -3, "Do": -2, "So": -1, "Re": 0, "La": 1, "Mi": 2, "Ti": 3,
         "Fi": 4, "Di": 5, "Si": 6, "Ri": 7, "Li": 8, "My": 9, "Ty": 10}
DURATION = {"q": ("quarter", 0, 1.0), "h": ("half", 0, 2.0), "h.": ("half", 1, 3.0), "e.": ("eighth", 1, 0.75), "e": ("eighth", 0, 0.5), "s": ("16th", 0, 0.25), "q.": ("quarter", 1, 1.5)}
MIDI_STEP = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
TPC_OF_STEP = {"F": 13, "C": 14, "G": 15, "D": 16, "A": 17, "E": 18, "B": 19}
SCALE = '["M2","m2","M2","M2","M2","m2","M2"]'


def lattice(label: str) -> tuple:
    """A note name's (nPer, nGen): octave n holds the notes whose nPer is n less the structural offset of the class
    (Nomenclature.md, "The numbering rule")."""
    name = label.rstrip("₋₀₁₂₃₄₅₆₇₈₉")
    octave = int(label[len(name):].translate(SUBSCRIPT))
    n_gen = N_GEN[name]
    return octave - math.floor((700 * n_gen + 200) / 1200), n_gen


def note_xml(label: str, reference: dict) -> str:
    n_per, n_gen = lattice(label)
    midi = 12 * (reference["octave"] + 1) + MIDI_STEP[reference["step"]] + reference["alter"] + 12 * n_per + 7 * n_gen
    tpc = TPC_OF_STEP[reference["step"]] + 7 * reference["alter"] + n_gen
    return f"<Note><pitch>{midi}</pitch><tpc>{tpc}</tpc><meloNPer>{n_per}</meloNPer><meloNGen>{n_gen}</meloNGen></Note>"


def measure_xml(items: list, reference: dict, time: tuple, first: bool, tempo: float, chords=(), lower=None) -> str:
    """One measure. `lower`, when given, is a second voice of the same length: MeloPresto Score then draws the first
    voice's stems up and the second voice's stems down."""
    beats = sum(DURATION[item.split(":")[1]][2] for item in items)
    irregular = "" if abs(beats - time[0]) < 1e-9 else f' len="{int(round(beats * 4))}/16"'
    out = [f"<Measure{irregular}><voice>"]
    if first:
        out.append(f"<TimeSig><sigN>{time[0]}</sigN><sigD>{time[1]}</sigD></TimeSig>")
        if tempo:
            out.append(f"<Tempo><tempo>{tempo / 60:.6f}</tempo><followText>1</followText><visible>0</visible><text><sym>metNoteQuarterUp</sym> = {tempo:g}</text></Tempo>")
    at, pending = 0.0, sorted(chords, key=lambda c: c[1])
    for item in items:
        what, length = item.split(":")
        kind, dots, quarters = DURATION[length]
        while pending and pending[0][1] <= at + 1e-9:
            out.append(f"<Harmony><harmonyType>3</harmonyType><play>0</play><harmonyInfo><name>{pending.pop(0)[0]}</name></harmonyInfo></Harmony>")
        dotted = f"<dots>{dots}</dots>" if dots else ""
        # Several notes sounded together are joined with "+".
        out.append(f"<Rest>{dotted}<durationType>{kind}</durationType></Rest>" if what == "r" else f"<Chord>{dotted}<durationType>{kind}</durationType>{''.join(note_xml(label, reference) for label in what.split('+'))}</Chord>")
        at += quarters
    if pending:
        sys.exit(f"a chord name falls on no note: {pending}")
    out.append("</voice>")
    if lower is not None:
        if abs(sum(DURATION[item.split(":")[1]][2] for item in lower) - beats) > 1e-9:
            sys.exit(f"the two voices of a measure differ in length: {items} and {lower}")
        out.append("<voice>")
        for item in lower:
            what, length = item.split(":")
            kind, dots, _ = DURATION[length]
            dotted = f"<dots>{dots}</dots>" if dots else ""
            out.append(f"<Rest>{dotted}<durationType>{kind}</durationType></Rest>" if what == "r" else f"<Chord>{dotted}<durationType>{kind}</durationType>{''.join(note_xml(label, reference) for label in what.split('+'))}</Chord>")
        out.append("</voice>")
    out.append("</Measure>")
    return "".join(out)


def staff_type(lower: tuple, upper: tuple, generator: float, right_label_room: bool = False) -> str:
    state = ('{"scale":' + SCALE + ',"collection_rotation":0,"mode_rotation":0,"generator_cents":' + repr(float(generator)) + ',"period_cents":1200.0,'
             '"embedding":{"large_steps":5,"small_steps":2},"extent":{"lower":{"nPer":' + str(lower[0]) + ',"nGen":' + str(lower[1]) + '},"upper":{"nPer":' + str(upper[0]) + ',"nGen":' + str(upper[1]) + '}},'
             '"tonic_ambit":"tonic-bounded","schema":"melostaff-v3"}')
    return ('<StaffType group="pitched"><name>melo12tet</name><lines>13</lines><clef>0</clef><melo>1</melo>'
            f"<meloStateJson>{state}</meloStateJson><meloJiLines>1</meloJiLines>"
            # Room for names on the right of the scale dots: in extreme tunings two scale dots meet and a name is
            # written on the right, where it would otherwise lie on the crescent clef.
            + ("<meloScaleDotRightLabelRoom>1</meloScaleDotRightLabelRoom>" if right_label_room else "")
            + "<keysig>0</keysig><ledgerlines>0</ledgerlines></StaffType>")


VOICES = {"Comping": ("piano", "Pno.", "keyboard.piano", 21, 108), "Soprano": ("soprano", "S.", "voice.soprano", 60, 84), "Alto": ("alto", "A.", "voice.alto", 52, 77), "Tenor": ("tenor", "T.", "voice.tenor", 48, 72), "Bass": ("bass", "B.", "voice.bass", 38, 62)}


def score_xml(parts: list, reference: dict, time: tuple, tempo: float, generator: float, title: str, style: str) -> str:
    """parts: (name, measures, chords-per-measure or None[, measures of a second voice]). Each part is one MeloPresto
    Staff; its extent is the two Do that bound its notes."""
    head, bodies = [], []
    for index, (name, measures, chords, *second) in enumerate(parts, start=1):
        lower = second[0] if second else None
        notes = [lattice(label) for voice in (measures, lower or []) for measure in voice for item in measure if not item.startswith("r:") for label in item.split(":")[0].split("+")]
        heights = [1200 * n_per + generator * n_gen for n_per, n_gen in notes]
        do = lambda octave: (octave + 1, -2)
        do_height = lambda octave: 1200 * (octave + 1) - 2 * generator
        low = max(o for o in range(-6, 6) if do_height(o) <= min(heights) + 1e-6)
        high = min(o for o in range(-6, 6) if do_height(o) >= max(heights) - 1e-6)
        instrument, short, instrument_id, lowest, highest = VOICES.get(name, ("voice", name[:1] + ".", "voice.vocals", 36, 96))
        bracket = f'<bracket type="0" span="{len(parts)}" col="0"/>' if index == 1 and len(parts) > 1 else ""
        hidden = "<show>0</show>" if name in HIDDEN else ""
        head.append(f'<Part id="{index}">{hidden}<Staff id="{index}">{staff_type(do(low), do(high), generator)}{bracket}</Staff><trackName>{name}</trackName>'
                    f'<Instrument id="{instrument}"><longName>{name}</longName><shortName>{short}</shortName><trackName>{name}</trackName>'
                    f"<minPitchP>{lowest}</minPitchP><maxPitchP>{highest}</maxPitchP><minPitchA>{lowest}</minPitchA><maxPitchA>{highest}</maxPitchA>"
                    f'<instrumentId>{instrument_id}</instrumentId><Channel><program value="52"/></Channel></Instrument></Part>')
        bodies.append(f'<Staff id="{index}">' + "".join(measure_xml(measure, reference, time, i == 0, tempo if index == 1 else 0, (chords or [[]] * len(measures))[i], lower[i] if lower else None) for i, measure in enumerate(measures)) + "</Staff>")
    timeline = json.dumps({"schema": "melostaff-reference-v1", "initial": reference, "events": []}, separators=(",", ":"))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<museScore version="4.70"><programVersion>4.7.4</programVersion><programRevision></programRevision><Score>'
            f'<metaTag name="meloReferenceTimelineV1">{timeline}</metaTag><Division>480</Division>{style}'
            f'<metaTag name="workTitle">{title}</metaTag>' + "".join(head) + "".join(bodies) + "</Score></museScore>\n")


def tuning_bars_xml(bars: list, chord: list, reference: dict, style: str, title: str) -> str:
    """One staff, one bar for each tuning: the same notes in every bar, and at each bar a change of the staff's
    state to that bar's width of the M5. The last bar's chord carries a fermata."""
    lower, upper = lattice(chord[0]), (lattice(chord[0])[0] + 1, lattice(chord[0])[1])   # the octave above the chord's lowest note
    # The chord is held from bar to bar: each note is tied to the same note of the next bar. A tie joins two noteheads
    # of one note, and the note's pitch changes under the tie when the tuning changes (owner decision 2026-11-26).
    TIE_START = '<Spanner type="Tie"><Tie></Tie><next><location><measures>1</measures></location></next></Spanner>'
    TIE_END = '<Spanner type="Tie"><prev><location><measures>-1</measures></location></prev></Spanner>'
    def held(index: int) -> str:
        ties = (TIE_END if index > 0 else "") + (TIE_START if index < len(bars) - 1 else "")
        return "".join(note_xml(label, reference).replace("<Note><pitch>", "<Note>" + ties + "<pitch>") for label in chord)
    measures = []
    for index, (_, generator) in enumerate(bars):
        change = "" if index == 0 else f"<StaffTypeChange>{staff_type(lower, upper, generator, True)}</StaffTypeChange>"
        first = "<TimeSig><sigN>3</sigN><sigD>4</sigD></TimeSig><Tempo><tempo>1.2</tempo><followText>1</followText><visible>0</visible><text><sym>metNoteQuarterUp</sym> = 72</text></Tempo>" if index == 0 else ""
        fermata = "<Fermata><subtype>fermataAbove</subtype><timeStretch>2.2</timeStretch></Fermata>" if index == len(bars) - 1 and len(bars) > 1 else ""
        measures.append(f"<Measure>{change}<voice>{first}{fermata}<Chord><dots>1</dots><durationType>half</durationType>{held(index)}</Chord></voice></Measure>")
    timeline = json.dumps({"schema": "melostaff-reference-v1", "initial": reference, "events": []}, separators=(",", ":"))
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<museScore version="4.70"><programVersion>4.7.4</programVersion><programRevision></programRevision><Score>'
            f'<metaTag name="meloReferenceTimelineV1">{timeline}</metaTag><Division>480</Division>{style}<metaTag name="workTitle">{title}</metaTag>'
            f'<Part id="1"><Staff id="1">{staff_type(lower, upper, bars[0][1], True)}</Staff><trackName>Lead</trackName><Instrument id="voice"><longName></longName><shortName></shortName><trackName>Lead</trackName>'
            '<minPitchP>36</minPitchP><maxPitchP>96</maxPitchP><minPitchA>36</minPitchA><maxPitchA>96</maxPitchA><instrumentId>voice.vocals</instrumentId><Channel><program value="52"/></Channel></Instrument></Part>'
            '<Staff id="1">' + "".join(measures) + "</Staff></Score></museScore>\n")


# A part that is played and not shown.
HIDDEN = {"Comping"}

# One system across a wide page, with room for every measure of the song.
STYLE = ("<Style><pageWidth>{width}</pageWidth><pageHeight>{height}</pageHeight><pagePrintableWidth>{printable}</pagePrintableWidth>"
         "<pageEvenLeftMargin>0.4</pageEvenLeftMargin><pageOddLeftMargin>0.4</pageOddLeftMargin><pageEvenTopMargin>0.4</pageEvenTopMargin><pageOddTopMargin>0.4</pageOddTopMargin>"
         "<pageEvenBottomMargin>0.4</pageEvenBottomMargin><pageOddBottomMargin>0.4</pageOddBottomMargin><showFooter>0</showFooter><showHeader>0</showHeader>"
         "<spatium>{spatium}</spatium></Style>")


# The four tuning bars stand on a narrow page, so that they can be read on a phone's screen.
TUNING_STYLE = STYLE.format(width=7.2, height=5, printable=6.4, spatium=1.9)


def mscore(source: pathlib.Path, target: pathlib.Path, *options: str) -> None:
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen", QT_QPA_PLATFORM_PLUGIN_PATH=QT_PLATFORMS)
    with open(str(target) + ".log", "w") as log:
        code = subprocess.run([str(MSCORE), *options, "-o", str(target), str(source)], env=env, stdout=log, stderr=subprocess.STDOUT).returncode
    produced = target.exists() or any(target.parent.glob(target.stem + "-*" + target.suffix))
    if code != 0 or not produced:
        sys.exit(f"MeloPresto Score did not export {target.name} (exit {code}); see {target}.log")


def with_sounds(source: pathlib.Path, archive: pathlib.Path, synth_of) -> None:
    """A score archive whose parts play through the stated synthesizers, dry."""
    mscore(source, archive)
    with zipfile.ZipFile(archive) as z:
        data = {name: z.read(name) for name in z.namelist()}
    import xml.etree.ElementTree as ET
    native = next(name for name in data if name.endswith(".mscx") and "/" not in name)
    settings = json.loads(data["audiosettings.json"])
    tracks = []
    for part in ET.fromstring(data[native]).findall("./Score/Part"):
        name = part.findtext("trackName")
        tracks.append({"partId": part.attrib["id"], "instrumentId": part.find("Instrument").attrib["id"], "in": {"resourceMeta": synth_of(name), "unitConfiguration": {}},
                       "out": {"auxSends": [{"active": False, "signalAmount": 0}, {"active": False, "signalAmount": 0}], "balance": 0, "fxChain": {}, "volumeDb": 0}, "soloMuteState": {"mute": False, "solo": False}})
    settings["tracks"] = tracks
    settings["master"] = {"balance": 0, "fxChain": {}, "volumeDb": 0}
    data["audiosettings.json"] = json.dumps(settings, indent=2).encode("utf-8")
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as z:
        for name, content in data.items():
            z.writestr(name, content)


def plug_in(name: str) -> dict:
    return {"attributes": {"categories": "Instrument|Synth"}, "hasNativeEditorSupport": False, "id": name, "type": "vst_plugin", "vendor": "MeloPresto"}


BUILT_IN = {"attributes": {"soundFontName": "MS Basic"}, "hasNativeEditorSupport": False, "id": "MS Basic", "type": "fluid_soundfont", "vendor": "Fluid"}


def record(source: pathlib.Path, stem: pathlib.Path, synth_of) -> None:
    """Play a score through MeloPresto Score and keep the recording as WAV and MP3."""
    archive = stem.with_suffix(".mscz")
    with_sounds(source, archive, synth_of)
    mscore(archive, stem.with_suffix(".wav"))
    code = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(stem.with_suffix(".wav")), "-codec:a", "libmp3lame", "-b:a", "128k", str(stem.with_suffix(".mp3"))]).returncode
    if code != 0:
        sys.exit(f"could not encode {stem.name}.mp3")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("out", type=pathlib.Path)
    parser.add_argument("--audio", action="store_true")
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    music = json.loads((HERE / "music.json").read_text(encoding="utf-8"))
    reference, time, tempo = music["reference_pitch"], tuple(music["time"]), music["tempo_quarters_per_minute"]
    satb = score_xml([(name, measures, None) for name, measures in music["satb"].items()], reference, time, tempo, 700.0, "Four parts", STYLE.format(width=17, height=11, printable=16.2, spatium=1.4))
    (args.out / "satb.mscx").write_text(satb, encoding="utf-8")
    mscore(args.out / "satb.mscx", args.out / "satb.svg")
    mscore(args.out / "satb.mscx", args.out / "satb.png", "-r", "150")
    # The parts that still share a staff during the animation, as MeloPresto Score writes several parts on one staff:
    # two voices, the upper with stems up and the lower with stems down, and parts within a voice on one stem. The
    # four open staves come first, so that every staff of this score has the open score's spacing across the page.
    names = list(music["satb"])
    def together(group: list) -> list:
        """The parts of a group as one voice: notes sounded together share a stem."""
        voices = [music["satb"][name] for name in group]
        merged = []
        for measures in zip(*voices):
            if len({tuple(item.split(":")[1] for item in measure) for measure in measures}) != 1:
                sys.exit(f"{group} do not move in one rhythm, so they cannot share stems: {measures}")
            merged.append(["+".join(item.split(":")[0] for item in items) + ":" + items[0].split(":")[1] for items in zip(*measures)])
        return merged
    shared = [(name, music["satb"][name], None) for name in names]
    for first in range(len(names) - 1):
        group = names[first:]
        upper = group[:max(1, len(group) - 2)]   # the lowest two parts, or the lowest one of two, form the lower voice
        shared.append(("".join(name[0] for name in group), together(upper), None, together(group[len(upper):])))
    (args.out / "shared.mscx").write_text(score_xml(shared, reference, time, 0, 700.0, "Parts sharing a staff", STYLE.format(width=17, height=24, printable=16.2, spatium=1.4)), encoding="utf-8")
    mscore(args.out / "shared.mscx", args.out / "shared.svg")
    # Four bars of one chord, each bar in another tuning.
    tunings = music["tuning_bars"]
    bars_xml = tuning_bars_xml([(bar["name"], bar["generator_cents"]) for bar in tunings["bars"]], tunings["chord"], tunings["reference_pitch"], TUNING_STYLE, "One fingering")
    (args.out / "tuning_bars.mscx").write_text(bars_xml, encoding="utf-8")
    mscore(args.out / "tuning_bars.mscx", args.out / "tuning_bars.svg")
    mscore(args.out / "tuning_bars.mscx", args.out / "tuning_bars.png", "-r", "150")
    # The same four bars with each tuning's bar first: MeloPresto Score then draws that tuning's scale dots, their
    # names and its "M5=" label at the head of the staff, in the same frame as the four bars above.
    for index, bar in enumerate(tunings["bars"]):
        order = tunings["bars"][index:] + tunings["bars"][:index]
        first = tuning_bars_xml([(b["name"], b["generator_cents"]) for b in order], tunings["chord"], tunings["reference_pitch"], TUNING_STYLE, bar["name"])
        (args.out / f"tuning_head_{bar['name']}.mscx").write_text(first, encoding="utf-8")
        mscore(args.out / f"tuning_head_{bar['name']}.mscx", args.out / f"tuning_head_{bar['name']}.svg")
    lead = music["lead"]
    sheet = score_xml([("Lead", lead["melody"], lead["chords"]), ("Comping", lead["comping"], None)], reference, time, tempo, lead["generator_cents"], "Lead sheet", STYLE.format(width=17, height=5, printable=16.2, spatium=1.4))
    (args.out / "lead.mscx").write_text(sheet, encoding="utf-8")
    mscore(args.out / "lead.mscx", args.out / "lead.svg")
    mscore(args.out / "lead.mscx", args.out / "lead.png", "-r", "150")
    if args.audio:
        # The four parts through MeloSinger; the lead sheet and the four tuning bars through MeloPresto Synth.
        record(args.out / "tuning_bars.mscx", args.out / "tuning_bars_melopresto_synth", lambda name: plug_in("MeloPresto Synth"))
        record(args.out / "satb.mscx", args.out / "satb_melosinger", lambda name: plug_in("MeloSinger"))
        record(args.out / "lead.mscx", args.out / "lead_melopresto_synth", lambda name: plug_in("MeloPresto Synth"))
        melody_only = score_xml([("Lead", lead["melody"], None)], reference, time, tempo, lead["generator_cents"], "Lead melody", STYLE.format(width=17, height=5, printable=16.2, spatium=1.4))
        (args.out / "lead_melody.mscx").write_text(melody_only, encoding="utf-8")
        record(args.out / "lead_melody.mscx", args.out / "lead_melody_melopresto_synth", lambda name: plug_in("MeloPresto Synth"))
    print("exported:", ", ".join(sorted(p.name for p in args.out.iterdir() if p.suffix in (".svg", ".png", ".wav"))))


if __name__ == "__main__":
    main()
