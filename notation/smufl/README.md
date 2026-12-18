# Proposed glyphs for Standard Music Font Layout (SmuFL)

MeloPresto proposes two glyphs for discussion: the crescent clef, whose horns point to the Do lines, and the tonic indicator, a hollow diamond-shaped outline around the dot for the tonic. They are separate glyphs with separate jobs. Clipping a crescent for a partial stave, or composing an indicator with a scale dot, does not require another glyph.

| Proposed working name | Local test assignment |
| --- | --- |
| `meloCrescentClef` | U+F400 |
| `meloTonicIndicator` | U+F401 |

Those values are private-use codepoints in the MeloPresto Music font, not assigned by SmuFL. The proposal does not modify upstream glyph tables or fonts. For implementation review, the geometry is in the [melo-staff crate](../../Libraries/melo/crates/melo-staff/), the SVG (Scalable Vector Graphics) exporter is [tools/staff_glyph_export](../../tools/staff_glyph_export/), and the [MeloPresto Score](https://github.com/MeloPresto-LLC/melopresto-score) font generator and metadata are `tools/melo/melo_font_generator.py` and `fonts/melopresto-music/melopresto-music_metadata.json`. The compiled font was checked for the two assignments during local review; that was not standards validation. No font files are attached to this documentation overlay. See the [upstream proposal process](https://github.com/w3c-cg/smufl/blob/gh-pages/CONTRIBUTING.md) for how new names, ranges and assignments are considered.
