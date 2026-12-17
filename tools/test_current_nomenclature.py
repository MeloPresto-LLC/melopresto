# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0

import tempfile
import unittest
from pathlib import Path

from tools.check_current_nomenclature import violations


class CurrentNomenclatureTest(unittest.TestCase):
    def check(self, path, text):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            target = root / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text)
            return violations(root, [path])

    def test_rejects_retired_terms_in_current_prose(self):
        for word in ("kuna", "Kunist", "LOMEKUNA", "Wavu", "wavu_highlight", "Jimmy Shujaa"):
            with self.subTest(word=word):
                self.assertEqual(1, len(self.check("Nomenclature.md", word)))

    def test_preserves_explicit_historical_records(self):
        self.assertEqual([], self.check("History/decisions.md", "kuna and Wavu"))
        self.assertEqual([], self.check("Specs/RealTimeExport/research.md", "Wavu"))

    def test_does_not_exempt_current_prose_named_history(self):
        self.assertTrue(self.check("History_of_current_product.md", "kuna"))

    def test_accepts_canonical_terms_and_unrelated_substrings(self):
        self.assertEqual([], self.check(
            "Nomenclature.md", "MeloPresto Jammer, jammist, Jammer Shujaa, "
            "tonnetz. Upstream glyph sukunarabic."))


    def test_ignores_embedded_base64_data(self):
        # A page that carries its sounds holds them as base64 text, whose letters can spell a retired term by chance.
        page = 'const NARRATION = {"a": "data:audio/mpeg;base64,RzHROFh1kUNA6Jw0VQhh+/8="};'
        self.assertEqual([], self.check("Lessons/page.html", page))

    def test_still_rejects_prose_beside_embedded_data(self):
        page = '<img src="data:image/png;base64,iVBORw0KGgo="> a kuna'
        self.assertEqual(1, len(self.check("Lessons/page.html", page)))


if __name__ == "__main__":
    unittest.main()
