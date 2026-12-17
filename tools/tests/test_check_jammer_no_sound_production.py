# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""The rule of `tools/check_jammer_no_sound_production.py`, on small linker maps."""

import importlib.util
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location("check_jammer_no_sound_production", TOOLS / "check_jammer_no_sound_production.py")
check = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = check
_SPEC.loader.exec_module(check)

DEPS = "/w/Libraries/melo/target/aarch64-linux-android/release/deps"
HEADER = "             VMA              LMA     Size Align Out     In      Symbol\n"


def section(name: str, size: int, entries: list[tuple[str, str, int, list[str]]]) -> str:
    """One output section of an lld map with its input sections and their symbols."""
    lines = [f"{0x1000:16x} {0x1000:16x} {size:8x}     4 {name}"]
    for object_path, input_section, input_size, symbols in entries:
        lines.append(f"{0x1000:16x} {0x1000:16x} {input_size:8x}     4         {object_path}:({input_section})")
        lines.extend(f"{0x1000:16x} {0x1000:16x} {input_size:8x}     1                 {symbol}" for symbol in symbols)
    return "\n".join(lines) + "\n"


def rlib(crate: str) -> str:
    return f"{DEPS}/lib{crate}-0123456789abcdef.rlib({crate}-0123456789abcdef.{crate}.aaaa-cgu.0.rcgu.o)"


FACTS = (rlib("melo_sound"), ".text._ZN10melo_sound23read_sound_library_text17h0123456789abcdefE", 0x46C, ["_ZN10melo_sound23read_sound_library_text17h0123456789abcdefE"])
OWN = (f"{DEPS}/melopresto_jammer_engine.melopresto_jammer_engine.bbbb-cgu.0.rcgu.o", ".text._ZN24melopresto_jammer_engine12jammer_audio15JammerAudioCore13render_frames17h0123456789abcdefE", 0x200, [])
CLICK = (f"{DEPS}/melopresto_jammer_engine.melopresto_jammer_engine.bbbb-cgu.0.rcgu.o", ".text._ZN24melopresto_jammer_engine12lesson_click11LessonClick3mix17h0123456789abcdefE", 0x80, [])


def test_a_library_of_facts_the_callback_and_the_lesson_click_passes():
    violations, remnants, table = check.check_map(HEADER + section(".text", 0x700, [FACTS, OWN, CLICK]))
    assert violations == [] and remnants == []
    assert table["melo_sound"]["code"] == 0x46C
    assert table["melopresto_jammer_engine (the library's own code)"]["code"] == 0x280


def test_the_component_and_what_it_renders_with_are_refused_by_name():
    for symbol in (
        "_ZN8melo_api11ModalEngine13render_stereo17h0123456789abcdefE",
        "_ZN10melo_sound11ModalEngine6render17h0123456789abcdefE",
        "_ZN8dt_sound9ModalCore6render17h0123456789abcdefE",
        "_ZN8dt_synth10ModalVoice4tick17h0123456789abcdefE",
        "_ZN8dt_sound8Freeverb3new17h0123456789abcdefE",
        "_ZN4core3ptr44drop_in_place$LT$melo_sound..ModalEngine$GT$17h0123456789abcdefE",
    ):
        text = HEADER + section(".text", 0x700, [FACTS, (rlib("melo_api"), f".text.{symbol}", 0x40, [symbol])])
        violations, _, _ = check.check_map(text)
        assert len(violations) == 1 and "bytes of code" in violations[0], symbol


def test_any_code_or_data_of_dt_synth_or_dt_sound_is_refused_whatever_it_is_called():
    for crate in ("dt_synth", "dt_sound"):
        code = HEADER + section(".text", 0x40, [(rlib(crate), ".text._ZN7harmless4name17h0123456789abcdefE", 0x40, [])])
        data = HEADER + section(".rodata", 0x10, [(rlib(crate), ".rodata..Lanon.0", 0x10, [])])
        assert len(check.check_map(code)[0]) == 1
        assert len(check.check_map(data)[0]) == 1


