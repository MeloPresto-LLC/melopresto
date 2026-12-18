#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail

if [[ $# != 2 ]]; then
    echo "Usage: bash tools/tests/prove_tims_to_midi.sh /absolute/path/to/Score /absolute/path/to/new-output-dir" >&2
    exit 2
fi
score=$1
out=$2
if [[ $score != /* || ! -x $score || $out != /* || -e $out ]]; then
    echo "Supply an absolute executable Score path and a new absolute output directory." >&2
    exit 2
fi

cd "$(dirname "$0")/../.."
mkdir -p "$out"
mkdir "$out/isolated-home" "$out/tmp"
export TMPDIR="$out/tmp"
export CARGO_TARGET_DIR="$out/cargo-target"
cargo build --manifest-path Libraries/melo/Cargo.toml --locked --release -p melo-api --example chord_name
export MELO_CHORD_NAME_PROGRAM="$CARGO_TARGET_DIR/release/examples/chord_name"
if ! python -m tools.musicxml_to_melo.cli stock tools/tests/fixtures/tims_to_midi_c_major.musicxml \
    --output "$out/exercise.melo.musicxml" --analysis "$out/analysis.local.json" > "$out/converter.local.log"; then
    echo "Stock conversion failed. See analysis.local.json and converter.local.log in the output directory." >&2
    exit 1
fi
export XML_CATALOG_FILES="$PWD/notation/musicxml/schema/catalog.xml"
xmllint --nonet --noout --schema notation/musicxml/schema/musicxml.xsd "$out/exercise.melo.musicxml"
python notation/musicxml/tests/schematron.py notation/musicxml/tests/validations/melo.xsl "$out/exercise.melo.musicxml"
python - "$out/exercise.melo.musicxml" <<'PY'
import sys
import xml.etree.ElementTree as ET
score = ET.parse(sys.argv[1])
if not any(node.tag.startswith("{urn:melopresto:musicxml:5}") for node in score.iter()):
    sys.exit("The converter did not emit a Melo-MusicXML v5 extension.")
PY

# Isolate app state and use the same conversion entry point on every call.
run_score() {
    HOME="$out/isolated-home" CFFIXED_USER_HOME="$out/isolated-home" \
        XDG_CONFIG_HOME="$out/isolated-home/config" XDG_DATA_HOME="$out/isolated-home/data" \
        "$score" "$@"
}
run_score -o "$out/direct.mid" "$out/exercise.melo.musicxml"
run_score -o "$out/exercise.mscz" "$out/exercise.melo.musicxml"
run_score -o "$out/reopened.mid" "$out/exercise.mscz"
python tools/tests/assert_tims_to_midi.py "$out/direct.mid" "$out/reopened.mid" | tee "$out/midi-notes.txt"
