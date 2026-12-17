#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
import json
import os
import plistlib
import subprocess
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[2]


def run(script, *args):
    return subprocess.run(["python3", str(ROOT / "tools" / script), *map(str, args)], text=True, capture_output=True)


class CiGateTests(unittest.TestCase):
    def test_real_license_and_platform_checks_pass(self):
        self.assertEqual(run("check-jammer-license-notices.py").returncode, 0)
        self.assertEqual(run("check-jammer-no-gpl.py").returncode, 0)
        self.assertEqual(run("check-jammer-platform.py", "--ios").returncode, 0)

    def test_no_gpl_rejects_forbidden_fixture(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "Libraries/melo").mkdir(parents=True)
            (root / "sdk/app").mkdir(parents=True)
            (root / "Libraries/melo/Cargo.lock").write_text("# fixture\n")
            (root / "sdk/app/build.gradle.kts").write_text('implementation("com.example:bad:1.0")\n')
            (root / "tools").mkdir()
            (root / "tools/jammer-gradle-license-allowlist.json").write_text(json.dumps({"coordinates": {}, "aliases": {}}))
            metadata = root / "metadata.json"
            metadata.write_text(json.dumps({"packages": [{"name": "bad", "license": "GPL-3.0-only"}]}))
            binary = root / "bad.so"
            binary.write_bytes(b"GNU General Public License")
            result = run("check-jammer-no-gpl.py", "--root", root, "--metadata-json", metadata, "--binary", binary)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("GPL", result.stderr)

    def test_no_gpl_rejects_dual_expression_that_contains_gpl(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "Libraries/melo").mkdir(parents=True)
            (root / "sdk/app").mkdir(parents=True)
            (root / "Libraries/melo/Cargo.lock").write_text("# fixture\n")
            (root / "sdk/app/build.gradle.kts").write_text("\n")
            (root / "tools").mkdir()
            (root / "tools/jammer-gradle-license-allowlist.json").write_text(json.dumps({"coordinates": {}, "aliases": {}}))
            metadata = root / "metadata.json"
            metadata.write_text(json.dumps({"packages": [{"name": "bad", "license": "GPL-3.0-only OR LGPL-2.1-only"}]}))
            result = run("check-jammer-no-gpl.py", "--root", root, "--metadata-json", metadata)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("forbidden licence expression", result.stderr)
            metadata.write_text(json.dumps({"packages": [{"name": "bad", "license": "MIT AND GPL-3.0-only"}]}))
            result = run("check-jammer-no-gpl.py", "--root", root, "--metadata-json", metadata)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("forbidden licence expression", result.stderr)

    def test_platform_rejects_wrong_target_fixture(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "sdk/app").mkdir(parents=True)
            (root / "sdk/app/build.gradle.kts").write_text("android { compileSdk = 36; targetSdk = 36 }")
            app = root / "sdk/examples/melopresto-jammer-kotlin/app"
            app.mkdir(parents=True)
            (app / "build.gradle.kts").write_text("android { compileSdk = 35; defaultConfig { targetSdk = 35 } }\n")
            (app / "src/androidMain").mkdir(parents=True)
            (app / "src/androidMain/AndroidManifest.xml").write_text("<manifest />\n")
            result = run("check-jammer-platform.py", "--root", root)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("targetSdk", result.stderr)

    def test_store_requires_score_permissions(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            project = root / "sdk/examples/melopresto-jammer-kotlin"
            for name in ("app/build.gradle.kts", "app/src/androidMain/AndroidManifest.xml",
                         "iosApp/Info.plist", "iosApp/PrivacyInfo.xcprivacy"):
                target = project / name
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes((ROOT / target.relative_to(root)).read_bytes())
            release = project / "app/src/release/AndroidManifest.xml"
            release.parent.mkdir()
            release.write_text(
                '<manifest xmlns:android="http://schemas.android.com/apk/res/android" '
                'xmlns:tools="http://schemas.android.com/tools">'
                '<uses-permission android:name="android.permission.INTERNET" tools:node="remove"/>'
                '<uses-permission android:name="android.permission.ACCESS_WIFI_STATE"/></manifest>'
            )
            info = project / "iosApp/Info.plist"
            data = plistlib.loads(info.read_bytes())
            data.pop("NSLocalNetworkUsageDescription")
            data["NSBonjourServices"] = ["_other._tcp"]
            info.write_bytes(plistlib.dumps(data))
            result = run("check-jammer-platform.py", "--root", root, "--ios")
            self.assertNotEqual(result.returncode, 0)
            for problem in ("missing required permission android.permission.INTERNET",
                            "unexpected permission android.permission.ACCESS_WIFI_STATE",
                            "NSBonjourServices", "NSLocalNetworkUsageDescription"):
                self.assertIn(problem, result.stderr)

    def test_platform_artifact_alignment_and_permission_report(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            app = root / "sdk/examples/melopresto-jammer-kotlin/app"
            app.mkdir(parents=True)
            (app / "build.gradle.kts").write_text(
                (ROOT / app.relative_to(root) / "build.gradle.kts").read_text()
            )
            manifest = app / "src/androidMain/AndroidManifest.xml"
            manifest.parent.mkdir(parents=True)
            manifest.write_text(
                (ROOT / manifest.relative_to(root)).read_text()
            )
            artifact = root / "candidate.apk"
            with ZipFile(artifact, "w") as archive:
                archive.writestr("lib/arm64-v8a/libmelo.so", b"fixture")
            # Keep the synthetic APK and its build tools in the same fixture.
            # The checker prefers ANDROID_HOME/build-tools over PATH on CI.
            sdk = root / "android-sdk"
            tools = sdk / "build-tools/36.1.0"
            tools.mkdir(parents=True)
            (tools / "zipalign").write_text(
                '#!/bin/sh\n[ "$*" = "-c -P 16 -v 4 $6" ] && [ -f "$6" ]\n'
            )
            (tools / "readelf").write_text(
                "#!/bin/sh\nprintf '%s\\n' '  LOAD 0x000000 0x000000 0x000000 0x000000 0x000000 R E 0x4000'\n"
            )
            (tools / "aapt2").write_text(
                '#!/bin/sh\n[ "$1 $2" = "dump permissions" ] && [ -f "$3" ] || exit 1\n'
                "printf '%s\\n' 'uses-permission: name=android.permission.INTERNET' 'uses-permission: name=android.permission.VIBRATE'\n"
            )
            for tool in tools.iterdir():
                tool.chmod(0o755)
            report = root / "report.txt"
            environment = {**os.environ, "ANDROID_HOME": str(sdk), "PATH": f"{tools}:{os.environ['PATH']}"}
            command = [
                "python3",
                str(ROOT / "tools/check-jammer-platform.py"),
                "--root",
                root,
                "--android-artifact",
                artifact,
                "--report",
                report,
            ]
            result = subprocess.run(command, text=True, capture_output=True, env=environment)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("zipalign -P 16: PASS", report.read_text())
            self.assertIn("ANDROID aapt2: uses-permission: name=android.permission.INTERNET", report.read_text())

            for tool, message in [
                ("zipalign", "zipalign -P 16 check failed"),
                ("aapt2", "aapt2 permission report failed"),
                ("readelf", "native library is not 16 KiB aligned"),
            ]:
                with self.subTest(tool=tool):
                    executable = tools / tool
                    original = executable.read_text()
                    executable.write_text("#!/bin/sh\nexit 1\n")
                    result = subprocess.run(command, text=True, capture_output=True, env=environment)
                    executable.write_text(original)
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(message, result.stderr)
                    if tool == "readelf":
                        self.assertNotIn("alignment: PASS", report.read_text())


if __name__ == "__main__":
    unittest.main()
