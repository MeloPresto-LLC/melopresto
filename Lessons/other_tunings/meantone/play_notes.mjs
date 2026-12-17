// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
//
// Plays a timed list of notes on the Kernel's sound component, as a player plays them, and writes the sound.
//
// The sound component is the Kernel's ModalEngine through melo-api, in the browser SDK's WebAssembly build
// (sdk/web/melo-sound/wasm/, generated from Libraries/melo/crates/melo-wasm), loaded here in Node. The sound library is
// read from Sounds/library unchanged, as tools/jammer_lessons_export reads it. This file computes nothing musical: the
// Reference Pitch's frequency comes from the Kernel's staff state (melo_staff_state_v1_staff_metrics_json), each note's
// 2032 note number from dtf0_note_for_period_generator, and each note's frequency from ModalEngine::note_frequency.
//
// Standard input: {"sound", "reference_pitch": {"step","alter","octave"}, "generator_cents", "velocity",
// "notes": [{"nPer","nGen","on","off"}, ...] (seconds), "tail_seconds"} and, optionally, "heard_onsets": true and
// "against": a WAV file, and "level_db": [[seconds, decibels], ...].
// Argument: the WAV file to write (48 kHz, stereo, 32-bit float).
// Standard output: {"reference_hz", "generator_cents", "seconds", "hertz": [frequency of each note, in order],
// "heard_onsets": [seconds, in order] or null}.
//
// Usage: node Lessons/other_tunings/meantone/play_notes.mjs <out.wav> < request.json

import fs from "node:fs";
import path from "node:path";
import vm from "node:vm";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..", "..", "..");
const WASM = path.join(ROOT, "sdk", "web", "melo-sound", "wasm");
const LIBRARY = path.join(ROOT, "Sounds", "library");
const RATE = 48000;

function kernel() {
  vm.runInThisContext(fs.readFileSync(path.join(WASM, "melo_wasm.js"), "utf8") + "\n;globalThis.wasm_bindgen = wasm_bindgen;");
  const bindings = globalThis.wasm_bindgen;
  bindings.initSync({ module: fs.readFileSync(path.join(WASM, "melo_wasm_bg.wasm")) });
  return bindings;
}

// The library in the form the engine reads: every file's whole text, sorted by file name (as the exporter does).
function libraryText() {
  const texts = (directory, suffix) => fs.readdirSync(path.join(LIBRARY, directory)).filter((name) => name.endsWith(suffix)).sort()
    .map((name) => ({ file_name: name, text: fs.readFileSync(path.join(LIBRARY, directory, name), "utf8") }));
  return JSON.stringify({
    temperaments: texts("temperaments", ".temperament.json").map((f) => f.text),
    bodies: texts("bodies", ".body.json").map((f) => f.text),
    sounds: texts("sounds", ".melosound"),
  });
}

const out = process.argv[2];
if (!out) throw new Error("give the WAV file to write");
const ask = JSON.parse(fs.readFileSync(0, "utf8"));
const melo = kernel();

// The Reference Pitch's frequency, as the Kernel resolves a staff whose Re0 sounds the given pitch in this tuning.
const configuration = JSON.parse(melo.melo_staff_default_configuration_v3_json());
configuration.generator_cents = ask.generator_cents;
const at = { numerator: 0, denominator: 1 };
const timeline = { schema: "melostaff-reference-v1", initial: ask.reference_pitch, events: [] };
const request = melo.melo_staff_request_v3_json(JSON.stringify([{ at, configuration }]), JSON.stringify(timeline), JSON.stringify(at));
const metrics = JSON.parse(melo.melo_staff_state_v1_staff_metrics_json(request));

const library = libraryText();
function component() {
  const engine = new melo.WasmModalEngine(library);
  engine.set_sample_rate(RATE);
  engine.set_instrument(ask.sound);
  engine.set_tuning_generator_cents(metrics.generator_cents);
  engine.set_tuning_reference_tone(metrics.reference_frequency_hz);
  return engine;
}

const probe = component();
const notes = ask.notes.map((n) => {
  const number = melo.dtf0_note_for_period_generator(n.nPer, n.nGen);
  if (number === undefined) throw new Error(`the sound component has no note at nPer ${n.nPer}, nGen ${n.nGen}`);
  return { ...n, number, hz: probe.note_frequency(n.nPer, n.nGen) };
});

