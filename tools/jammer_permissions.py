# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Android permission policy shared by the CI report and local APK handoff."""

import re
import sys

REQUIRED = {"android.permission.INTERNET", "android.permission.VIBRATE"}
PRIVATE = {"com.melopresto.jammer.DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION"}


def check_permissions(names):
    permissions = set(names)
    errors = [f"missing required permission {name}" for name in sorted(REQUIRED - permissions)]
    errors += [f"unexpected permission {name}" for name in sorted(permissions - REQUIRED - PRIVATE)]
    return errors


def check_apk_permissions(dump):
    return check_permissions(re.findall(r"""^uses-permission[^:]*:\s+name=['"]?([\w.]+)""", dump, re.M))


if __name__ == "__main__":
    errors = check_apk_permissions(sys.stdin.read())
    for error in errors:
        print(error, file=sys.stderr)
    sys.exit(bool(errors))