def test_the_exception_table_of_a_dropped_function_is_counted_and_does_not_fail():
    table = (rlib("melo_api"), ".gcc_except_table._ZN8melo_api11ModalEngine17from_library_text17h0123456789abcdefE", 0x84, [])
    violations, remnants, _ = check.check_map(HEADER + section(".text", 0x46C, [FACTS]) + section(".gcc_except_table", 0x84, [table]))
    assert violations == []
    assert len(remnants) == 1 and "exception tables" in remnants[0]


def test_a_symbol_is_refused_in_either_spelling_and_the_73_are_each_refused():
    assert len(check.SOUND_PRODUCTION_SYMBOLS) == 73
    for symbol in check.SOUND_PRODUCTION_SYMBOLS:
        assert check.forbidden(symbol + "::h0123456789abcdef"), symbol
    assert check.forbidden("melo_api::ModalEngine::render_stereo::h2d8f2c98cd519645")
    assert check.forbidden("core::ptr::drop_in_place<dt_sound::ModalCore>::h27e2fc071dbacdfa (.llvm.1167407340542765196)")
    for kept in (
        "melo_api::note_start_event::h0123456789abcdef",
        "melo_sound::read_sound_library_text::h0123456789abcdef",
        "melopresto_jammer_engine::jammer_audio::JammerAudioCore::render_frames::h0123456789abcdef",
        "melopresto_jammer_engine::lesson_click::LessonClick::mix::h0123456789abcdef",
        "dt_tuning::Dtf0JiMap::lookup::h0123456789abcdef",
    ):
        assert not check.forbidden(kept), kept


def test_the_fixture_names_of_the_kept_list_tests_read_as_meant():
    assert check.demangle_rust("_ZN65_$LT$melo_sound..MeloSoundError$u20$as$u20$core..fmt..Display$GT$3fmt17h0123456789abcdefE") == "<melo_sound::MeloSoundError as core::fmt::Display>::fmt"
    assert check.demangle_rust("_ZN4core3ptr44drop_in_place$LT$melo_sound..StringVoice$GT$17h0123456789abcdefE") == "core::ptr::drop_in_place<melo_sound::StringVoice>"
    assert check.demangle_rust("_ZN6fundsp6biquad4tick17h0123456789abcdefE") == "fundsp::biquad::tick"


def test_a_mangled_name_reads_as_its_path():
    assert check.demangle_rust("_ZN8dt_sound9ModalCore6render17h81f351b4e4663c95E") == "dt_sound::ModalCore::render"
    assert check.demangle_rust("_ZN4core3ptr44drop_in_place$LT$melo_sound..ModalEngine$GT$17hc3e4708893edb9a7E") == "core::ptr::drop_in_place<melo_sound::ModalEngine>"


# --- the check refuses to pass on nothing ------------------------------------------------------

def test_a_check_given_no_map_or_no_library_is_refused(tmp_path):
    import pytest
    for map_path, library in ((None, None), (tmp_path / "a.map", None), (None, tmp_path / "a.so")):
        with pytest.raises(SystemExit) as refused:
            check.report("nothing", map_path, library, None)
        assert refused.value.code not in (0, None)
    with pytest.raises(SystemExit) as refused:
        check.main(["check"])
    assert refused.value.code not in (0, None)


def test_a_symbol_lister_that_fails_fails_the_check(tmp_path, monkeypatch):
    import pytest
    failing = tmp_path / "llvm-nm"
    failing.write_text("#!/bin/sh\necho 'no such file' >&2\nexit 1\n")
    failing.chmod(0o755)
    monkeypatch.setattr(check, "llvm_tool", lambda name: failing)
    with pytest.raises(SystemExit) as refused:
        check.library_symbols(tmp_path / "libmelopresto_jammer_engine.so")
    assert "llvm-nm" in str(refused.value)
    # A lister that runs and lists nothing reads nothing: a library with no symbol cannot pass either.
    silent = tmp_path / "silent-nm"
    silent.write_text("#!/bin/sh\nexit 0\n")
    silent.chmod(0o755)
    monkeypatch.setattr(check, "llvm_tool", lambda name: silent)
    with pytest.raises(SystemExit) as refused:
        check.check_library(tmp_path / "libmelopresto_jammer_engine.so")
    assert "no symbol" in str(refused.value)


