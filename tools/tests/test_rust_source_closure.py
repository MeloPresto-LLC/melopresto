# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""A Gradle task that runs cargo for a package declares every source the package is built from."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import rust_source_closure as closure  # noqa: E402

JAMMER = ROOT / "sdk/examples/melopresto-jammer-kotlin"
BUILD_FILES = [JAMMER / "app/build.gradle.kts", JAMMER / "synth-plugin/build.gradle.kts"]


def relative(paths):
    return {str(Path(path).resolve().relative_to(ROOT)) for path in paths}


def test_the_closure_holds_every_local_crate_the_plug_in_is_built_from():
    found = relative(closure.paths("melopresto-synth-aap"))
    for needed in ("sdk/apps/melopresto-synth-aap/plugin", "sdk/realtime-export/session",
                   "Libraries/melo/crates/melo-synth-bridge", "Libraries/melo/crates/melo-api",
                   "Libraries/melo/Cargo.toml", "Libraries/melo/Cargo.lock"):
        assert needed in found, needed
    engine = relative(closure.paths("melopresto-jammer-engine"))
    assert "sdk/examples/melopresto-jammer-kotlin/engine" in engine
    assert "sdk/realtime-export/session" in engine


def test_the_digest_is_stable_and_follows_its_inputs():
    meta = closure.metadata()
    before = closure.digest("melopresto-synth-aap", meta=meta)
    assert before == closure.digest("melopresto-synth-aap", meta=meta)
    extra = ROOT / "sdk/apps/melopresto-synth-aap/README.md"
    assert closure.digest("melopresto-synth-aap", [extra], meta=meta) != before


def cargo_tasks(text):
    """Each Gradle task body that runs cargo for a package: (task name, package, body)."""
    out = []
    for match in re.finditer(r'(?:val (\w+) by tasks\.registering\(Exec::class\)|tasks\.register<Exec>\((\w+)\))\s*\{', text):
        start, depth, at = match.end(), 1, match.end()
        while depth:
            depth += {"{": 1, "}": -1}.get(text[at], 0)
            at += 1
        body = text[start:at]
        package = re.search(r'"-p",\s*"([\w-]+)"', body)
        if package and '"cargo"' in body:
            out.append((match.group(1) or match.group(2), package.group(1), body))
        elif "buildMeloPrestoSynthAapProgram" in body:
            # The plug-in library's own build program (tools/build_melopresto_synth_aap.py) runs cargo for it.
            out.append((match.group(1) or match.group(2), "melopresto-synth-aap", body))
    return out


def test_every_cargo_task_of_jammers_build_declares_its_package_closure_as_inputs():
    tasks = [(path.name, *task) for path in BUILD_FILES for task in cargo_tasks(path.read_text())]
    assert {package for _, _, package, _ in tasks} >= {"melopresto-synth-aap", "melopresto-jammer-engine"}
    for file, name, package, body in tasks:
        assert f'rustSourceInputs("{package}"' in body, (
            f"{file}: task {name} runs cargo for {package} but does not declare the sources of {package}'s "
            "dependency closure as its inputs (rustSourceInputs, from tools/rust_source_closure.py)")


def test_every_file_the_closures_compile_in_is_a_declared_input():
    """include_str!, include_bytes! and include! read files outside a crate's folder (note-label packs, the
    syntonic temperament, receiver profiles): each one found in a closure must lie within the inputs."""
    meta = closure.metadata()
    for package in ("melopresto-synth-aap", "melopresto-jammer-engine"):
        inputs = [Path(p).resolve() for p in closure.paths(package, meta=meta)]
        found = closure.included_files(closure.closure(package, meta))
        assert any("note-labels/packs" in str(path) for _, _, path in found), "the scan found no note-label pack"
        assert any(path.name == "syntonic.temperament.json" for _, _, path in found)
        for source, literal, path in found:
            assert path.exists(), f"{source}: {literal} does not exist"
            assert any(path == root or root in path.parents for root in inputs), f"{source}: {literal} is not an input of {package}"


def test_a_build_that_links_melo_api_has_every_workspace_crate_as_input():
    """melo-api's build.rs hashes every crate under Libraries/melo/crates, examples included."""
    found = relative(closure.paths("melopresto-synth-aap"))
    assert "Libraries/melo/crates" in found


