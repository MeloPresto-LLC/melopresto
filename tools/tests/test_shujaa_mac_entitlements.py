# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
import datetime
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from write_shujaa_mac_entitlements import AGE_RANGE, APPLICATION, RUNTIME, TEAM, entitlements

NOW = datetime.datetime(2026, 12, 23)
BUNDLE = 'org.example.game'


def profile(application=f'TEAM123456.{BUNDLE}', days=30, **granted):
    return {
        'ExpirationDate': NOW + datetime.timedelta(days=days),
        'Entitlements': {APPLICATION: application, TEAM: 'TEAM123456', AGE_RANGE: True, **granted},
    }


@pytest.mark.parametrize('application', [f'TEAM123456.{BUNDLE}', 'TEAM123456.*'])
def test_a_fitting_profile_gives_the_age_range_and_the_runtime_entitlements(application):
    result = entitlements(profile(application), BUNDLE, NOW)
    assert result[AGE_RANGE] is True
    assert result[APPLICATION] == f'TEAM123456.{BUNDLE}'
    assert all(result[key] is True for key in RUNTIME)


@pytest.mark.parametrize('unfit, reason', [
    (profile(**{AGE_RANGE: False}), 'Declared Age Range'),
    (profile('TEAM123456.org.example.other'), 'is not for'),
    (profile(days=-1), 'expired'),
])
def test_an_unfit_profile_is_refused(unfit, reason):
    with pytest.raises(ValueError, match=reason):
        entitlements(unfit, BUNDLE, NOW)