# --- the map checked is the map of the library checked -----------------------------------------

LAYOUT_MAP = (
    HEADER
    + f"{0x238:16x} {0x238:16x} {0x98:8x}     4 .note.android.ident\n"
    + f"{0x1000:16x} {0x1000:16x} {0x700:8x}     4 .text\n"
    + f"{0x1000:16x} {0x1000:16x} {0x46C:8x}     4         {rlib('melo_sound')}:(.text._ZN10melo_sound23read_sound_library_text17h0123456789abcdefE)\n"
    + f"{0x1000:16x} {0x1000:16x} {0x46C:8x}     1                 _ZN10melo_sound23read_sound_library_text17h0123456789abcdefE\n"
    + f"{0x1470:16x} {0x1470:16x} {0x40:8x}     4         {DEPS}/melopresto_jammer_engine.melopresto_jammer_engine.bbbb-cgu.0.rcgu.o:(.text.JNI_OnLoad)\n"
    + f"{0x1470:16x} {0x1470:16x} {0x40:8x}     1                 JNI_OnLoad\n"
    + f"{0x2000:16x} {0x2000:16x} {0x100:8x}     8 .rodata\n"
    + f"{0x3000:16x} {0x3000:16x} {0x20:8x}     8 .bss\n"
    + f"{0:16x} {0:16x} {0x55:8x}     1 .comment\n"
)
LAYOUT_SECTIONS = [(".note.android.ident", 0x238, 0x98), (".text", 0x1000, 0x700), (".rodata", 0x2000, 0x100), (".bss", 0x3000, 0x20)]
LAYOUT_DYNAMIC = [("JNI_OnLoad", 0x1470)]


def test_a_map_matches_the_library_it_was_written_with():
    assert check.layout_mismatch(LAYOUT_MAP, LAYOUT_SECTIONS, LAYOUT_DYNAMIC) is None
    # A Thumb function's address has its lowest bit set in the symbol table and not in the map.
    assert check.layout_mismatch(LAYOUT_MAP, LAYOUT_SECTIONS, [("JNI_OnLoad", 0x1471)]) is None


def test_a_map_of_another_link_does_not_match():
    grown = [(name, address, size + (0x10 if name == ".text" else 0)) for name, address, size in LAYOUT_SECTIONS]
    assert ".text" in check.layout_mismatch(LAYOUT_MAP, grown, LAYOUT_DYNAMIC)
    moved = [(name, address + (0x1000 if name == ".rodata" else 0), size) for name, address, size in LAYOUT_SECTIONS]
    assert ".rodata" in check.layout_mismatch(LAYOUT_MAP, moved, LAYOUT_DYNAMIC)
    assert "JNI_OnLoad" in check.layout_mismatch(LAYOUT_MAP, LAYOUT_SECTIONS, [("JNI_OnLoad", 0x1480)])
    assert "uniffi_x" in check.layout_mismatch(LAYOUT_MAP, LAYOUT_SECTIONS, LAYOUT_DYNAMIC + [("uniffi_x", 0x1500)]), "a symbol the map does not hold"
    extra = LAYOUT_SECTIONS + [(".data", 0x4000, 0x8)]
    assert ".data" in check.layout_mismatch(LAYOUT_MAP, extra, LAYOUT_DYNAMIC), "a section the map does not hold"
    # Nothing to compare is no match: an empty section table or no exported symbol proves nothing.
    assert check.layout_mismatch(LAYOUT_MAP, [], LAYOUT_DYNAMIC) is not None
    assert check.layout_mismatch(LAYOUT_MAP, LAYOUT_SECTIONS, []) is not None
    assert check.layout_mismatch("", LAYOUT_SECTIONS, LAYOUT_DYNAMIC) is not None