// The player's loudness over time, [[seconds, decibels], ...] from the sound's own level, as the exporter's --held-notes
// reads it: the component's master gain follows it, block by block (none: the sound's own level throughout).
const level = ask.level_db || [];
if (level.length === 1 || level.some((p, i) => i > 0 && !(p[0] > level[i - 1][0]))) throw new Error("the level's times should rise");
const levelAt = (seconds) => {
  const next = Math.min(Math.max(level.findIndex((p) => p[0] > seconds), 1), level.length - 1);
  const [a, b] = [level[next - 1], level[next]];
  return a[1] + (b[1] - a[1]) * Math.min(Math.max((seconds - a[0]) / (b[0] - a[0]), 0), 1);
};

// The notes played on a fresh sound component up to `frames`: each note-on and note-off at its own sample; at one
// sample, note-offs come first, so that a note struck again starts anew. `leftOut` is a note not played.
function play(frames, leftOut = null) {
  const engine = component();
  const events = notes.filter((n) => n !== leftOut).flatMap((n) => [{ at: Math.round(n.on * RATE), on: true, n }, { at: Math.round(n.off * RATE), on: false, n }])
    .sort((a, b) => a.at - b.at || (a.on === b.on ? 0 : a.on ? 1 : -1));
  const left = new Float32Array(frames), right = new Float32Array(frames);
  let done = 0, lastGain = null;
  const renderTo = (frame) => {
    frame = Math.min(frame, frames);
    while (done < frame) {
      const next = Math.min(frame, done + 128);
      if (level.length) {
        const gain = 10 ** (levelAt(done / RATE) / 20);
        if (gain !== lastGain) { engine.set_master(gain); lastGain = gain; }
      }
      engine.render_stereo_into(left.subarray(done, next), right.subarray(done, next));
      done = next;
    }
  };
  for (const event of events) {
    renderTo(event.at);
    if (event.at >= frames) break;
    if (event.on) engine.note_on_2032(event.n.number, ask.velocity);
    else engine.note_off_2032(event.n.number);
  }
  renderTo(frames);
  engine.free();
  return { left, right };
}

const end = Math.max(...notes.map((n) => n.off)) + ask.tail_seconds;
const total = Math.round(end * RATE);
const { left, right } = play(total);

// With "heard_onsets": each note's onset as the sound shows it: the first sample at which the sound differs from the
// same notes played without that note. Before a note starts, leaving it out can change nothing. With "against" (a WAV
// file this program wrote), the sound compared is that file's, not this playing's.
let heard = null;
if (ask.heard_onsets) {
  let heardLeft = left, heardRight = right;
  if (ask.against) {
    const data = fs.readFileSync(ask.against);
    const frames = new Float32Array(data.buffer.slice(data.byteOffset + 44, data.byteOffset + data.length));
    heardLeft = frames.filter((_, i) => i % 2 === 0);
    heardRight = frames.filter((_, i) => i % 2 === 1);
  }
  heard = notes.map((n) => {
    const reach = Math.round((n.on + 0.25) * RATE);
    const without = play(reach, n);
    for (let i = 0; i < reach; i++) {
      if (without.left[i] !== heardLeft[i] || without.right[i] !== heardRight[i]) return i / RATE;
    }
    return null;
  });
}

const header = Buffer.alloc(44);
header.write("RIFF", 0); header.writeUInt32LE(36 + total * 8, 4); header.write("WAVEfmt ", 8);
header.writeUInt32LE(16, 16); header.writeUInt16LE(3, 20); header.writeUInt16LE(2, 22); header.writeUInt32LE(RATE, 24);
header.writeUInt32LE(RATE * 8, 28); header.writeUInt16LE(8, 32); header.writeUInt16LE(32, 34); header.write("data", 36); header.writeUInt32LE(total * 8, 40);
const frames = new Float32Array(total * 2);
for (let i = 0; i < total; i++) { frames[2 * i] = left[i]; frames[2 * i + 1] = right[i]; }
fs.writeFileSync(out, Buffer.concat([header, Buffer.from(frames.buffer)]));
process.stdout.write(JSON.stringify({ reference_hz: metrics.reference_frequency_hz, generator_cents: metrics.generator_cents, seconds: end, hertz: notes.map((n) => n.hz), heard_onsets: heard }) + "\n");
