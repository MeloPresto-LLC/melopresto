# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Exercise the local Play handoff with isolated tools and no signing key."""

import os
from pathlib import Path
import subprocess
import tempfile
import unittest


SIGNER = (Path(__file__).resolve().parents[2] /
          "sdk/examples/melopresto-jammer-kotlin/tools/sign-aab.sh")


class PlayHandoffTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        tools = self.root / "bin"
        tools.mkdir()
        self.source = self.root / "unsigned.aab"
        self.source.touch()
        self.output = self.root / "signed.aab"
        fingerprint = self.root / "expected"
        fingerprint.write_text("SHA256: AA:BB\n")
        self.env = {
            "PATH": f"{tools}:/usr/bin:/bin",
            "JAVA_HOME": str(self.root),
            "ANDROID_HOME": str(self.root),
            "ANDROID_BUILD_TOOLS": str(tools),
            "MELOPRESTO_PLAY_UPLOAD_KEYSTORE": str(self.source),
            "MELOPRESTO_PLAY_UPLOAD_FINGERPRINT_FILE": str(fingerprint),
            "BUNDLETOOL_JAR": str(self.source),
        }

        def stub(name, body):
            path = tools / name
            path.write_text("#!/bin/bash\nset -eu\n" + body + "\n")
            path.chmod(0o755)

        stub("keytool", "exit 0")
        stub("openssl", 'echo "fingerprint=${CERT:-aabb}"')
        stub("jarsigner", """
            if [[ $1 == -verify ]]; then exit 0; fi
            [[ $5 == -storepass:env && $6 == MELOPRESTO_PLAY_STORE_PASSWORD ]]
            [[ $7 == -keypass:env && $8 == MELOPRESTO_PLAY_KEY_PASSWORD ]]
            [[ $9 == -signedjar ]]
            touch "${10}"
        """)
        stub("java", """
            case "$3" in
                validate) exit 0 ;;
                build-apks)
                    [[ $(cat <&3) == store-marker && $(cat <&4) == key-marker ]]
                    [[ "$*" == *--ks-pass=file:/dev/fd/3* && "$*" == *--key-pass=file:/dev/fd/4* ]]
                    [[ "$*" != *-marker* ]]
                    ;;
                extract-apks)
                    out=${6#--output-dir=}
                    if [[ $out == */universal-apks ]]; then
                        touch "$out/universal.apk"
                    else
                        touch "$out/base-master.apk" "$out/split.apk"
                    fi ;;
                *) exit 1 ;;
            esac
        """)
        stub("aapt2", """
            if [[ $2 == badging ]]; then
                echo "package: name='com.melopresto.jammer' versionCode='${VERSION:-3}'"
                echo "targetSdkVersion:'36'"
            else
                echo "uses-permission: name='android.permission.VIBRATE'"
                if [[ -z ${NO_NETWORK:-} ]]; then echo "uses-permission: name='android.permission.INTERNET'"; fi
                if [[ -n ${EXTRA:-} ]]; then echo "uses-permission: name='android.permission.ACCESS_NETWORK_STATE'"; fi
            fi
        """)
        stub("zipalign", '[[ "$1 $2 $3 $4" == "-c -P 16 4" ]]')
        stub("apksigner", '[[ $1 == verify && -f $3 ]]\n'
                          'if [[ $3 == */split.apk && -n ${BAD_SPLIT:-} ]]; then exit 1; fi')

    def invoke(self, *options, **settings):
        env = self.env.copy()
        if "--dry-run" not in options:
            env.update(MELOPRESTO_PLAY_STORE_PASSWORD="store-marker", MELOPRESTO_PLAY_KEY_PASSWORD="key-marker")
        result = subprocess.run([SIGNER, *options, self.source, self.output],
                                env={**env, **settings}, text=True, capture_output=True)
        self.assertNotIn("-marker", result.stdout + result.stderr)
        return result

    def test_dry_run_needs_no_credentials_or_output(self):
        self.assertEqual(self.invoke("--dry-run").returncode, 0)
        self.assertFalse(self.output.exists())

    def test_wrong_certificate_stops_before_signing(self):
        self.assertEqual(self.invoke(CERT="wrong").returncode, 70)
        self.assertFalse(self.output.exists())

    def test_handoff(self):
        result = self.invoke()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Score link permissions verified", result.stdout)
        self.assertEqual(self.invoke().returncode, 66)

    def test_missing_internet_rejected(self):
        result = self.invoke(NO_NETWORK="1")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("missing required permission android.permission.INTERNET", result.stderr)

    def test_unexpected_network_permission_rejected(self):
        result = self.invoke(EXTRA="1")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("unexpected permission android.permission.ACCESS_NETWORK_STATE", result.stderr)

    def test_alpha_version_rejected(self):
        self.assertIn("not greater than Alpha", self.invoke(VERSION="2").stderr)

    def test_bad_split_signature_rejected(self):
        self.assertNotEqual(self.invoke(BAD_SPLIT="1").returncode, 0)