def test_the_map_stays_beside_cargos_own_output_and_is_named_for_its_variant(tmp_path, monkeypatch):
    monkeypatch.setenv("CARGO_TARGET_DIR", str(tmp_path / "target"))
    release = check.map_path("arm64-v8a", None)
    debug = check.map_path("arm64-v8a", "jammer-debug-param-bridge")
    other = check.map_path("armeabi-v7a", None)
    assert release.parent == tmp_path / "target" / "aarch64-linux-android" / "release"
    assert other.parent == tmp_path / "target" / "armv7-linux-androideabi" / "release"
    assert len({release, debug, other}) == 3, "each ABI and each variant has its own map"
    assert release.parent / "libmelopresto_jammer_engine.so" in check.cargo_libraries("arm64-v8a")


# --- what is kept of melo-sound is file reading and facts, by a list --------------------------

def kept(*sections):
    """A map whose `.text` holds these sections of melo-sound's object files."""
    return HEADER + section(".text", 0x1000, [(rlib("melo_sound"), f".text.{name}", 0x40, [name]) for name in sections])


def test_the_readers_the_facts_and_the_file_types_of_melo_sound_are_allowed():
    allowed = kept(
        "_ZN10melo_sound23read_sound_library_text17h0123456789abcdefE",
        "_ZN10melo_sound19read_melo_sound_str17h0123456789abcdefE",
        "_ZN10melo_sound20read_temperament_str17h0123456789abcdefE",
        "_ZN10melo_sound14note_frequency17h0123456789abcdefE",
        "_ZN10melo_sound18sounding_frequency17h0123456789abcdefE",
        "_ZN10melo_sound29blues_blue_axis_is_blue_class17h0123456789abcdefE",
        "_ZN10melo_sound11Temperament6ji_map17h0123456789abcdefE",
        "_ZN65_$LT$melo_sound..MeloSoundError$u20$as$u20$core..fmt..Display$GT$3fmt17h0123456789abcdefE",
        "_ZN4core3ptr42drop_in_place$LT$melo_sound..MeloSound$GT$17h0123456789abcdefE",
        "_ZN174_$LT$melo_sound.._..$LT$impl$u20$serde_core..de..Deserialize$u20$for$u20$melo_sound..ArousalExpression$GT$..deserialize..__FieldVisitor$u20$as$u20$serde_core..de..Visitor$GT$9visit_str17h0123456789abcdefE",
        "_ZN10serde_json2de21Deserializer$LT$R$GT$12parse_number17h0123456789abcdefE",
        "_ZN9hashbrown3map28HashMap$LT$K$C$V$C$S$C$A$GT$6insert17h0123456789abcdefE",
    )
    assert check.kept_melo_sound_violations(allowed) == []


def test_anything_else_kept_from_melo_sound_fails_until_it_is_listed():
    for name, what in (
        ("_ZN10melo_sound12string_modes17h0123456789abcdefE", "string_modes"),  # where partials are placed for a voice: synthesis
        ("_ZN10melo_sound11StringVoice5start17h0123456789abcdefE", "StringVoice"),
        ("_ZN4core3ptr44drop_in_place$LT$melo_sound..StringVoice$GT$17h0123456789abcdefE", "StringVoice"),
        ("_ZN10melo_sound11ModalEngine6render17h0123456789abcdefE", "ModalEngine"),
        ("_ZN4core3ptr44drop_in_place$LT$dt_synth..Bank$LT$_$GT$$GT$17h0123456789abcdefE", "dt_synth"),
        ("_ZN6fundsp6biquad4tick17h0123456789abcdefE", "fundsp"),
    ):
        found = check.kept_melo_sound_violations(kept("_ZN10melo_sound14note_frequency17h0123456789abcdefE", name))
        assert len(found) == 1 and what in found[0], (name, found)
    # A spelling the list cannot read is refused, not passed.
    unreadable = check.kept_melo_sound_violations(kept("_RNvCs1234_10melo_sound12string_modes"))
    assert len(unreadable) == 1
    # The same names in another crate's object files are not this test's business.
    elsewhere = HEADER + section(".text", 0x40, [(rlib("melo_api"), ".text._ZN8melo_api9something17h0123456789abcdefE", 0x40, [])])
    assert check.kept_melo_sound_violations(elsewhere) == []


