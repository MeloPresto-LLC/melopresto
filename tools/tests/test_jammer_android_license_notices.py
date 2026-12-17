# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Keep Android licensing, upstream JNA terms, and package checks together."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APP = ROOT / "sdk/examples/melopresto-jammer-kotlin"
FILES = ("NOTICE.md", "Apache-2.0.txt", "JNA-LICENSE.txt")


def test_android_notice_sources_retain_the_app_and_dependency_terms():
    notices = APP / "notices/android"
    assert all((notices / name).is_file() for name in FILES)
    assert (notices / "Apache-2.0.txt").read_bytes() == (
        ROOT / "LICENSES/Apache-2.0.txt"
    ).read_bytes()
    assert "Apache-2.0 OR LGPL-2.1-or-later" in (notices / "JNA-LICENSE.txt").read_text()
    notice = (notices / "NOTICE.md").read_text()
    for item in ("AndroidX", "JNA", "Apache-2.0", "AAP", "cmidi2", "MeloSinger"):
        assert item in notice


def test_android_build_copies_and_checks_the_notices():
    gradle = (APP / "app/build.gradle.kts").read_text()
    assert "val androidLicenseNotices = listOf(" + ", ".join(f'"{f}"' for f in FILES) + ")" in gradle
    assert 'from(layout.projectDirectory.dir("../notices/android"))' in gradle
    assert 'into(layout.buildDirectory.dir("generated/notices/notices/android"))' in gradle
    assert "dependsOn(copyAndroidLicenseNotices)" in gradle
    assert '"assets/notices/android/$notice" !in entries' in gradle
    assert 'androidLicenseNotices.map { "base/assets/notices/android/$it" }.filter { it !in entries }' in gradle
