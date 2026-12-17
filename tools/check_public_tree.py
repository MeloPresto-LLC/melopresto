#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 MeloPresto LLC
# SPDX-License-Identifier: Apache-2.0
"""Check the staged Git tree, including files ignored by the working checkout."""
from pathlib import PurePosixPath
import re
import subprocess

# These Swift source directories are unrelated to the restricted root tree.
SWIFT = ("sdk/apple/realtime-export/Sources/", "sdk/examples/melopresto-jammer-kotlin/iosApp/Sources/")
DENIED = {"business", "plans", "2032_independent_analysis", "2032.app", "backup", "junk",
          "code, old", "private", "keys", "claude.md", "licenseref-melopresto-private.txt",
          "id_rsa", "id_ed25519", ".env", "local.properties", ".netrc", ".npmrc"}
KEY = re.compile(r"\.(?:key|pem|jks|keystore|p8|p12|pfx|mobileprovision)$", re.I)


def forbidden(name):
    path = PurePosixPath(name.lower())
    return (bool(DENIED.intersection(path.parts))
            or path.parts[0] == "sources"
            or ("Sources" in name.split("/") and not name.startswith(SWIFT))
            or any(part.startswith(".env.") for part in path.parts)
            or KEY.search(name))


def main():
    for record in subprocess.check_output(["git", "ls-files", "--stage", "-z"]).split(b"\0"):
        if not record:
            continue
        info, name = record.decode().split("\t", 1)
        if forbidden(name) or info.split()[0] not in {"100644", "100755"}:
            raise SystemExit(f"Unexpected public entry {name}")
    print("Public path and file mode checks passed")


if __name__ == "__main__":
    main()
