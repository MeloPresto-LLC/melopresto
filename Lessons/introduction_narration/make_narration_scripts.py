#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Write the narration script of each page of the introduction, from the page's own captions.txt.

Each page's sentences are read in the order its steps show them: a step's spoken: line when it has
one, otherwise its caption:, with its instruct: line when it has one. The sentence the voice says is
made by Lessons/jammer_first_lessons/build_jammer_lessons.py's speakable(): the owner's spellings of
MeloPresto's own words, solfa names by their sound (Doh, Ray, Mee, ...), note names and interval
names in words. The introduction adds the words it uses that the first lessons do not.

A word written in capitals marks emphasis: the script gives the sentence in normal case, and lists the
marked words (emphasis) with their positions among its words (emphasis_at). An entry's line `emphasis: strong` asks
for a stronger emphasis of that sentence alone (emphasis_strength).

The scripts are then spoken by Lessons/jammer_first_lessons/narrate_beats.py (--script, --out), which
records each sentence in the owner's cloned voice, checks it by transcription, pitch and voice, and keeps
it in the page's narration/ folder under a name made from the sentence.

Usage, from the repository root:
    python Lessons/introduction_narration/make_narration_scripts.py
"""
import importlib.util
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
LESSONS = ROOT / "Lessons"
spec = importlib.util.spec_from_file_location("first_lessons", LESSONS / "jammer_first_lessons" / "build_jammer_lessons.py")
first = importlib.util.module_from_spec(spec)
spec.loader.exec_module(first)

# Each page: its folder, the name of its narration script, and its narrated steps in order.
PAGES = [
    ("crescent_clef_satb", "narration-script-crescent-clef.json", ["clef.stack", "clef.soprano", "clef.alto", "clef.tenor", "clef.sung", "clef.lead", "clef.phone"]),
    ("crescent_clef_satb", "narration-script-one-fingering.json", ["sus.tuning", "sus.bar-one", "sus.bar-two", "sus.bar-three", "sus.bar-four", "sus.limits",
                                                                   "sus.listen-again", "sus.tension", "sus.polyphonic-bend"]),
    ("other_tunings", "narration-script.json", ["tunings.slider", "tunings.meantone", "tunings.standard", "tunings.after", "tunings.other", "tunings.slendro",
                                                "tunings.buganda", "tunings.seven", "tunings.all"]),
    ("staff_cross_field", "narration-script.json", ["cross.top", "cross.moving", "cross.twelve", "cross.bottom", "cross.back", "cross.three"]),
    ("brain_geometry", "narration-script.json", ["why.experiment", "why.ipanema", "why.tonnetz", "why.so"]),
    ("instruments", "narration-script.json", ["inst.phone", "inst.thummer", "inst.motion", "inst.joysticks", "inst.joysticks-after", "inst.striso", "inst.axis", "inst.step-up",
                                              "inst.everyone", "inst.expressive", "inst.vibrato", "inst.arousal", "inst.bend", "inst.free", "inst.sixty"]),
    ("guido", "narration-script.json", ["guido.goal", "guido.adds", "guido.same", "guido.launch"]),
    ("introducing", "narration-script.json", ["intro.suite", "intro.designed", "intro.competence", "intro.alternative"]),
]
# Words of the introduction that the first lessons' list lacks, spelled as the voice is to say them.
# My choices (2026-11-26, the owner asleep, to be confirmed by ear): edo spelled as its letters, as it is
# commonly said; the names as their owners say them.
EXTRA_WORDS = {"Petr": "Peter", "SATB": "S A T B", "Euler": "Oiler", "Clough": "Cluff", "Guido": "Gwee-doh", "d'Arezzo": "dee-aRET-zoh",
               "Majapahit": "Mah-jah-pah-hit", "gyil": "Jill", "roneat": "ROH-nee-aht", "timbila": "tim-BEE-lah", "Birifor": "Beery-for", "meantone": "mean-tone"}
TENS = {2: "twenty", 3: "thirty", 4: "forty", 5: "fifty", 6: "sixty", 7: "seventy", 8: "eighty", 9: "ninety"}


def number_words(n: int) -> str:
    if n <= 20:
        return first.NUMBER_WORDS[n]
    return TENS[n // 10] + ("-" + first.NUMBER_WORDS[n % 10] if n % 10 else "")


def read_captions(path: pathlib.Path) -> dict:
    entries, key = {}, None
    for line in path.read_text(encoding="utf-8").split("\n"):
        found = re.match(r"\[([A-Za-z0-9.\-]+)\]$", line.strip())
        if found:
            key = found.group(1); entries[key] = {}
        elif key and re.match(r"(caption|spoken|instruct|emphasis|cues): ", line):
            field, value = line.split(": ", 1); entries[key][field] = value.strip()
    return entries


def speak(text: str, words: dict) -> str:
    text = re.sub(r"\b(\d+)-edo\b", lambda m: f"{number_words(int(m[1]))} E D O", text)
    text = re.sub(r"\[(Odd|Even)\]", lambda m: " " + m[1].lower(), text)
    spoken = first.speakable(text, words)
    # A sentence that now begins with a number word begins with a capital letter, as written sentences do.
    spoken = re.sub(r"(^|[.!?]\s+)([a-z])", lambda m: m[1] + m[2].upper(), spoken)
    if re.search(r"\btoo\b", spoken, re.I):
        sys.exit(f"the sentence holds the word that sounds like the number two: {text}")
    return spoken


# A word written in capitals in a spoken line is said with emphasis (narrate_beats.py): a whole word of two or more
# capital letters. A part of a hyphenated respelling ("ROH-nee-aht", "dee-aRET-zoh") and letters spelled out one by one
# ("E D O") are not marks.
# The emphasis strengths a captions entry may ask for (narrate_beats.py's EMPHASIS_STRENGTHS, beyond "normal").
STRENGTHS = ("strong",)
MARK = re.compile(r"(?<![\w'’-])([A-Z]{2,})(?![\w'’-])")


def emphasis(said: str) -> tuple:
    """The sentence in normal case, as the voice is to read it, and its marked words: (position among the sentence's
    words, the word as written)."""
    marks, words = [], said.split()
    for at, word in enumerate(words):
        found = MARK.search(word)
        if found and MARK.sub("", word).strip(".,;:!?…\"“”()") == "":
            marks.append((at, found.group(1)))
            starts_sentence = at == 0 or words[at - 1][-1] in ".!?"
            lower = found.group(1).lower()
            words[at] = MARK.sub(lower[0].upper() + lower[1:] if starts_sentence else lower, word)
    return " ".join(words), marks


def cue_phrases(said: str, phrases: list, words: dict) -> tuple:
    """Where each cued phrase (captions.txt `cues:`, phrases parted by |) begins among the words of the spoken sentence,
    in order, and how many words each has: (cue_words, cue_lengths). narrate_beats.py --cues measures when the voice
    begins each, and the page shows each phrase's picture then."""
    bare = lambda w: re.sub(r"[^\w'-]", "", w).lower()
    spoken, starts, lengths, w = [bare(x) for x in said.split()], [], [], 0
    for phrase in phrases:
        want = [bare(x) for x in speak(phrase, words).split()]
        while w + len(want) <= len(spoken) and spoken[w:w + len(want)] != want:
            w += 1
        if w + len(want) > len(spoken):
            sys.exit(f"the spoken sentence does not say the cued phrase '{phrase}' in order: {said}")
        starts.append(w); lengths.append(len(want)); w += len(want)
    return starts, lengths


