#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Generate narration from captions, retaining production directions separately."""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'introduction_narration'))
import make_narration_scripts as shared

def make():
    entries = shared.read_captions(HERE / 'captions.txt')
    words = {**shared.first.pronunciations(), **shared.EXTRA_WORDS, 'etc': 'et cetera', '700': 'seven hundred'}
    beats = []
    for key, entry in entries.items():
        spoken = shared.speak(entry.get('spoken', entry['caption']), words)
        beats.append(dict(id=key, key=key, text=entry['caption'], speak=spoken,
                          recording=shared.first.recording_name(spoken)))
        if entry.get('cues'):
            beats[-1]['cue_words'], beats[-1]['cue_lengths'] = shared.cue_phrases(spoken, entry['cues'].split('|'), words)
    script = dict(generated_by='Lessons/staff_introduction/make_script.py',
                  use='Edit captions.txt, not this generated file.', pronunciations=words, beats=beats)
    (HERE / 'narration-script.json').write_text(json.dumps(script, ensure_ascii=False, indent=1) + '\n')
    print(f'{len(beats)} narration beats')
    return script

if __name__ == '__main__':
    make()
