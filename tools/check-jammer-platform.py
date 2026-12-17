#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Check Jammer platform release invariants and produce a plain report."""

from __future__ import annotations

import argparse
import hashlib
import plistlib
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

from jammer_permissions import check_permissions, check_apk_permissions


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--android-artifact", type=Path)
    parser.add_argument("--ios", action="store_true")
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    report: list[str] = []
    failures: list[str] = []

    app = root / "sdk/examples/melopresto-jammer-kotlin/app"
    gradle = app / "build.gradle.kts"
    gradle_text = gradle.read_text() if gradle.is_file() else ""
    if not re.search(r"targetSdk\s*=\s*36\b", gradle_text):
        failures.append("no targetSdk = 36 declaration found")
    else:
        report.append("ANDROID targetSdk=36: PASS")
    if not re.search(r"compileSdk\s*=\s*36\b", gradle_text):
        failures.append("no compileSdk = 36 declaration found")
    else:
        report.append("ANDROID compileSdk=36: PASS")

    if re.findall(r'buildConfigField\("boolean", "SCORE_PAIRING_ENABLED", "(.*?)"\)', gradle_text) != ["true"]:
        failures.append("SCORE_PAIRING_ENABLED must be true across all variants")

    permissions = set()
    for variant in ("androidMain", "release"):
        manifest = app / f"src/{variant}/AndroidManifest.xml"
        if variant == "release" and not manifest.exists():
            continue
        try:
            for node in ET.parse(manifest).getroot():
                if not node.tag.startswith("uses-permission"):
                    continue
                name = node.get("{http://schemas.android.com/apk/res/android}name", "")
                action = node.get("{http://schemas.android.com/tools}node")
                if action == "remove":
                    permissions.discard(name)
                elif action == "removeAll":
                    permissions.clear()
                else:
                    permissions.add(name)
        except (OSError, ET.ParseError) as error:
            failures.append(f"cannot read {manifest}: {error}")
    report.append("ANDROID manifest permissions: " + ", ".join(sorted(permissions)))
    failures.extend(check_permissions(permissions))

    if args.android_artifact:
        artifact = args.android_artifact.resolve()
        if not artifact.is_file():
            failures.append(f"missing Android artifact: {artifact}")
        else:
            report.append(f"ANDROID artifact SHA-256: {hashlib.sha256(artifact.read_bytes()).hexdigest()}  {artifact.name}")
            sdk_root = Path(__import__("os").environ.get("ANDROID_HOME", ""))
            zipaligns = sorted(sdk_root.glob("build-tools/*/zipalign")) if sdk_root else []
            zipalign = zipaligns[-1] if zipaligns else shutil.which("zipalign")
            if not zipalign:
                failures.append("zipalign is required when an Android artifact is supplied")
            else:
                aligned = subprocess.run([str(zipalign), "-c", "-P", "16", "-v", "4", str(artifact)], text=True, capture_output=True)
                if aligned.returncode:
                    failures.append("zipalign -P 16 check failed")
                else:
                    report.append("ANDROID zipalign -P 16: PASS")
            readelf = shutil.which("readelf") or shutil.which("llvm-readelf")
            if not readelf:
                failures.append("readelf or llvm-readelf is required for native alignment")
            else:
                with tempfile.TemporaryDirectory() as directory:
                    with zipfile.ZipFile(artifact) as archive:
                        native_names = [name for name in archive.namelist() if name.endswith(".so")]
                        aligned_count = 0
                        for name in native_names:
                            native = Path(directory) / Path(name).name
                            native.write_bytes(archive.read(name))
                            result = subprocess.run([readelf, "-W", "-l", str(native)], text=True, capture_output=True)
                            load_lines = [line for line in result.stdout.splitlines() if re.search(r"\bLOAD\b", line)]
                            # Wide output keeps alignment in the final column of each LOAD line.
                            if result.returncode or not load_lines or any(
                                not re.fullmatch(r"0x0*(?:4000|8000|10000)|2\*\*1[456]", line.split()[-1])
                                for line in load_lines
                            ):
                                failures.append(f"native library is not 16 KiB aligned: {name}")
                            else:
                                aligned_count += 1
                    if aligned_count == len(native_names):
                        report.append(f"ANDROID native readelf alignment: PASS ({aligned_count} libraries)")

            aapt2s = sorted(sdk_root.glob("build-tools/*/aapt2")) if sdk_root else []
            aapt2 = aapt2s[-1] if aapt2s else shutil.which("aapt2")
            if not aapt2:
                failures.append("aapt2 is required for the AAB/APK permission report")
            else:
                permissions_result = subprocess.run([str(aapt2), "dump", "permissions", str(artifact)], text=True, capture_output=True)
                if permissions_result.returncode:
                    failures.append("aapt2 permission report failed")
                else:
                    failures.extend(check_apk_permissions(permissions_result.stdout))
                    report.extend("ANDROID aapt2: " + line for line in permissions_result.stdout.splitlines() if "uses-permission" in line)

    if args.ios:
        info = root / "sdk/examples/melopresto-jammer-kotlin/iosApp/Info.plist"
        privacy = root / "sdk/examples/melopresto-jammer-kotlin/iosApp/PrivacyInfo.xcprivacy"
        info_ok = True
        try:
            info_data = plistlib.loads(info.read_bytes())
            for key in ("CFBundleIdentifier", "CFBundleShortVersionString", "CFBundleVersion", "NSMotionUsageDescription", "LSRequiresIPhoneOS"):
                if key not in info_data:
                    failures.append(f"iOS Info.plist missing {key}")
                    info_ok = False
            if info_data.get("NSBonjourServices") != ["_melopresto-score._tcp"]:
                failures.append("iOS NSBonjourServices must declare only the Score service")
                info_ok = False
            if not info_data.get("NSLocalNetworkUsageDescription", "").strip():
                failures.append("iOS Info.plist needs NSLocalNetworkUsageDescription")
                info_ok = False
            if info_ok:
                report.append("IOS Info.plist required keys: PASS (static/local check)")
        except (OSError, plistlib.InvalidFileException) as error:
            failures.append(f"cannot parse iOS Info.plist: {error}")
            info_ok = False
        privacy_ok = True
        try:
            privacy_data = plistlib.loads(privacy.read_bytes())
            for key in ("NSPrivacyTracking", "NSPrivacyCollectedDataTypes", "NSPrivacyAccessedAPITypes"):
                if key not in privacy_data:
                    failures.append(f"iOS privacy manifest missing {key}")
                    privacy_ok = False
            if privacy_ok:
                report.append("IOS PrivacyInfo.xcprivacy required keys: PASS (static/local check)")
        except (OSError, plistlib.InvalidFileException) as error:
            failures.append(f"cannot parse iOS privacy manifest: {error}")

    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text("\n".join(report + [f"FAILURE: {failure}" for failure in failures]) + "\n")
    for line in report:
        print(line)
    for failure in failures:
        print(f"ERROR: {failure}", file=sys.stderr)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