def mangled(*segments):
    """A name in the spelling the linker map holds: each segment with its length, then a hash."""
    return "_ZN" + "".join(f"{len(segment)}{segment}" for segment in segments) + "17h0123456789abcdefE"


def test_the_fixture_spelling_reads_back_as_the_path_it_was_made_from():
    assert check.demangle_rust(mangled("melo_sound", "Temperament", "ji_map")).startswith("melo_sound::Temperament::ji_map")
    assert mangled("melo_sound", "note_frequency") == "_ZN10melo_sound14note_frequency17h0123456789abcdefE"


def test_an_item_is_allowed_by_its_whole_path_not_by_its_type_or_by_how_its_name_starts():
    # A method of a listed file type that is not itself listed.
    for name, what in (
        (mangled("melo_sound", "Temperament", "retune"), "melo_sound::Temperament::retune"),
        (mangled("melo_sound", "MeloSound", "render"), "melo_sound::MeloSound::render"),
        (mangled("melo_sound", "MeloSoundError", "voice"), "melo_sound::MeloSoundError::voice"),
        # A function that only starts as a listed reader or fact does.
        (mangled("melo_sound", "read_and_render"), "melo_sound::read_and_render"),
        (mangled("melo_sound", "read_melo_sound_str_and_play"), "melo_sound::read_melo_sound_str_and_play"),
        (mangled("melo_sound", "blues_blue_axis_voices"), "melo_sound::blues_blue_axis_voices"),
        (mangled("melo_sound", "BLUES_BLUE_AXIS_PARTIALS"), "melo_sound::BLUES_BLUE_AXIS_PARTIALS"),
    ):
        found = check.kept_melo_sound_violations(kept(mangled("melo_sound", "note_frequency"), name))
        assert len(found) == 1 and what in found[0], (name, found)
    # The listed ones, by their whole paths, with a closure inside one.
    assert check.kept_melo_sound_violations(kept(
        mangled("melo_sound", "Temperament", "ji_map"), mangled("melo_sound", "read_melo_sound_str", "{{closure}}"),
        mangled("melo_sound", "blues_blue_axis_alignment_positions"), mangled("melo_sound", "BLUES_BLUE_AXIS_MAPS"))) == []
    assert not any(name.endswith("*") for name in check.KEPT_MELO_SOUND), "no entry of the list is a prefix"
    assert "_" not in check.KEPT_MELO_SOUND, "the unnamed module is no entry: it has a rule of its own"


def test_the_unnamed_module_admits_only_serdes_readers_of_listed_file_types():
    reader = "_$LT$melo_sound.._..$LT$impl$u20$serde_core..de..Deserialize$u20$for$u20$melo_sound..{}$GT$..deserialize..__Visitor$u20$as$u20$serde_core..de..Visitor$GT$"
    assert check.kept_melo_sound_violations(kept(mangled(reader.format("MeloSound"), "expecting"), mangled(reader.format("Adsr4"), "visit_seq"))) == []
    # The reader of a type that is not listed.
    found = check.kept_melo_sound_violations(kept(mangled(reader.format("StringVoice"), "expecting")))
    assert len(found) == 1 and "melo_sound::StringVoice" in found[0], found
    # Anything else under the unnamed module: a plain function, or another trait's code for a listed type.
    for name in (mangled("melo_sound", "_", "render"),
                 mangled("_$LT$melo_sound.._..$LT$impl$u20$melo_sound..Voice$u20$for$u20$melo_sound..MeloSound$GT$..start..Inner$u20$as$u20$core..ops..Drop$GT$", "drop")):
        found = check.kept_melo_sound_violations(kept(name))
        assert len(found) == 1 and "unnamed module" in found[0], (name, found)


