#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Write the Jammer Shujaa Mac entitlements that a provisioning profile grants.

macOS stops an app at start when it carries the age-range entitlement without a
profile for it, so a profile that does not fit is refused here, before signing.
"""
import argparse
import datetime
import fnmatch
from pathlib import Path
import plistlib
import subprocess

AGE_RANGE = 'com.apple.developer.declared-age-range'
APPLICATION = 'com.apple.application-identifier'
TEAM = 'com.apple.developer.team-identifier'
# What the bundled Java runtime needs under the hardened runtime.
RUNTIME = (
    'com.apple.security.cs.allow-jit',
    'com.apple.security.cs.allow-unsigned-executable-memory',
    'com.apple.security.cs.disable-library-validation',
)


def entitlements(profile, bundle_id, now):
    """The entitlements to sign with, or ValueError when the profile does not fit."""
    granted = profile.get('Entitlements', {})
    team = granted.get(TEAM)
    if granted.get(AGE_RANGE) is not True:
        raise ValueError('The provisioning profile does not grant the Declared Age Range capability')
    if not team or not fnmatch.fnmatchcase(f'{team}.{bundle_id}', granted.get(APPLICATION, '')):
        raise ValueError(f'The provisioning profile is not for {bundle_id}')
    if profile['ExpirationDate'] <= now:
        raise ValueError('The provisioning profile has expired')
    return {**dict.fromkeys(RUNTIME, True), AGE_RANGE: True, TEAM: team, APPLICATION: f'{team}.{bundle_id}'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile', type=Path, required=True)
    parser.add_argument('--bundle-id', required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    decoded = subprocess.run(['security', 'cms', '-D', '-i', str(args.profile)], check=True, capture_output=True).stdout
    now = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    try:
        result = entitlements(plistlib.loads(decoded), args.bundle_id, now)
    except ValueError as error:
        raise SystemExit(str(error))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(plistlib.dumps(result))


if __name__ == '__main__':
    main()
