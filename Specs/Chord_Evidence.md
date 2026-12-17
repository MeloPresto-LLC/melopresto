# Chord evidence and regeneration

A published harmonic label describes an analysis span. A performed chord name describes the notes actually sounding during a particular interval. The two claims are stored separately, including their basses. A source-declared added tone belongs to the analysis even when absent from the score interval.

## One naming path

The Soprano, Alto, Tenor, and Bass (SATB) reader decodes MusicXML and its aligned Roman-numeral analysis. The Distant Listening Corpus reader decodes published harmony and note tables. Both enter `naming_pipeline.name_evidence`, using the existing naming cascade and shared `chord_evidence.process_evidence` interval processor. Source syntax, alignment, and available context remain reader responsibilities. Published function mapping is shared in `published_harmony`; modal degree resolution uses Kernel-derived tables.

The common processor partitions analytical spans at observed starts and ends. Carried notes participate, rests remain explicit, and equal adjacent observations coalesce. Membership, register coordinates when available, the lowest sounding note, and whether the analytical root sounds are recorded independently of the published label. The native-score refresh reader uses converted note identities and an immutable aligned-analysis receipt, never an older chord-name string. Its MusicXML input must have conventional pitch projections consistent with the native state; the final Score gate checks actual Kernel-resolved notes and bass over every generated interval.

Distant Listening uses notated time including alternate endings for both notes and analyses. Zero-duration grace notes are not treated as sustained harmonic intervals. Corpora without score observations remain explicitly `unavailable`; declared inversions are never labelled measured basses.

## Construction and exceptional outcomes

A unique normalization or published functional claim supplies the construction basis. A tie requires an explicit supported construction choice with a recorded reason. `research/tims_to_melopresto/construction-choices.json` captures the retained Bartók construction. Only the deliberate one-time capture tool consults earlier names; ordinary regeneration cannot silently consult them.

Complete declared additions enter naming. Adjudicated full replacements retain published additions in source history and clear the replaced addition field, preventing an obsolete addition from being reattached.

Modal basses use `/1` through `/7`, resolved in the construction mode; other basses use the simple interval name from the application base up to the bass (`Ti:m3³/d7`), never a note syllable. Unparseable, underdetermined, silent, and out-of-scope intervals are explicit results. Exact observed generator coordinates outside the current 35-name vocabulary remain in the evidence with `note-class-namespace` as their naming limit; they must not be folded to a differently spelled note. Only Named analytical spans receive displayed chord objects, once at the established start. Performed intervals never introduce display boundaries. The staff and observation timeline preserve passing notes, delayed entries, bass movement and rests. The shared `harmonic_event` projection binds the displayed name to its analytical construction and carries the complete timed observations. No duration threshold or new harmonic analysis is introduced.

## Carriers and edit behavior

The public `melo.chord-evidence.v1` schema is generated from Kernel Rust types into `Specs/schemas/chord-evidence-v1.schema.json`. Python validates full construction realization and interval coverage at production. The Kernel distinguishes an exact performed claim (`observation`) from a harmonic-span claim (`observations` with complete timed coverage). For a harmonic span, it binds the name and bass selector to the analytical construction and each timed observation to the live score; the observations need not individually realize the whole harmony. For an exact performed claim it also requires the name to match the instantaneous membership and bass. The interchange schema alone does not certify a musical analysis.

Score stores immutable evidence with each generated Harmony. MusicXML carries `melo:chord-evidence` beside `melo:chord-name`; Music Encoding Initiative (MEI) carries it in the corresponding `jm:harmony/jm:event`. Carriers distinguish generated names from manual names with retained history. Native save/reload and both interchange paths preserve evidence.

A supporting-note, bass, register, duration, or annotation-position change makes a generated name visibly invalid and prevents verified interchange export. Undo restores validity when the supporting score is restored. A manually changed name is identified as manual and retains its derivation as history. This tracks derivation; it does not authenticate an external author's claims.

## Verification

Portable tests cover additions, delayed roots, rests, alternate endings, missing observations, construction ties, spelling limits, interval coverage, corrupt carriers, native timing fractions, save/reload, edits, undo/redo, and refused exports. The separate local audit checks the private corpus and delivered native scores through the built application. Private data availability is never represented as a passing hosted test.

The shared corpus replacement writer reads retained rows incrementally and sorts them on disk. Replacing one corpus preserves every other corpus's complete evidence without loading the whole partition into memory. Invalid partition metadata is refused before replacement, and equal identifiers retain the former stable ordering.