def test_a_trait_method_of_a_listed_type_is_allowed_only_for_a_listed_trait():
    def as_trait(type_name, trait):
        return "_$LT$melo_sound.." + type_name + "$u20$as$u20$" + trait.replace("::", "..") + "$GT$"
    # The wording of the readers' error: the one trait of a melo-sound type in the library today.
    assert check.kept_melo_sound_violations(kept(mangled(as_trait("MeloSoundError", "core::fmt::Display"), "fmt"))) == []
    assert "core::fmt::Display" in check.KEPT_MELO_SOUND_TRAITS and all(len(reason) > 10 for reason in check.KEPT_MELO_SOUND_TRAITS.values())
    # Any other trait's method of a listed type is refused, though the type itself is listed.
    for type_name, trait, method in (("MeloSound", "dt_core::Voice", "render"), ("Temperament", "core::iter::Iterator", "next"),
                                     ("MeloSound", "core::ops::Drop", "drop"), ("Exciter", "melo_sound::Sounding", "start")):
        found = check.kept_melo_sound_violations(kept(mangled(as_trait(type_name, trait), method)))
        assert found and any(f"melo_sound::{type_name} as {trait}" in problem for problem in found), (trait, found)
    # And in another crate's object too.
    elsewhere = HEADER + section(".text", 0x1000, [(rlib("melo_api"), ".text." + mangled(as_trait("MeloSound", "core::ops::Drop"), "drop"), 0x40, [])])
    assert len(check.kept_melo_sound_violations(elsewhere)) == 1


def test_melo_sound_named_in_another_crates_object_is_read_too():
    def elsewhere(name):
        return HEADER + section(".text", 0x1000, [(rlib("melo_api"), f".text.{name}", 0x40, [name])])
    # An instance of generic code, or a conversion, compiled into another crate's object: its name still says what of melo-sound it is.
    assert check.kept_melo_sound_violations(elsewhere(mangled("core", "ptr", "drop_in_place$LT$melo_sound..MeloSound$GT$"))) == []
    assert check.kept_melo_sound_violations(elsewhere(mangled("core", "ptr", "drop_in_place$LT$alloc..vec..Vec$LT$melo_sound..MeloSoundDiagnostic$GT$$GT$"))) == []
    found = check.kept_melo_sound_violations(elsewhere(mangled("core", "ptr", "drop_in_place$LT$melo_sound..StringVoice$GT$")))
    assert len(found) == 1 and "melo_sound::StringVoice" in found[0] and "melo_api" in found[0], found
    found = check.kept_melo_sound_violations(elsewhere(mangled("melo_api", "sound", "_$LT$impl$u20$melo_api..Sound$GT$", "start_with$LT$melo_sound..string_modes$GT$")))
    assert len(found) == 1 and "melo_sound::string_modes" in found[0], found
    # Another crate's own code that names nothing of melo-sound is not read: other crates are not held to the list of library crates here.
    assert check.kept_melo_sound_violations(elsewhere(mangled("fundsp", "biquad", "tick"))) == []


def test_the_list_of_what_may_be_kept_says_why_for_each_entry():
    assert check.KEPT_MELO_SOUND, "the list is stated in the tool"
    for name, reason in check.KEPT_MELO_SOUND.items():
        assert reason and len(reason) > 10, name
    for never in ("ModalEngine", "string_modes", "StringVoice"):
        assert never not in check.KEPT_MELO_SOUND


def test_a_package_is_an_apk_or_an_app_bundle():
    assert check.package_libraries(["lib/arm64-v8a/libmelopresto_jammer_engine.so", "assets/x.json", "lib/armeabi-v7a/libc++_shared.so"]) == [
        ("arm64-v8a", "lib/arm64-v8a/libmelopresto_jammer_engine.so"), ("armeabi-v7a", "lib/armeabi-v7a/libc++_shared.so")]
    assert check.package_libraries(["base/lib/arm64-v8a/libmelopresto_synth_aap.so", "base/manifest/AndroidManifest.xml"]) == [
        ("arm64-v8a", "base/lib/arm64-v8a/libmelopresto_synth_aap.so")]
    assert check.package_libraries(["classes.dex"]) == []