def test_the_digest_refuses_an_untracked_file_the_build_could_compile():
    """The digest hashes tracked files only, so an untracked module the build would compile is refused rather
    than left out of the digest."""
    meta = closure.metadata()
    stray = ROOT / "sdk/apps/melopresto-synth-aap/plugin/src/untracked_probe.rs"
    roots = closure.paths("melopresto-synth-aap", meta=meta)
    try:
        stray.write_text("// an untracked file\n")
        assert stray not in set(closure.files(roots)), "an untracked file was read as a build input"
        try:
            closure.synth_digest(meta)
        except SystemExit as refusal:
            assert "untracked_probe.rs" in str(refusal), refusal
        else:
            raise AssertionError("the digest was taken with an untracked module beside the sources")
    finally:
        stray.unlink()


def test_a_crates_own_tests_are_not_build_inputs():
    """A change to a test of the plug-in crate changes neither its library nor the digest."""
    meta = closure.metadata()
    found = {str(path.relative_to(ROOT)) for path in closure.files(closure.paths("melopresto-synth-aap", meta=meta))}
    assert "sdk/apps/melopresto-synth-aap/plugin/src/plugin.rs" in found
    assert not [name for name in found if name.startswith("sdk/apps/melopresto-synth-aap/plugin/tests/")]
    assert "Libraries/melo/crates/melo-api/build.rs" in found


def _refused(meta):
    try:
        closure.synth_digest(meta)
    except SystemExit as refusal:
        return str(refusal)
    return None


def test_the_digest_refuses_an_ignored_file_a_generator_reads():
    """melo_synth_library reads every file of Sounds/library/bodies ending .body.json, an AppleDouble
    ._x.body.json (which Git ignores) among them: the digest refuses it rather than leave it out."""
    meta = closure.metadata()
    stray = ROOT / "Sounds/library/bodies/._untracked_probe.body.json"
    try:
        stray.write_text("{}\n")
        assert "._untracked_probe.body.json" in (_refused(meta) or ""), "an ignored file a generator reads was left out of the digest"
    finally:
        stray.unlink()


def test_the_digest_refuses_a_file_root_git_does_not_track():
    """A file the build compiles in (an include_str! target) or that names itself as an input, which
    Git does not track, is refused wherever it lies, also inside a crate's tests/."""
    stray = ROOT / "sdk/apps/melopresto-synth-aap/plugin/tests/untracked_probe.json"
    try:
        stray.write_text('"one"\n')
        try:
            closure.files([stray], refuse_untracked=True)
        except SystemExit as refusal:
            assert "untracked_probe.json" in str(refusal)
        else:
            raise AssertionError("an untracked file root was left out of the digest")
    finally:
        stray.unlink()


def test_the_digest_refuses_a_symbolic_link():
    meta = closure.metadata()
    link = ROOT / "Sounds/library/bodies/untracked_probe_link.body.json"
    try:
        link.symlink_to("acoustic-guitar.body.json")
        assert "untracked_probe_link.body.json" in (_refused(meta) or ""), "a symbolic link was followed into the digest"
    finally:
        link.unlink()


SINGER = "sdk/audio/melosinger"


def test_the_closure_holds_melopresto_singer_and_the_voice_it_compiles_in():
    """MeloPresto Singer lives in the plug-in's library: the core, the support crate, the build script, the
    note-class catalogue it checks and the voice the core compiles in are sources; the crates' own tests
    and Cargo's build output are not."""
    meta = closure.metadata()
    found = {str(path.relative_to(ROOT)) for path in closure.files(closure.paths("melopresto-synth-aap", meta=meta))}
    for needed in ("src/lib.rs", "src/bank.rs", "build.rs", "Cargo.toml", "assets/catalogue.tsv", "assets/voice.f32",
                   "assets/fricatives.f32", "support/src/lib.rs", "support/Cargo.toml"):
        assert f"{SINGER}/{needed}" in found, needed
    for kept_out in ("tests/", "support/tests/", "target/"):
        assert not [name for name in found if name.startswith(f"{SINGER}/{kept_out}")], kept_out


