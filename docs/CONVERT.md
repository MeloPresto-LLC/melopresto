# Convert a score to MeloPresto

## Convert a MusicXML exercise

Run these commands from the repository root. Use Python 3.13 and Rust 1.96.0 as in the [conversion workflow](../.github/workflows/tims-to-midi.yml).

```sh
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install -r tools/musicxml_to_melo/requirements.txt
cargo build --manifest-path Libraries/melo/Cargo.toml --locked --release -p melo-api --example chord_name
mkdir -p out
python -m tools.musicxml_to_melo.cli stock tools/tests/fixtures/stock_musicxml_c_major.musicxml --output out/demo.melo.musicxml --analysis out/demo.analysis.json
```

This first-party example contains a short C-major exercise. The enriched output is Melo-MusicXML version 5. The analysis sidecar is a local working file and can contain names and paths from your machine. Inspect it before sharing. For more material, substitute a score you have permission to use; the converter does not check publication rights.

## Validate the generated file

Install `xmllint` (Debian: the `libxml2-utils` package) and install the [Schematron checker’s Python dependency](../notation/musicxml/README.md) in the activated environment. The conversion itself does not need SaxonC.

```sh
python -m pip install -r notation/requirements-validation.txt
export XML_CATALOG_FILES="$PWD/notation/musicxml/schema/catalog.xml"
xmllint --nonet --noout --schema notation/musicxml/schema/musicxml.xsd out/demo.melo.musicxml
python notation/musicxml/tests/schematron.py notation/musicxml/tests/validations/melo.xsl out/demo.melo.musicxml
```

Both commands should exit successfully. For music files you intend to share in issues or pull requests, follow the [fixture-rights policy](CONVERTER-FIXTURE-RIGHTS.md).

- [Melo-MusicXML](../notation/musicxml/README.md) documents the schema and ordinary MusicXML fallback.
- [Melo-MEI](../notation/mei/README.md) documents the direct MEI conversion and validators.
- [Melo-SmuFL](../notation/smufl/README.md) documents the proposed glyphs and implementation.
- For corpus adapters, run `python -m tools.tims_to_melo --help` and the selected subcommand's `--help`. Input corpora and analyses must be supplied separately. The toolchain does not convey a license to any corpus.

## Validate the TiMS-to-MeloPresto research authority

The repository includes the 144-file, MeloPresto-authored research authority
under `research/tims_to_melopresto/`, including its `.license` sidecars. The
third-party source corpora remain outside the repository. Run the offline
checker from the repository root:

```sh
python tools/check_tims_to_melo_data.py --root research/tims_to_melopresto --mode incremental
```

The unit-test smoke check runs the same command against this real checked-in
authority. Use `--mode final` only after populating the restricted local
partition described by `research/tims_to_melopresto/restricted-data.md`.

## Prove MusicXML → Score → Standard MIDI

This is an end-to-end 12-EDO test of one conventional MusicXML input, not
a claim about every TiMS adapter or about microtonal MIDI. On macOS, from
the root of a fresh [MeloPresto checkout](https://github.com/MeloPresto-LLC/melopresto):

```sh
python3.13 -m venv .venv
. .venv/bin/activate
python -m pip install -r tools/musicxml_to_melo/requirements.txt -r notation/requirements-validation.txt
rustup toolchain install 1.96.0 --profile minimal
export RUSTUP_TOOLCHAIN=1.96.0
# Supply a new directory, not an existing one. Keep it outside the checkout.
bash tools/tests/run_tims_to_midi.sh "$HOME/tims-midi-proof"
```

The test downloads a pinned [MeloPresto Score](https://github.com/MeloPresto-LLC/melopresto-score) disk image. The image is checked against its pinned SHA-256 for your Mac's
architecture and mounted read-only. Score does not need to be installed
globally. Install `xmllint` first if it is not already on your PATH.

The stock CLI enriches a CC0 MusicXML exercise, then XML Schema and
Schematron check the output. Score's command-line export writes an actual
Standard MIDI File from that enriched input. The test also saves the
score in Score's native format, reopens it, exports a second MIDI file,
and independently parses both MIDI files. Expect MIDI keys 60, 64 and 67
together at beat zero and key 72 at beat two, 96 BPM from the beginning,
paired note releases in the half-note playback window (1.7 to 2 beats
after note-on, to allow for articulation), and unchanged note timing
after native save and reopen.

The GitHub Actions artifact contains the two MIDI files, the decoded
note report, and source, tool and artifact hashes. The local converter
analysis and console log are not published. No restricted corpus, live
Jammer device or store submission is needed.
