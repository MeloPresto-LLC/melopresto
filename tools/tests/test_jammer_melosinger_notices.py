# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""The notices of MeloSinger's voice that a MeloPresto Jammer package carries.

MeloPresto Singer, the second plug-in of MeloPresto Synth's library, sings with the voice Katy
(recordings by digifishmusic, Creative Commons Attribution 4.0), compiled into that library. The
licence asks that the attribution, the licence and the statement of changes go with every copy, so
MeloPresto Jammer's package carries them as assets and its package checks refuse a package without them."""
import hashlib
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SINGER = ROOT / "sdk/audio/melosinger"
APP_BUILD = ROOT / "sdk/examples/melopresto-jammer-kotlin/app/build.gradle.kts"
NOTICES = ("ATTRIBUTION.md", "licenses/CC-BY-4.0.txt")
# The licence text as it is in the repository: Creative Commons Attribution 4.0 International, legal code.
LICENCE_SHA256 = "9e5f1b3c610b9c2da5c313bf81d577a7d1acec686bdb0384edefa6df0f90cd94"


def staging_problems(gradle):
    """What MeloPresto Jammer's app build lacks for the voice's notices."""
    problems = []
    listed = re.search(r"val meloSingerNotices = listOf\(([^)]*)\)", gradle)
    if not listed or tuple(re.findall(r'"([^"]+)"', listed.group(1))) != NOTICES:
        problems.append("the build does not list the voice's two notices")
    copy = re.search(r"val copyMeloSingerNotices by tasks\.registering\(Copy::class\) \{(.*?)\n\}", gradle, re.S)
    if not copy:
        problems.append("no task copies the voice's notices")
    else:
        if '"../../../audio/melosinger"' not in copy.group(1) or "include(meloSingerNotices)" not in copy.group(1):
            problems.append("the copy does not take the two notices from MeloSinger's own folder")
        if '"generated/notices/notices/melosinger"' not in copy.group(1):
            problems.append("the copy does not write into the package's notices")
    if not re.search(r"dependsOn\([^)]*copyAapNotices, copyMeloSingerNotices\)", gradle):
        problems.append("the tasks that read the generated assets do not wait for the copy")
    if '"assets/notices/melosinger/$notice" !in entries' not in gradle:
        problems.append("the package check does not ask for the voice's notices")
    if 'meloSingerNotices.map { "base/assets/notices/melosinger/$it" }.filter { it !in entries }' not in gradle:
        problems.append("the bundle check does not ask for the voice's notices")
    return problems


def test_jammers_build_stages_the_voices_notices_and_its_package_checks_ask_for_them():
    assert staging_problems(APP_BUILD.read_text()) == []
    assert 'assets.srcDir(layout.buildDirectory.dir("generated/notices"))' in APP_BUILD.read_text()


def test_a_build_without_the_staging_is_told():
    gradle = APP_BUILD.read_text()
    assert len(staging_problems(gradle.replace("copyAapNotices, copyMeloSingerNotices)", "copyAapNotices)"))) == 1
    assert len(staging_problems(gradle.replace('"assets/notices/melosinger/$notice" !in entries', '"x" !in entries'))) == 1
    assert len(staging_problems(gradle.replace('"base/assets/notices/melosinger/$it"', '"base/x/$it"'))) == 1
    assert staging_problems("") != []


def test_the_notices_are_tracked_and_say_what_the_licence_asks():
    tracked = subprocess.run(["git", "ls-files", "--", *(str(SINGER / name) for name in NOTICES)], cwd=ROOT,
                             capture_output=True, text=True, check=True).stdout.split()
    assert len(tracked) == 2, tracked
    attribution = (SINGER / "ATTRIBUTION.md").read_text()
    # The creator, the work and where it is, the licence and its address, and what was changed.
    for needed in ("digifishmusic", "Katy", "https://freesound.org/people/digifishmusic/packs/2576/",
                   "Creative Commons Attribution 4.0", "https://creativecommons.org/licenses/by/4.0/", "Changes for MeloSinger"):
        assert needed in attribution, needed
    assert len(set(re.findall(r"https://freesound\.org/people/digifishmusic/sounds/\d+/", attribution))) == 8
    licence = (SINGER / "licenses/CC-BY-4.0.txt").read_bytes()
    assert licence.startswith(b"Attribution 4.0 International")
    assert hashlib.sha256(licence).hexdigest() == LICENCE_SHA256, "the licence text is not the recorded one"


def test_the_notice_records_list_the_voice():
    for record in ("THIRD_PARTY_NOTICES.md", "PROVENANCE.md"):
        row = next((line for line in (ROOT / record).read_text().splitlines() if line.startswith("| MeloSinger")), None)
        assert row, f"{record} has no row for MeloSinger"
        for needed in ("digifishmusic", "Katy", "Creative Commons Attribution 4.0", "sdk/audio/melosinger", "assets/notices/melosinger",
                       "pitch-synchronous resynthesis", "5929af86329852f8e1d06e6f0643470a06c08c63"):
            assert needed in row, f"{record}: {needed}"
    assert "https://freesound.org/people/digifishmusic/packs/2576/" in (ROOT / "THIRD_PARTY_NOTICES.md").read_text()
