# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""MeloPresto Simulator sends MeloPresto Jammer's debug bridge only what the bridge takes.

The Simulator's instrument panel can be tethered to a debug build of MeloPresto
Jammer (protocol `melo.jammer.debug.param_bridge.v1`). MeloPresto Jammer makes
no synthesizer's sound itself, so its bridge takes the stated tuning, the
stated arousal and the motion-axis switches, and nothing of an instrument or a
sound. This test runs the page's own bridge client (the class
`JammerDebugBridgeClient`, taken from the page's text) under Node with a
socket that records, hands it every edit the panel can make, and holds what
it sends to what the phone's side accepts, read from the phone's own sources.
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PANEL = ROOT / "sdk/web/ui/MeloPresto_InstrumentPanel.html"
BUILT = ROOT / "sdk/web/melo-sim/dist/MeloPresto_Simulator.html"
ENGINE = ROOT / "sdk/examples/melopresto-jammer-kotlin/engine/src/jammer_audio.rs"
SERVER = ROOT / "sdk/examples/melopresto-jammer-kotlin/app/src/androidDebug/kotlin/org/melopresto/jammer/MeloSimBridgeServer.kt"

NODE = shutil.which("node")
needs_node = pytest.mark.skipif(NODE is None, reason="Node is not installed; the page's script cannot be run")


def rust_list(name):
    """The strings of one `const NAME: [&str; N] = [...]` of the engine."""
    text = ENGINE.read_text()
    body = re.search(rf"const {name}: \[&str; \w+\] = \[(.*?)\];", text, re.S)
    assert body, f"the engine has no list {name}"
    return re.findall(r'"([^"]+)"', body.group(1))


def bridge_takes():
    """What the phone's side accepts: message types, and the ids of each kind of parameter."""
    types = set(re.findall(r'^\s+"([a-z_0-9]+)" ->', SERVER.read_text(), re.M))
    return {"types": types, "f32": set(rust_list("LIVE_PARAM")), "bool": set(rust_list("BOOL_PARAM_IDS")), "snapshot": "tuning.snapshot"}


def client_class(path):
    text = path.read_text()
    start = text.index("class JammerDebugBridgeClient {")
    return text[start:text.index("\nclass MeloInstrumentPanel {", start)]


def panel_bindings():
    """Every live binding of the panel: the id it is sent under and its type."""
    return [(match.group(1), match.group(2)) for match in re.finditer(r'\{ id: "([^"]+)", method: "\w+", type: "(\w+)" \}', PANEL.read_text())]


def panel_inputs(kind):
    """The ids of the panel's inputs wired to the bridge by a `data-melopresto-jammer-<kind>` attribute."""
    return re.findall(rf'data-melopresto-jammer-{kind}="([^"]+)"', PANEL.read_text())


DRIVER = r"""
const sent = [];
class FakeSocket { constructor() { this.readyState = 1; } send(text) { sent.push(JSON.parse(text)); } close() {} }
globalThis.WebSocket = { OPEN: 1, CLOSED: 3, CLOSING: 2 };
function jipErrorText(err) { return String(err && err.message ? err.message : err); }
%CLASS%
const client = new JammerDebugBridgeClient({ _applyingSnapshot: false });
client.socket = new FakeSocket();
const edits = JSON.parse(require("fs").readFileSync(0, "utf8"));
const tuning = { temperament: "syntonic", generator_cents: 696.6, period_cents: 1200, reference_tone: 293.66, prime_limit: 2, tone_diamond: { x: 10, y: 20 } };
// A preset chosen on the panel.
if (typeof client.sendInstrument === "function") client.sendInstrument("Zen");
// Every live control of the panel, by its binding.
for (const [id, type] of edits.bindings) {
  const value = type === "string_enum" ? "CELLO" : type === "composite" ? tuning : 0.5;
  client.sendLiveParam({ binding: { id, type }, value, tuning });
}
// Every switch and every slider wired to the bridge by an attribute.
for (const id of edits.bools) client.sendBoolParam(id, true);
for (const id of edits.f32s) client.sendF32Param(id, 0.25);
// And ids no control has.
client.sendBoolParam("motion.axis.other.active", true);
client.sendF32Param("global.volume", 0.5);
process.stdout.write(JSON.stringify(sent));
"""


