# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""The MeloPresto Synth end-to-end fixture scores hold what the Kernel says today.

`Libraries/melo/hosts/vst3/e2e/fixtures/*.mscz` are rendered through MeloPresto
Score only by a manual check, so nothing else notices when the Kernel's stored
staff state changes under them. This test needs no MeloPresto Score: for every
committed fixture it asks the Kernel (through melo-musescore-bridge, the way
MeloPresto Score does) for the staff the fixture's facts describe, and requires
the fixture's stored configuration, reference timeline and every note's
projection to equal the Kernel's answer, and the Kernel to accept the stored
pair through the requests MeloPresto Score makes when it loads a score.
"""

from __future__ import annotations

import json
import pathlib
import sys
import xml.etree.ElementTree as ET
import zipfile

import pytest

REPO = pathlib.Path(__file__).resolve().parents[2]
E2E = REPO / "Libraries" / "melo" / "hosts" / "vst3" / "e2e"
sys.path.insert(0, str(E2E))
import make_fixtures as fx  # noqa: E402


@pytest.fixture(scope="module")
def bridge():
    return fx.KernelBridge(cargo_flags=("--locked", "--offline"))


@pytest.fixture(scope="module")
def base(bridge):
    return fx.kernel_staff(bridge)


def read_score(name):
    with zipfile.ZipFile(E2E / "fixtures" / f"{name}.mscz") as package:
        return ET.fromstring(package.read(f"{name}.mscx"))


def test_every_fixture_is_generated():
    committed = sorted(p.stem for p in (E2E / "fixtures").glob("*.mscz"))
    assert committed == sorted(fx.FIXTURES)


@pytest.mark.parametrize("name", sorted(fx.FIXTURES))
def test_fixture_staff_state_is_the_kernels(bridge, base, name):
    score = read_score(name)
    expected = fx.fixture_staff(bridge, name, base)

    timelines = [t.text for t in score.iter("metaTag") if t.get("name") == fx.REFERENCE_TIMELINE_TAG]
    states = [s.text for s in score.iter("meloStateJson")]
    assert timelines == [expected["timeline"]], f"{name}: reference timeline is not the Kernel's"
    assert states == [expected["configuration"]], f"{name}: stored staff configuration is not the Kernel's"

    # The requests MeloPresto Score makes when it reads the score accept it.
    stored = json.loads(bridge.call("stored_staff_configuration", state=json.loads(states[0])))
    request = json.loads(bridge.call("staff_request", configurations=[{"at": fx.AT_START, "configuration": stored}],
                                     reference_timeline=json.loads(timelines[0]), at=fx.AT_START))
    assert bridge.call("validate", state=request) is True
    assert request == expected["request"]

    names = fx.fixture_notes(name)
    notes = list(score.iter("Note"))
    assert len(notes) == len(names), f"{name}: {len(notes)} notes written for {len(names)} in the fixture"
    for note_name, note in zip(names, notes):
        lattice = fx.NOTES[note_name]
        projection = expected["projections"][note_name]
        written = dict(nPer=int(note.findtext("meloNPer")), nGen=int(note.findtext("meloNGen")),
                       pitch=int(note.findtext("pitch")), tpc=int(note.findtext("tpc")),
                       tuning=float(note.findtext("tuning") or 0.0))
        assert written == dict(nPer=lattice["nPer"], nGen=lattice["nGen"], pitch=projection["midi_key"],
                               tpc=fx.tpc(projection), tuning=projection["cents_offset"]), f"{name}: {note_name}"
