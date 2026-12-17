// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
// The narrated play-through of a page of the introduction, in Google Chrome (which decodes the pages' MP3 and video).
// The page writes, in `<probe>.log`, each step's start ({what: "step", say}), each sentence said within a step
// ({what: "bar", say}), and each sound's start and end ({what: "start"|"end", name, how}); `<probe>.signature()` is a
// string that changes whenever the picture or the words change, `<probe>.sounding()` lists the sounds playing, and
// `<probe>.state().playing` is true while Play runs. This module presses Play, lets the page run to its end, and checks:
//   - the sound starts within 1 s of Play;
//   - every narrated step's sentence starts within 0.3 s of the step, and plays to its end before the next step;
//   - no two sounds overlap, except the pairs the page allows;
//   - no more than 1.5 s of stillness and silence anywhere;
//   - no page error.
// It returns the failures and the steps' start times, and, for checks of a page's own, the page's log, the samples and
// the time Play was pressed (t0, on the page's clock).
const { chromium } = require("playwright");

// `frame`: in a series page that hosts the page in a frame of that name, play the hosted page (introduction_narration/hosted.js).
async function playThrough(file, { probe, allowed = [], timeoutSeconds = 600, viewport = { width: 1400, height: 900 }, before = null, frame = null }) {
  const failures = [], expect = (ok, message) => { if (!ok) failures.push(message); };
  const chrome = await chromium.launch({ channel: "chrome", args: ["--autoplay-policy=no-user-gesture-required"] });
  const tab = await chrome.newPage({ viewport });
  const problems = []; tab.on("pageerror", e => problems.push(String(e))); tab.on("console", m => { if (m.type() === "error") problems.push(m.text()); });
  await tab.goto("file://" + require("path").resolve(file));
  const page = frame ? await require("../introduction_narration/hosted.js").inside(tab, frame) : tab;
  await page.waitForFunction(p => window[p] && window[p].log, probe);
  await page.waitForTimeout(1500);   // the page has opened; the viewer then presses Play
  if (before) await page.evaluate(before);
  // A sampler in the page: every 50 ms, what is drawn and what sounds.
  const t0 = await page.evaluate(p => {
    const P = window[p]; window.__samples = [];
    window.__sampler = setInterval(() => window.__samples.push({ at: performance.now() / 1000, sig: P.signature(), sounding: P.sounding(), playing: P.state().playing }), 50);
    const at = performance.now() / 1000; document.getElementById("play").click(); return at;
  }, probe);
  const started = Date.now();
  for (;;) {
    await page.waitForTimeout(1000);
    const playing = await page.evaluate(p => window[p].state().playing, probe);
    if (!playing) break;
    if (Date.now() - started > timeoutSeconds * 1000) { failures.push(`the page was still playing after ${timeoutSeconds} s`); break; }
  }
  await page.waitForTimeout(400);
  const { log, samples } = await page.evaluate(p => { clearInterval(window.__sampler); return { log: window[p].log, samples: window.__samples }; }, probe);
  await chrome.close();
  const rel = at => at - t0;
  // ---- The sounds, as intervals ------------------------------------------------------------------------------------
  const sounds = [], open = new Map();
  for (const e of log) {
    if (e.what === "start") { if (!open.has(e.name)) open.set(e.name, { name: e.name, from: rel(e.at) }); }
    else if (e.what === "end" && open.has(e.name)) { const s = open.get(e.name); open.delete(e.name); s.to = rel(e.at); s.how = e.how; if (!sounds.includes(s)) sounds.push(s); }
  }
  // An "ended" that follows the "pause" of the same ending marks a sound that played to its end.
  for (const s of sounds) s.complete = log.some(e => e.what === "end" && e.name === s.name && e.how === "ended" && Math.abs(rel(e.at) - s.to) < 0.25);
  for (const s of open.values()) { s.to = Infinity; sounds.push(s); }
  const first = sounds.length ? Math.min(...sounds.map(s => s.from)) : Infinity;
  expect(first <= 1.0, `the sound starts ${first.toFixed(2)} s after Play`);
  // ---- The steps, and the sentence of each --------------------------------------------------------------------------
  const marks = log.filter(e => e.what === "step" || e.what === "bar").map(e => ({ ...e, at: rel(e.at) })).filter(e => e.at >= -0.05);
  const finished = log.find(e => e.what === "finished");
  const total = finished ? rel(finished.at) : Math.max(...samples.filter(s => s.playing).map(s => rel(s.at)));
  const steps = [];
  marks.forEach((m, i) => {
    const next = marks[i + 1] ? marks[i + 1].at : total;
    const entry = { at: m.at, label: m.label || m.say || m.kind || "step", say: m.say || null };
    if (m.say) {
      const voice = sounds.find(s => s.name === "voice:" + m.say && s.from >= m.at - 0.05 && s.from <= m.at + 2);
      expect(!!voice, `[${m.say}] is not said`);
      if (voice) {
        entry.voice = [voice.from, voice.to];
        expect(voice.from - m.at <= 0.3, `[${m.say}] starts ${(voice.from - m.at).toFixed(2)} s after its step`);
        expect(voice.complete && voice.to <= next + 0.05, `[${m.say}] does not play to its end before the next step (it ends at ${voice.to.toFixed(2)} s, the next step begins at ${next.toFixed(2)} s)`);
      }
    }
    steps.push(entry);
  });
  // ---- Sounds that overlap -------------------------------------------------------------------------------------------
  const allows = (a, b) => allowed.some(([p, q]) => (new RegExp(p).test(a) && new RegExp(q).test(b)) || (new RegExp(p).test(b) && new RegExp(q).test(a)));
  const overlaps = [];
  for (let i = 0; i < sounds.length; i++) for (let j = i + 1; j < sounds.length; j++) {
    const a = sounds[i], b = sounds[j], both = Math.min(a.to, b.to) - Math.max(a.from, b.from);
    if (both > 0.05 && !allows(a.name, b.name)) overlaps.push(`${a.name} and ${b.name} sound together for ${both.toFixed(2)} s from ${Math.max(a.from, b.from).toFixed(2)} s`);
  }
  expect(overlaps.length === 0, "sounds overlap: " + overlaps.slice(0, 6).join("; "));
  // ---- Stillness and silence -----------------------------------------------------------------------------------------
  let longest = { seconds: 0, at: 0 }, from = null;
  const running = samples.filter(s => rel(s.at) >= 0 && rel(s.at) <= total);
  running.forEach((s, i) => {
    const still = i > 0 && s.sig === running[i - 1].sig && s.sounding.length === 0 && running[i - 1].sounding.length === 0;
    if (still) { if (from === null) from = rel(running[i - 1].at); const length = rel(s.at) - from; if (length > longest.seconds) longest = { seconds: length, at: from }; }
    else from = null;
  });
  expect(longest.seconds <= 1.5, `${longest.seconds.toFixed(2)} s of stillness and silence from ${longest.at.toFixed(2)} s`);
  expect(problems.length === 0, "page errors: " + problems.join("; "));
  return { failures, steps, total, sounds, longestStill: longest, firstSound: first, log, samples, t0 };
}

function report(result, name) {
  const lines = [`${name}, played through in Google Chrome: ${result.total.toFixed(1)} s from Play to the end; the sound starts ${result.firstSound.toFixed(2)} s after Play; the longest stillness and silence ${result.longestStill.seconds.toFixed(2)} s`];
  for (const s of result.steps) lines.push(`  ${s.at.toFixed(2).padStart(7)} s  ${s.label}` + (s.voice ? `  (said ${s.voice[0].toFixed(2)}–${s.voice[1].toFixed(2)} s)` : ""));
  return lines.join("\n");
}

module.exports = { playThrough, report };
