#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0

set -euo pipefail

script_dir="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
repo_root="$(CDPATH= cd -- "${script_dir}/.." && pwd)"
cd "${repo_root}"

fail() {
  printf 'CHECK-002: %s\n' "$*" >&2
  exit 1
}

# The Python checks below need the packages that the hosted check installs
# (.github/workflows/checks.yml). The gate must give the same result from any
# shell, so the gate chooses its interpreter itself: MELO_PYTHON_BIN when set,
# else the python3 on PATH when that python3 has the packages, else the nearest
# virtual environment (.venv) above the repository that has the packages.
gate_python_ready() {
  "$1" -c 'import jsonschema, lxml, music21, pandas, pytest' >/dev/null 2>&1
}
if [ -n "${MELO_PYTHON_BIN:-}" ]; then
  PATH="${MELO_PYTHON_BIN}:${PATH}"
elif ! gate_python_ready python3; then
  search_dir="${repo_root}"
  while [ "${search_dir}" != "/" ]; do
    if [ -x "${search_dir}/.venv/bin/python3" ] && gate_python_ready "${search_dir}/.venv/bin/python3"; then
      PATH="${search_dir}/.venv/bin:${PATH}"
      break
    fi
    search_dir="$(dirname -- "${search_dir}")"
  done
fi
export PATH
gate_python_ready python3 || fail "python3 ($(command -v python3)) lacks the gate's Python packages; install the set that .github/workflows/checks.yml installs, or set MELO_PYTHON_BIN to the bin directory of a Python that has that set"
echo "== Python for the gate: $(command -v python3) =="

[ -f ".split-units.toml" ] || fail "missing .split-units.toml"
[ -x "tools/check_architecture_rules.py" ] || fail "missing executable tools/check_architecture_rules.py"
[ -x "tools/check_dependency_boundaries.py" ] || fail "missing executable tools/check_dependency_boundaries.py"
[ -x "tools/check_research_aggregates.py" ] || fail "missing executable tools/check_research_aggregates.py"
[ -x "tools/check_split_readiness.sh" ] || fail "missing executable tools/check_split_readiness.sh"
[ -f ".github/workflows/checks.yml" ] || fail "missing .github/workflows/checks.yml"

echo "== receiver catalog: pinned policy engine, schema, evidence and publication =="
python3 tools/bootstrap_opa.py
python3 -m pytest tools/tests/test_receiver_catalog.py -q
python3 tools/receiver_catalog.py --output build/receiver-catalog/receiver-profiles.json

echo "== architecture rules + NAM-005 (dt-* vs melo-* vocabulary) =="
python3 tools/check_architecture_rules.py
echo "== dependency boundaries =="
python3 tools/check_dependency_boundaries.py
python3 tools/check_public_tree.py
echo "== standalone MeloSinger accepted assets, voice engine, and the engine under MeloPresto Support =="
python3 sdk/audio/melosinger/verify_assets.py
cargo test --manifest-path sdk/audio/melosinger/Cargo.toml --workspace --locked --offline
echo "== the Kernel's chord-naming program, which the Python chord-naming client runs =="
cargo build --manifest-path Libraries/melo/Cargo.toml --release --locked --offline -p melo-api --example chord_name
python3 tools/generate_chord_evidence_schema.py --check
python3 -m pytest tools/tests/test_chord_evidence_schema.py -q
echo "== MeloPresto Synth end-to-end fixtures hold the Kernel's staff state =="
python3 -m pytest tools/tests/test_melo_synth_e2e_fixtures.py -q
echo "== the AAP host library's licence texts are the recorded ones =="
python3 -m pytest tools/tests/test_stage_jammer_aap_notices.py tools/tests/test_jammer_melosinger_notices.py tools/tests/test_jammer_android_license_notices.py tools/tests/test_rust_source_closure.py tools/tests/test_melopresto_synth_tie.py -q
echo "== current nomenclature and real lesson consumers =="
python3 tools/check_current_nomenclature.py
python3 -m unittest tools.test_current_nomenclature
python3 -m unittest discover -s sdk/examples/melopresto-jammer-kotlin/respect-public -p 'test_*.py'
echo "== dependency boundary fixture tests =="
python3 -m pytest tools/test_dependency_boundaries.py -q
echo "== production conversion contracts =="
python3 -m pytest tools/tests/test_mt_production_conversion.py tools/tests/test_lyric_enrichment.py -q
# Corpus pilot manifests, private research aggregates and their tests
# live in staging. Public inputs are validated directly below.
echo "== canonical song schema =="
python3 tools/generate_song_schema.py --check
python3 -m pytest tools/tests/test_song_schema.py -q
cargo test --manifest-path Libraries/melo/Cargo.toml -p melo-api --features song-schema --test song_schema --locked --offline
echo "== canonical demonstration catalog =="
cargo run --manifest-path Libraries/melo/Cargo.toml -p jammer-shujaa-bindings --bin shujaa_demo_catalog --locked --offline -- --check .
echo "== real-time export canonical contract + tracked platform sources =="
python3 tools/check_realtime_export.py --mode final
python3 -m unittest tools.test_check_realtime_export
echo "== generated synth-compatibility table matches the conformance records =="
python3 tools/generate_compatible_synths.py --check
python3 -m pytest tools/tests/test_generate_compatible_synths.py -q

echo "== generated compatible-controllers table matches the controller profiles =="
python3 tools/generate_compatible_controllers.py --check
python3 -m pytest tools/tests/test_generate_compatible_controllers.py -q

cd Libraries/melo
cargo test --workspace --locked

echo "== dt-synth approximation path (dual-build contract) =="
cargo test -p dt-synth --no-default-features
cargo build -p dt-synth --no-default-features

cargo_deny_flags=(--locked)
if [ "${MELO_CARGO_DENY_NETWORK:-0}" = "1" ]; then
  cargo_deny_flags+=(--offline)
fi
tools/run_cargo_deny.sh "${cargo_deny_flags[@]}" check bans licenses sources
tools/run_cargo_deny.sh "${cargo_deny_flags[@]}" check advisories
tools/run_reuse_lint.sh

missing_license="$(
  cargo metadata --no-deps --format-version=1 |
    jq -r '.packages[] | select(.license == null or .license == "") | .name'
)"
if [ -n "${missing_license}" ]; then
  printf 'LIC-001: crates missing license metadata:\n%s\n' "${missing_license}" >&2
  exit 1
fi

workspace_license="$(
  awk '
    /^\[workspace.package\]/ { in_workspace=1; next }
    /^\[/ { in_workspace=0 }
    in_workspace && /^license[[:space:]]*=/ { print }
  ' Cargo.toml
)"
if [ -n "${workspace_license}" ]; then
  printf 'LIC-001: workspace-wide license is forbidden:\n%s\n' "${workspace_license}" >&2
  exit 1
fi

cd "${repo_root}"

if git rev-parse --is-inside-work-tree >/dev/null 2>&1; then
  tracked_generated="$(
    git ls-files |
      grep -E '(^|/)target/|\.app/|\.wasm\.html$' |
      cat || true
  )"
  if [ -n "${tracked_generated}" ]; then
    printf 'GEN-003: generated/build artifacts are tracked:\n%s\n' "${tracked_generated}" >&2
    exit 1
  fi
else
  printf 'CHECK-002: warning: not a Git worktree; skipped tracked generated-artifact scan\n' >&2
fi

printf 'split-readiness checks passed\n'
