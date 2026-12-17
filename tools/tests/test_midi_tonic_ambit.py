# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Both MIDI entry points use the same musical judgment as the score converter."""
import unittest
from tools.midi_import.midi_analyze import melodic_range_classification
from tools.midi_import.midi_to_melody_melo_schema import classify_range


class MidiAmbit(unittest.TestCase):
    def test_both_importers(self):
        for classify in (melodic_range_classification, classify_range):
            for notes, tonic, expected in [
                ([59, 60, 62, 65, 67, 69, 72, 74], 0, 'tonic-bounded'),
                ([55, 57, 62, 63], 0, 'tonic-centered'),
                ([24, 60, 100], 0, 'tonic-centered'),
                ([61, 63, 66, 68], 0, 'tonic-bounded'),
                ([60, 62, 65, 67], 5, 'tonic-centered'),
            ]:
                with self.subTest(classifier=classify.__name__, notes=notes):
                    self.assertEqual(classify([dict(note=n) for n in notes], tonic), expected)
                    self.assertEqual(classify([dict(note=n+1) for n in reversed(notes)], (tonic+1)%12), expected)