def test_a_file_a_build_script_writes_is_not_a_source():
    """include!(concat!(env!("OUT_DIR"), "/catalogue.rs")) names a file the crate's build.rs writes while it
    is built; what it is made from (build.rs and what build.rs reads) is in the crate's folder."""
    meta = closure.metadata()
    found = closure.included_files(closure.closure("melopresto-synth-aap", meta))
    assert not [literal for _, literal, _ in found if literal.endswith("catalogue.rs")]
    assert all(path.is_relative_to(ROOT) for _, _, path in found), [str(path) for _, _, path in found if not path.is_relative_to(ROOT)]
    # Only sources a build compiles are read: not a crate's own tests, one of which quotes the macro in text.
    assert not [source for source, _, _ in found if not closure.built(source)]


def test_the_digest_is_taken_beside_cargos_build_output_of_melosinger():
    """MeloSinger is its own Cargo workspace, whose build output is the folder `target` beside its
    Cargo.toml (as Libraries/melo/target is the main workspace's): CHECK-002 runs its tests before it
    takes the digest. What lies there neither stops the digest nor changes it."""
    meta = closure.metadata()
    target = ROOT / SINGER / "target"
    made = not target.exists()
    probe = target / "untracked_probe.rlib"
    try:
        target.mkdir(exist_ok=True)
        probe.write_text("one\n")
        first = closure.synth_digest(meta)
        probe.write_text("two\n")
        assert closure.synth_digest(meta) == first
        assert not [path for path in closure.paths("melopresto-synth-aap", meta=meta) if target == path or target in Path(path).parents]
    finally:
        probe.unlink(missing_ok=True)
        if made:
            target.rmdir()


def test_the_digest_refuses_an_untracked_file_in_melosingers_folder():
    meta = closure.metadata()
    for place in ("untracked_probe.txt", "assets/untracked_probe.f32", "src/untracked_probe.rs", "support/src/untracked_probe.rs"):
        stray = ROOT / SINGER / place
        try:
            stray.write_text("// an untracked file\n")
            assert Path(place).name in (_refused(meta) or ""), f"{place} was left out of the digest"
        finally:
            stray.unlink()


def test_finders_own_file_neither_refuses_the_digest_nor_changes_it():
    """macOS writes .DS_Store into any folder opened in Finder. A file of exactly that name under a
    closure folder does not refuse the digest and does not change it; any other untracked file beside
    it still refuses."""
    meta = closure.metadata()
    before = closure.synth_digest(meta)
    places = [ROOT / "Libraries/melo/crates/melo-staff/.DS_Store", ROOT / "Libraries/melo/crates/melo-staff/assets/.DS_Store",
              ROOT / "Sounds/library/bodies/.DS_Store", ROOT / SINGER / ".DS_Store", ROOT / SINGER / "assets/.DS_Store",
              ROOT / "sdk/examples/melopresto-jammer-kotlin/synth-plugin/src/main/.DS_Store"]
    assert not [path for path in places if path.exists()], "a .DS_Store is already there; the test would remove it"
    try:
        for index, path in enumerate(places):
            path.write_bytes(b"\0\0\0\1Bud1" + bytes([index]))
        assert _refused(meta) is None, _refused(meta)
        assert closure.synth_digest(meta) == before
        assert not [path for path in closure.files(closure.paths("melopresto-synth-aap", closure.SYNTH_EXTRA, meta)) if path.name == ".DS_Store"]
        for near in (".DS_Store.txt", "x.DS_Store", ".ds_store", "._.DS_Store", ".DS_Store~"):
            stray = places[0].with_name(near)
            if stray.exists():  # a file system that folds case shows .ds_store as the file already written
                continue
            try:
                stray.write_text("not Finder's file\n")
                assert near in (_refused(meta) or ""), f"{near} was left out of the digest"
            finally:
                stray.unlink()
    finally:
        for path in places:
            path.unlink(missing_ok=True)


def test_the_program_that_builds_the_plug_in_library_is_a_source_of_it():
    """tools/build_melopresto_synth_aap.py decides the paths the library is built through, and so its
    bytes: it is in the digest and among the Gradle task's inputs."""
    meta = closure.metadata()
    program = ROOT / "tools/build_melopresto_synth_aap.py"
    assert program in closure.files(closure.paths(closure.SYNTH_PACKAGE, closure.SYNTH_EXTRA, meta))
    gradle = (JAMMER / "synth-plugin/build.gradle.kts").read_text()
    assert 'rustSourceInputs("melopresto-synth-aap", listOf(buildMeloPrestoSynthAapProgram.asFile))' in gradle