def sent_by(path):
    edits = {"bindings": panel_bindings(), "bools": panel_inputs("bool"), "f32s": panel_inputs("f32")}
    assert len(edits["bindings"]) > 30 and edits["bools"] and edits["f32s"], "the panel's controls were read"
    assert ("tuning.snapshot", "composite") in edits["bindings"] and ("tuning.tone_diamond", "point") in edits["bindings"]
    script = DRIVER.replace("%CLASS%", client_class(path))
    done = subprocess.run([NODE, "-e", script], input=json.dumps(edits), capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    return json.loads(done.stdout)


def test_what_the_phones_bridge_takes_is_read_from_its_own_sources():
    takes = bridge_takes()
    assert {"set_param_f32", "set_param_bool", "set_tuning_snapshot", "lesson_click", "latency_tap"} <= takes["types"]
    # The bridge takes nothing of an instrument or a sound.
    assert not takes["types"] & {"set_instrument", "set_body_model", "set_param_string"}
    assert takes["f32"] == {"tuning.generator_cents", "tuning.period_cents", "tuning.reference_tone", "tuning.prime_limit",
                            "tuning.tone_diamond.x", "tuning.tone_diamond.y", "expression_axis.arousal"}
    assert takes["bool"] == {"motion.axis.arousal.active", "motion.axis.vibrato.active", "motion.axis.tremolo.active"}


@needs_node
@pytest.mark.parametrize("page", [PANEL, BUILT], ids=["the panel's source", "the built Simulator page"])
def test_the_page_sends_the_phone_only_what_its_bridge_takes(page):
    takes = bridge_takes()
    refused = []
    for message in sent_by(page):
        assert message["protocol"] == "melo.jammer.debug.param_bridge.v1" and message["seq"] > 0
        kind, ident = message["type"], message.get("id")
        if kind not in takes["types"]:
            refused.append(f"{kind}: the bridge has no such message")
        elif kind == "set_param_f32" and ident not in takes["f32"]:
            refused.append(f"set_param_f32 {ident}: the bridge takes no such number")
        elif kind == "set_param_bool" and ident not in takes["bool"]:
            refused.append(f"set_param_bool {ident}: the bridge takes no such switch")
        elif kind == "set_tuning_snapshot" and ident != takes["snapshot"]:
            refused.append(f"set_tuning_snapshot {ident}")
    assert not refused, "the page sends the phone what its bridge refuses:\n  " + "\n  ".join(sorted(set(refused)))


@needs_node
@pytest.mark.parametrize("page", [PANEL, BUILT], ids=["the panel's source", "the built Simulator page"])
def test_the_page_still_sends_the_tuning_the_arousal_and_the_motion_switches(page):
    sent = sent_by(page)
    numbers = {message["id"] for message in sent if message["type"] == "set_param_f32"}
    assert numbers == bridge_takes()["f32"], "every number the bridge takes, and no other"
    switches = {message["id"] for message in sent if message["type"] == "set_param_bool"}
    assert switches == bridge_takes()["bool"]
    snapshots = [message for message in sent if message["type"] == "set_tuning_snapshot"]
    # The whole tuning, and the Tone Diamond's point, which travels inside the whole tuning.
    assert len(snapshots) == 2 and all(message["id"] == "tuning.snapshot" and message["value"]["tone_diamond"] == {"x": 10, "y": 20} for message in snapshots)
    assert {message["type"] for message in sent} == {"set_param_f32", "set_param_bool", "set_tuning_snapshot"}


def test_the_built_page_holds_the_panels_bridge_client_as_it_is():
    assert client_class(BUILT) == client_class(PANEL), "rebuild the page: python3 sdk/web/melo-sound/build_prototype.py"


def test_the_switches_are_read_from_the_attribute_the_page_gives_them():
    for page in (PANEL, BUILT):
        text = page.read_text()
        assert 'data-melopresto-jammer-bool="motion.axis.arousal.active"' in text
        # `data-melopresto-jammer-bool` is `dataset.meloprestoJammerBool` in the page's script.
        assert "dataset.meloprestoJammerBool" in text and "dataset.jammerBool" not in text, page.name


def test_the_sliders_are_read_from_the_attribute_the_page_gives_them():
    """The arousal sliders and the Blue Axis slider carry `data-melopresto-jammer-f32`, which the page's script
    reads as `dataset.meloprestoJammerF32`. Read under another name the sliders drive nothing: neither the
    browser's own synthesizer nor the bridge."""
    for page in (PANEL, BUILT):
        text = page.read_text()
        assert 'data-melopresto-jammer-f32="expression_axis.arousal"' in text and 'data-melopresto-jammer-f32="blue.axis"' in text
        assert "dataset.jammerF32" not in text, f"{page.name} reads the sliders' ids under a name the attribute does not give"
        assert text.count("dataset.meloprestoJammerF32") == 4, page.name


def test_the_page_says_what_it_sends_the_phone():
    for page in (PANEL, BUILT):
        text = page.read_text()
        assert "mirror instrument and live-parameter edits" not in text, page.name
        assert "MeloPresto™ Jammer makes no synthesizer's sound itself" in text, page.name