def main() -> None:
    words = {**first.pronunciations(), **EXTRA_WORDS}
    for folder, name, keys in PAGES:
        captions = read_captions(LESSONS / folder / "captions.txt")
        missing = [k for k in keys if not captions.get(k, {}).get("caption")]
        if missing:
            sys.exit(f"{folder}/captions.txt lacks {missing}")
        beats = []
        for index, key in enumerate(keys, start=1):
            entry = captions[key]
            said, marks = emphasis(speak(entry.get("spoken") or entry["caption"], words))
            beat = {"id": f"{folder}-{name.split('.')[0]}-{index:02d}", "key": key, "text": entry["caption"], "speak": said, "recording": first.recording_name(said)}
            if entry.get("instruct"):
                beat["instruct"] = entry["instruct"]
            # The marked words, and their positions among the words of `speak` (narrate_beats.py emphasizes them).
            if marks:
                beat["emphasis"], beat["emphasis_at"] = [word for _, word in marks], [at for at, _ in marks]
            # A stronger emphasis for this sentence alone (captions.txt `emphasis: strong`): narrate_beats.py gives its
            # marked words a larger gain and longer pauses. Without the line the sentence has the normal strength.
            if entry.get("emphasis"):
                if entry["emphasis"] not in STRENGTHS or not marks:
                    sys.exit(f"{folder}/captions.txt [{key}]: emphasis: {entry['emphasis']} needs marked words and one of {STRENGTHS}")
                beat["emphasis_strength"] = entry["emphasis"]
            # The phrases at which the page shows its pictures (captions.txt `cues:`), as positions among the words of `speak`.
            if entry.get("cues"):
                beat["cue_words"], beat["cue_lengths"] = cue_phrases(said, [p.strip() for p in entry["cues"].split("|")], words)
            beats.append(beat)
        script = {"generated_by": "Lessons/introduction_narration/make_narration_scripts.py",
                  "use": "Edit captions.txt, not this file. 'text' is the caption; 'speak' is the sentence the voice says; 'recording' names its file in narration/.",
                  "pronunciations": words, "beats": beats}
        (LESSONS / folder / name).write_text(json.dumps(script, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print(f"{folder}/{name}: {len(beats)} sentences")
        for beat in beats:
            print("   ", beat["key"], "|", beat["speak"][:150])


if __name__ == "__main__":
    main()
