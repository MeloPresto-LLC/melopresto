// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
// Loads Staff_Across_Field.html headless and checks what it draws against the Kernel's facts embedded in it.
//   NODE_PATH=$(npm root -g) node Lessons/staff_cross_field/verify_staff_across_field.js <page> [directory for pictures]
const { chromium } = require("playwright");
const [file, shots] = process.argv.slice(2);
const failures = [];
const expect = (ok, message) => { if (!ok) failures.push(message); };
// The page's sentences, from captions.txt, in the order of its steps: one step for each narrated sentence.
const SAID = (() => {
  const entries = {}; let key = null;
  for (const line of require("fs").readFileSync(require("path").join(__dirname, "captions.txt"), "utf8").split("\n")) {
    const head = line.trim().match(/^\[([a-z0-9.\-]+)\]$/);
    if (head) key = head[1]; else if (key && /^caption: /.test(line)) entries[key] = line.slice("caption: ".length).trim();
  }
  return entries;
})();
// Each step as it stands when it begins: its sentence, the tuning shown, whether note-buttons are ringed, and whether
// Re[Odd] has faded and the tonnetz has appeared.
const STEPS = [
  { key: "cross.top", tuning: "5-edo", ringed: true, finale: false },
  { key: "cross.moving", tuning: "5-edo", ringed: true, finale: false },
  { key: "cross.twelve", tuning: "12-edo", ringed: true, finale: false },
  { key: "cross.bottom", tuning: "7-edo", ringed: true, finale: false },
  { key: "cross.back", tuning: "7-edo", ringed: false, finale: false },
  { key: "cross.three", tuning: "12-edo", ringed: false, finale: true },
];
// What a shown step looks like, and what the controls say.
const shown = () => {
  const opacity = node => Number(getComputedStyle(node).opacity), stage = document.getElementById("stage");
  return {
    where: document.getElementById("where").textContent, previous: document.getElementById("previous").disabled, next: document.getElementById("next").disabled,
    tuning: stage.dataset.tuning, caption: document.getElementById("caption").textContent, naming: document.getElementById("naming").textContent,
    ringed: document.querySelectorAll(".cell.joined").length, rows: document.querySelectorAll("#joined tr").length, finale: stage.classList.contains("finale"),
    edges: opacity(document.getElementById("edges")), odd: Math.max(...[...document.querySelectorAll(".cell.odd")].map(opacity)), even: Math.min(...[...document.querySelectorAll(".cell.even")].map(opacity)),
    label: document.getElementById("play").textContent, playing: STAFF_ACROSS.state().playing, stageIndex: STAFF_ACROSS.state().stage, sounding: STAFF_ACROSS.sounding(),
  };
};
// In a play, each step begins with the picture it shows when it is shown: its tuning and its sentence.
function expectBegun(log, indices, where) {
  const begun = new Map();
  for (const e of log) if (e.what === "step" && !begun.has(e.index)) begun.set(e.index, e);
  expect(JSON.stringify([...begun.keys()]) === JSON.stringify(indices), `${where}: the steps begun are ${[...begun.keys()].map(i => i + 1).join(", ")}`);
  for (const index of indices) {
    const e = begun.get(index), want = STEPS[index];
    expect(!!e && e.tuning === want.tuning && e.caption === SAID[want.key], `${where}: step ${index + 1} (${want.key}) begins at ${e && (e.tuning || "a width between tunings")} with "${e && e.caption}", not at ${want.tuning} with its sentence`);
  }
}
// A shown step must be still: paused, silent, and as the step stands when it begins.
function expectShown(m, index, where) {
  const want = STEPS[index], name = `${where}: step ${index + 1} (${want.key})`;
  expect(m.where === `Step ${index + 1} of ${STEPS.length}` && m.stageIndex === index, `${name}: the counter reads "${m.where}"`);
  expect(m.previous === (index === 0) && m.next === (index === STEPS.length - 1), `${name}: Previous or Next is enabled or disabled wrongly`);
  expect(m.tuning === want.tuning, `${name}: the picture shows ${m.tuning || "a width between tunings"}, not ${want.tuning}`);
  expect(m.caption === SAID[want.key], `${name}: the caption is "${m.caption}"`);
  expect(m.naming === "", `${name}: notes are still named under the picture`);
  expect((m.ringed > 0) === want.ringed && (m.rows > 0) === want.ringed, `${name}: ${m.ringed} note-buttons are ringed`);
  expect(m.finale === want.finale && (want.finale ? m.edges > 0.99 && m.odd < 0.2 && m.even > 0.99 : m.edges < 0.01), `${name}: the tonnetz is ${want.finale ? "not shown" : "shown"} (edges ${m.edges.toFixed(2)}, Re[Odd] ${m.odd.toFixed(2)})`);
  expect(!m.playing && m.label === "Play" && m.sounding.length === 0, `${name}: the page is not paused and silent (${m.label}; ${m.sounding.join(", ")})`);
}

// The sentence each caption is, by the name the page knows it by.
const STAFF_ACROSS_SAY = ["5-edo", "moving", "12-edo", "7-edo", "back", "three"];
const NAME_OF = { "cross.top": "5-edo", "cross.moving": "moving", "cross.twelve": "12-edo", "cross.bottom": "7-edo", "cross.back": "back", "cross.three": "three" };
const SENTENCE_OF = Object.fromEntries(Object.entries(NAME_OF).map(([key, name]) => [SAID[key], name]));
// While the page plays with sound, every caption shown must be said, from the start of its recording to its end, while
// it is shown; and no sentence may be cut short of its recording's length. `log` is the page's log, `samples` what the
// caption was every 50 ms ({at, caption, playing}, on the page's clock), `from` and `to` the stretch to judge, and
// `seconds` each recording's length. Returns the sentences heard, as [name, start, played seconds].
function heardWhole(log, samples, from, to, seconds, where) {
  const voices = [], open = new Map();
  for (const e of log) {
    if (!/^voice:/.test(e.name || "")) continue;
    if (e.what === "start" && !open.has(e.name)) open.set(e.name, { name: e.name.slice(6), from: e.at });
    else if (e.what === "end" && open.has(e.name)) { const v = open.get(e.name); open.delete(e.name); v.to = e.at; voices.push(v); }
  }
  for (const v of voices) v.complete = log.some(e => e.what === "end" && e.name === "voice:" + v.name && e.how === "ended" && Math.abs(e.at - v.to) < 0.25);
  for (const v of open.values()) { v.to = Infinity; v.complete = false; voices.push(v); }
  const within = voices.filter(v => v.from >= from - 0.05 && v.from < to - 0.05);
  // Each stretch of time one caption is shown while the page plays.
  const spans = [];
  for (const s of samples) {
    if (!s.playing || s.at < from || s.at >= to) continue;
    const last = spans[spans.length - 1];
    if (last && last.caption === s.caption) last.to = s.at; else spans.push({ caption: s.caption, from: Math.max(from, s.at - 0.05), to: s.at });
  }
  expect(spans.length > 0, `${where}: no caption was seen while the page played`);
  for (const span of spans) {
    const name = SENTENCE_OF[span.caption];
    if (!name) { expect(span.caption === "", `${where}: the caption "${span.caption.slice(0, 50)}" is none of the page's sentences`); continue; }
    const voice = within.find(v => v.name === name && v.from >= span.from - 0.1 && v.from <= span.from + 0.35);
    expect(!!voice, `${where}: the caption [${name}] is shown from ${(span.from - from).toFixed(2)} s to ${(span.to - from).toFixed(2)} s and its sentence is not said from its start`);
    if (voice) expect(voice.complete && voice.to <= span.to + 0.15, `${where}: [${name}] is not said to its end while its caption is shown (said ${(voice.from - from).toFixed(2)}–${(voice.to - from).toFixed(2)} s, shown to ${(span.to - from).toFixed(2)} s)`);
  }
  for (const v of within) {
    const played = v.to - v.from;
    expect(v.complete && played >= seconds[v.name] - 0.05, `${where}: [${v.name}] plays ${played.toFixed(3)} s of its ${seconds[v.name].toFixed(3)} s recording`);
  }
  return within.map(v => [v.name, v.from - from, v.to - v.from]);
}

const measure = () => {
  const num = (node, name) => Number(node.getAttribute(name));
  const matrix = node => node.getAttribute("transform").match(/-?[\d.]+(?:e-?\d+)?/g).map(Number);
  return {
    tuning: document.getElementById("stage").dataset.tuning, cents: Number(document.getElementById("stage").dataset.cents),
    stopped: document.getElementById("stage").classList.contains("stopped"),
    isotones: [...document.querySelectorAll("#isotones .isotone")].map(l => ({ note: l.dataset.note, x1: num(l, "x1"), y1: num(l, "y1"), x2: num(l, "x2"), y2: num(l, "y2") })),
    dots: [...document.querySelectorAll(".sdot")].map(d => ({ note: d.dataset.note, x: num(d, "cx"), y: num(d, "cy") })),
    names: [...document.querySelectorAll(".slabel")].map(t => ({ note: t.dataset.note, text: t.textContent })),
    clef: matrix(document.querySelector(".clef")),
    joined: [...document.querySelectorAll(".cell.joined")].map(g => g.dataset.note).sort(),
    field: [...document.querySelectorAll(".cell .button")].map(p => p.getAttribute("d")).join("|").length + ":" + [...document.querySelectorAll(".cell")].map(g => g.dataset.note).join(","),
    knob: num(document.querySelector(".slider-knob"), "cy"),
    marks: [...document.querySelectorAll(".slider-mark")].map(l => ({ tuning: l.dataset.tuning, y: num(l, "y1") })),
    readout: document.querySelector(".slider-readout").textContent,
    rows: [...document.querySelectorAll("#joined tr")].map(tr => [...tr.querySelectorAll("span")].map(sp => sp.dataset.note)),
    caption: document.getElementById("caption").textContent,
  };
};

const { inside: hostedFrame } = require("../introduction_narration/hosted.js");
// The page itself or, in the series page that hosts it (Staff_Across_Field_and_Brain_Geometry.html), its frame.
const inside = tab => hostedFrame(tab, "staff");

(async () => {
  const browser = await chromium.launch();
  const tab = await browser.newPage({ viewport: { width: 1280, height: 1000 }, deviceScaleFactor: 2 });
  const problems = [];
  tab.on("pageerror", e => problems.push(String(e))); tab.on("console", m => { if (m.type() === "error") problems.push(m.text()); });
  await tab.goto("file://" + require("path").resolve(file));
  const page = await inside(tab);
  await page.waitForFunction(() => window.STAFF_ACROSS);
  const kernel = await page.evaluate(() => ({ tunings: STAFF_ACROSS.tunings, stops: STAFF_ACROSS.stops, staffNotes: STAFF_ACROSS.staffNotes, cells: STAFF_ACROSS.cells }));
  const glyph = await page.evaluate(() => KERNEL.staff.glyphs.glyphs.find(g => g.slug === "crescent-clef"));
  const cells = new Map(kernel.cells.map(c => [c.label, c]));
  const first = await page.evaluate(measure);
  expect(first.tuning === kernel.stops[0] && first.caption.length > 20, "the page does not open on the top of the slider, with its caption");
  // ---- The steps, each shown with Next and then with Previous ----------------------------------------------------
  expect(STEPS.every(st => SAID[st.key]), "captions.txt lacks a sentence of a step");
  expect(JSON.stringify(await page.evaluate(() => STAFF_ACROSS.steps.map(st => st.say))) === JSON.stringify(["5-edo", "moving", "12-edo", "7-edo", "back", "three"]), "the page's steps are not its six narrated sentences, in order");
  expectShown(await page.evaluate(shown), 0, "on opening");
  for (let index = 1; index < STEPS.length; index++) { await page.click("#next"); await page.waitForTimeout(120); expectShown(await page.evaluate(shown), index, "Next"); }
  for (let index = STEPS.length - 2; index >= 0; index--) { await page.click("#previous"); await page.waitForTimeout(120); expectShown(await page.evaluate(shown), index, "Previous"); }
  for (let index = 0; index < 4; index++) await page.click("#next");
  await page.click("#replay"); await page.waitForTimeout(120); expectShown(await page.evaluate(shown), 0, "Start again");
  console.log(`steps shown: ${STEPS.map((st, i) => `${i + 1} ${st.key} at ${st.tuning}${st.finale ? " with the tonnetz" : ""}`).join("; ")}`);
  const distance = (line, c) => { const dx = line.x2 - line.x1, dy = line.y2 - line.y1; return Math.abs(dy * (c.cx - line.x1) - dx * (c.cy - line.y1)) / Math.hypot(dx, dy); };
  const slope = line => (line.y2 - line.y1) / (line.x2 - line.x1);
  const slopes = {};

  async function check(g, tuning) {
    await page.evaluate(width => STAFF_ACROSS.set(width), g);
    const m = await page.evaluate(measure), where = tuning ? tuning.name : `M5 = ${g}`;
    const plane = await page.evaluate(width => STAFF_ACROSS.plane(width), g), grad = Math.hypot(plane.a, plane.b);
    expect(m.field === first.field, `${where}: the button-field changed`);
    expect(m.isotones.length === kernel.staffNotes.length, `${where}: there is not one isotone for each note of the staff`);
    for (const line of m.isotones) {
      expect(distance(line, cells.get(line.note)) < 0.01, `${where}: the isotone of ${line.note} misses the centre of its own note-button`);
      expect(line.x2 > Math.max(...kernel.cells.map(c => c.cx)) && line.x1 < Math.min(...kernel.cells.map(c => c.cx)), `${where}: the isotone of ${line.note} does not cross the whole button-field`);
      const dot = m.dots.find(d => d.note === line.note);
      expect(distance(line, { cx: dot.x, cy: dot.y }) < 0.01, `${where}: the scale dot of ${line.note} is not on its isotone`);
    }
    expect(m.isotones.every(line => Math.abs(slope(line) - slope(m.isotones[0])) < 1e-4), `${where}: the isotones are not parallel`);
    for (const named of m.names.filter(n => n.text)) {
      for (const label of named.text.split("/")) {
        expect(kernel.staffNotes.includes(label), `${where}: a staff dot lost its full note identity: ${label}`);
      }
    }
    // The crescent clef: its two tips on the two Do's isotones, and the line through them square to the isotones.
    const [a, b, c, d, e, f] = m.clef, at = (x, y) => ({ cx: a * x + c * y + e, cy: b * x + d * y + f });
    const top = at(glyph.anchor_x, glyph.anchor_y), bottom = at(glyph.anchor_x, glyph.anchor_y + glyph.design_height);
    const lines = new Map(m.isotones.map(l => [l.note, l])), low = kernel.staffNotes[0], high = kernel.staffNotes[kernel.staffNotes.length - 1];
    expect(distance(lines.get(high), top) < 0.02 && distance(lines.get(low), bottom) < 0.02, `${where}: a tip of the crescent clef is not on a Do's isotone`);
    const run = lines.get(high), ux = run.x2 - run.x1, uy = run.y2 - run.y1;
    expect(Math.abs(((bottom.cx - top.cx) * ux + (bottom.cy - top.cy) * uy) / (Math.hypot(ux, uy) * Math.hypot(bottom.cx - top.cx, bottom.cy - top.cy))) < 1e-4, `${where}: the staff is not square to its isotones`);
    slopes[where] = slope(run);
    if (tuning) {
      const cents = tuning.cross_cents, same = (p, q) => Math.abs(p - q) < 1e-6;
      // Every note-button's distance from every isotone is its pitch's distance from that isotone's pitch.
      for (const line of m.isotones) for (const cell of kernel.cells) {
        const apart = Math.abs(cents[cell.label] - cents[line.note]);
        expect(Math.abs(distance(line, cell) * grad - apart) < 0.03, `${where}: ${cell.label} is ${(distance(line, cell) * grad).toFixed(3)} cents from the isotone of ${line.note} on the page, and ${apart.toFixed(3)} cents by the Kernel`);
        if (same(cents[cell.label], cents[line.note])) expect(distance(line, cell) < 0.01, `${where}: the isotone of ${line.note} misses the centre of ${cell.label}, which sounds its pitch`);
      }
      const wanted = kernel.cells.filter(cell => kernel.staffNotes.some(note => same(cents[cell.label], cents[note]))).map(cell => cell.label).sort();
      expect(JSON.stringify(m.joined) === JSON.stringify(wanted) && m.stopped, `${where}: the marked note-buttons are not those that share a pitch with a note of the staff`);
      const groups = [];
      for (const note of [...kernel.staffNotes].reverse()) if (!groups.some(gr => same(gr, cents[note]))) groups.push(cents[note]);
      expect(m.rows.length === groups.length && m.rows.every((row, i) => JSON.stringify([...row].sort()) === JSON.stringify(kernel.cells.filter(cell => same(cents[cell.label], groups[i])).map(cell => cell.label).sort())), `${where}: the list does not name the note-buttons on each isotone`);
      expect(Math.abs(m.knob - m.marks.find(mk => mk.tuning === tuning.name).y) < 1e-3 && m.readout === `M5 = ${tuning.generator_cents.toFixed(1)} cents`, `${where}: the slider's knob or reading is not at the tuning`);
      // Notes of the staff that share a pitch share one name.
      const shared = kernel.staffNotes.filter(note => kernel.staffNotes.some(other => other !== note && same(cents[other], cents[note])));
      expect(m.names.filter(n => n.text.includes("/")).length === new Set(shared.map(n => cents[n].toFixed(6))).size, `${where}: notes of the staff that meet are not given one joined name`);
    } else expect(m.joined.length === 0 && !m.stopped && m.rows.length === 0, `${where}: note-buttons are marked between the Kernel's tunings`);
    return m;
  }
  for (const tuning of kernel.tunings) await check(tuning.generator_cents, tuning);
  for (const g of [716.3, 707.7, 692.1]) await check(g, null);
  const ordered = [...kernel.tunings].sort((p, q) => p.generator_cents - q.generator_cents).map(t => slopes[t.name]);
  expect(ordered.every((s, i) => i === 0 || s > ordered[i - 1]), "the isotones do not turn one way as the M5 widens");
  console.log("isotone slope (down to the right, in rows of the screen per unit across): " + [...kernel.tunings].sort((p, q) => q.generator_cents - p.generator_cents).map(t => `${t.name} ${(Math.atan(slopes[t.name]) * 180 / Math.PI).toFixed(2)}°`).join(", "));

  // The pictures: each stop, and one frame between stops.
  if (shots) {
    require("fs").mkdirSync(shots, { recursive: true });
    const stage = await page.$("#stage");
    let index = 1;
    for (const name of kernel.stops) {
      await page.evaluate(width => STAFF_ACROSS.set(width), kernel.tunings.find(t => t.name === name).generator_cents);
      await page.waitForTimeout(700);
      await stage.screenshot({ path: `${shots}/${index}_${name}.png` });
      await tab.screenshot({ path: `${shots}/${index}_${name}_page.png`, fullPage: true });
      index += 1;
    }
    await page.evaluate(() => STAFF_ACROSS.set(710)); await page.waitForTimeout(700); await stage.screenshot({ path: `${shots}/4_between_5-edo_and_12-edo.png` });
  }

  // The animation: from the top of the slider down. At each stop the page names and plays, from flatward to sharpward,
  // the notes that sound the pitch of the staff's upper Do.
  await page.evaluate(width => STAFF_ACROSS.set(width), kernel.tunings.find(t => t.name === kernel.stops[0]).generator_cents);
  await page.click("#play");
  const seen = [], started = Date.now();
  await page.evaluate(() => { STAFF_ACROSS.heard.length = 0; });
  while (Date.now() - started < 400000) {
    const s = await page.evaluate(() => ({ cents: Number(document.getElementById("stage").dataset.cents), tuning: document.getElementById("stage").dataset.tuning, label: document.getElementById("play").textContent,
      lead: (document.querySelector("#naming .lead") || { textContent: "" }).textContent, said: [...document.querySelectorAll("#naming .said")].map(n => n.dataset.note) }));
    seen.push({ at: Date.now() - started, ...s });
    if (s.label === "Play" && seen.length > 4) break;   // the closing step has ended
    await page.waitForTimeout(200);
  }
  expectBegun(await page.evaluate(() => STAFF_ACROSS.log), [0, 1, 2, 3, 4, 5], "the play-through");
  const lowest = seen.reduce((best, s, i) => s.cents < seen[best].cents ? i : best, 0);
  expect(seen.every((s, i) => i === 0 || (i <= lowest ? s.cents <= seen[i - 1].cents + 1e-9 : s.cents >= seen[i - 1].cents - 1e-9)), "the slider does not go from the top down to the bottom and then back up");
  expect(seen[lowest].tuning === kernel.stops[kernel.stops.length - 1], "the slider does not reach the bottom");
  const heard = await page.evaluate(() => STAFF_ACROSS.heard), wantedHeard = await page.evaluate(() => STAFF_ACROSS.stops.map(name => { const tuning = STAFF_ACROSS.tunings.find(t => t.name === name); const byLabel = new Map(STAFF_ACROSS.cells.map(c => [c.label, c])); return { name, groups: STAFF_ACROSS.isotonesOf(tuning).filter(group => group.notes.includes(STAFF_ACROSS.named)).map(group => group.through.map(label => ({ label, hz: tuning.cross_hertz[label], nGen: byLabel.get(label).nGen }))) }; }));
  let at = 0;
  for (const stop of wantedHeard) {
    const held = seen.filter(s => s.tuning === stop.name);
    expect(held.length > 1 && held[held.length - 1].at - held[0].at > 5000, `the animation does not pause at ${stop.name}`);
    for (const group of stop.groups) {
      // Every note on one isotone has one frequency, by the Kernel.
      expect(group.every(note => Math.abs(1200 * Math.log2(note.hz / group[0].hz)) < 1e-3), `${stop.name}: the notes ${group.map(n => n.label).join(", ")} lie on one isotone and do not have one frequency`);
      expect(group.every((note, i) => i === 0 || note.nGen > group[i - 1].nGen) && group.some(note => note.label === kernel.staffNotes[kernel.staffNotes.length - 1]), `${stop.name}: the notes named are not in order from flatward to sharpward, or do not hold the staff's upper Do`);
      for (const note of group) {
        const h = heard[at++];
        expect(!!h && h.tuning === stop.name && h.note === note.label && h.audible && Math.abs(h.hz - note.hz) < 1e-9, `${stop.name}: ${note.label} is not sung in its turn at the Kernel's frequency`);
      }
    }
  }
  expect(heard.length === at, `the page sings ${heard.length} notes, not the ${at} that lie on the isotones at the stops`);
  expect(heard.every((h, i) => i === 0 || h.at - heard[i - 1].at > 1000), "two notes are sung on top of each other");
  // At each stop the names of the notes sung are written, in the order sung.
  for (const stop of wantedHeard) {
    const written = seen.filter(s => s.lead.includes(`In ${stop.name},`)), full = written[written.length - 1];
    expect(!!full && JSON.stringify(full.said) === JSON.stringify(stop.groups[0].map(n => n.label)), `the page does not write the names of the notes it sang at ${stop.name}`);
  }
  const last = seen[seen.length - 1];
  // The closing step: back at 12-edo, Re[Odd] is faded, the tonnetz's edges join Re[Even], and the staff's isotones are still drawn.
  await page.waitForTimeout(9000);
  const close = await page.evaluate(() => {
    const opacity = node => Number(getComputedStyle(node).opacity), num = (node, name) => Number(node.getAttribute(name));
    return {
      tuning: document.getElementById("stage").dataset.tuning, finale: document.getElementById("stage").classList.contains("finale"), home: STAFF_ACROSS.home,
      cells: [...document.querySelectorAll(".cell")].map(g => ({ note: g.dataset.note, opacity: opacity(g), joined: g.classList.contains("joined") })),
      edges: opacity(document.getElementById("edges")), lines: [...document.querySelectorAll("#edges .edge")].map(l => ({ from: l.dataset.from, to: l.dataset.to, interval: l.dataset.interval, x1: num(l, "x1"), y1: num(l, "y1"), x2: num(l, "x2"), y2: num(l, "y2") })),
      wanted: STAFF_ACROSS.edges, isotones: document.querySelectorAll("#isotones .isotone").length, thick: document.querySelectorAll(".sounding").length, caption: document.getElementById("caption").textContent, rows: document.querySelectorAll("#joined tr").length,
    };
  });
  expect(last.label === "Play" && close.finale && close.tuning === close.home && close.tuning === "12-edo", "the animation does not end with the staff turned back to 12-edo");
  expect(close.cells.every(c => (cells.get(c.note).even ? c.opacity > 0.99 : c.opacity < 0.2) && !c.joined) && close.cells.filter(c => cells.get(c.note).even).length === kernel.cells.length / 2, "at the close the Re[Odd] note-buttons are not faded, or a Re[Even] note-button is");
  expect(close.edges > 0.99 && close.lines.length === close.wanted.length && close.lines.length > 0 && close.lines.every((l, i) => { const a = cells.get(l.from), b = cells.get(l.to), w = close.wanted[i]; return w.from === l.from && w.to === l.to && w.interval === l.interval && a.even && b.even && Math.hypot(l.x1 - a.cx, l.y1 - a.cy) < 1e-6 && Math.hypot(l.x2 - b.cx, l.y2 - b.cy) < 1e-6; }), "at the close the tonnetz's edges are not the Kernel's edges between Re[Even] note-buttons");
  // One interval, one direction: every edge of one interval is the same step across the unchanged button-field.
  for (const name of ["M5", "M3", "m3"]) { const steps = close.lines.filter(l => l.interval === name).map(l => [l.x2 - l.x1, l.y2 - l.y1]); expect(steps.length > 0 && steps.every(st => Math.hypot(st[0] - steps[0][0], st[1] - steps[0][1]) < 0.01), `the edges of ${name} are not all one step across the button-field`); }
  expect(close.thick === 0, "at the close an isotone or a note-button is still marked as sounding");
  expect(close.isotones === kernel.staffNotes.length && close.rows === 0 && ["button-field", "tonnetz", "staff", "geometry of tonal space"].every(word => close.caption.includes(word)), "the close does not show the staff's isotones with the caption about the three user interfaces");
  expect(seen.filter(s => !s.tuning).length > 20, "the slider does not slide between the stops");
  // On a phone's screen, upright and sideways, the whole page is seen without scrolling, at each stop and at the close.
  for (const [name, width, height] of [["upright", 360, 740], ["sideways", 740, 360]]) {
    const phoneTab = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
    await phoneTab.goto("file://" + require("path").resolve(file));
    const phone = await hostedFrame(phoneTab, "staff", { controls: false });
    await phone.waitForFunction(() => window.STAFF_ACROSS);
    let worst = null;
    for (const g of [...kernel.stops.map(n => kernel.tunings.find(t => t.name === n).generator_cents)]) {
      await phone.evaluate(w => STAFF_ACROSS.set(w), g);
      await phone.evaluate(() => { document.getElementById("naming").innerHTML = '<span class="lead">In 12-edo, the notes that sound the pitch of Do₀, from flatward to sharpward:</span><span class="said">Do₀</span> = <span class="said">Ty₋₁</span>'; });
      await phone.waitForTimeout(150);
      const seen = await phone.evaluate(() => ({ wide: document.documentElement.scrollWidth, tall: document.documentElement.scrollHeight, w: innerWidth, h: innerHeight, picture: document.getElementById("stage").getBoundingClientRect().height }));
      expect(seen.wide <= seen.w && seen.tall <= seen.h, `on a phone held ${name} (${width} by ${height}) the page must be scrolled: it is ${seen.wide} by ${seen.tall}`);
      if (!worst || seen.tall > worst.tall) worst = seen;
    }
    await phoneTab.screenshot({ path: `${shots || "."}/phone_${name}.png` }).catch(() => {});
    console.log(`phone held ${name} (${width} by ${height}): the page is at most ${worst.wide} by ${worst.tall}, no scrolling; the picture is ${worst.picture.toFixed(0)} pixels tall`);
    await phoneTab.close();
  }
  expect(problems.length === 0, "page errors: " + problems.join("; "));
  await browser.close();
  // ---- The narrated play-through, in Google Chrome ----------------------------------------------------------------
  // At each stop the sentence is said first, then the notes on Do0's isotone are named and sung; the glide from the
  // top is as long as its sentence; the turn back is said while the staff turns and the tonnetz appears; the last
  // sentence is said at the end. No two sounds overlap.
  const narration = await (async () => { const b = await chromium.launch(); const tab = await b.newPage(); await tab.goto("file://" + require("path").resolve(file)); const pg = await inside(tab); const n = await pg.evaluate(() => STAFF_ACROSS.narration); await b.close(); return n; })();
  const wanted = ["5-edo", "moving", "12-edo", "7-edo", "back", "three"];
  expect(JSON.stringify(Object.keys(narration || {}).sort()) === JSON.stringify([...wanted].sort()), `the page carries the narration of ${Object.keys(narration || {}).join(", ") || "nothing"}`);
  // ---- Previous and Next while the page plays, with sound, in Google Chrome ------------------------------------------
  // Each stops every sound and shows its step, paused, as on the Crescent clef page.
  {
    const chrome = await chromium.launch({ channel: "chrome", args: ["--autoplay-policy=no-user-gesture-required"] });
    const pgTab = await chrome.newPage({ viewport: { width: 1280, height: 900 } });
    const errs = []; pgTab.on("pageerror", e => errs.push(String(e)));
    await pgTab.goto("file://" + require("path").resolve(file));
    const pg = await inside(pgTab);
    await pg.waitForFunction(() => window.STAFF_ACROSS); await pg.waitForTimeout(1200);
    for (const [press, from, to] of [["#next", 0, 1], ["#previous", 3, 2], ["#next", 4, 5], ["#replay", 2, 0]]) {
      await pg.evaluate(index => STAFF_ACROSS.show(index), from);
      await pg.click("#play"); await pg.waitForTimeout(2200);
      const during = await pg.evaluate(shown);
      expect(during.playing && during.label === "Pause" && during.sounding.length > 0, `playing step ${from + 1} in Chrome, nothing sounds after 2 s`);
      await pg.click(press); await pg.waitForTimeout(150);
      const after = await pg.evaluate(shown);
      expectShown(after, to, `${press.slice(1)} pressed while step ${from + 1} plays`);
      await pg.waitForTimeout(1500);
      expectShown(await pg.evaluate(shown), to, `1.5 s after ${press.slice(1)} pressed while step ${from + 1} plays`);
    }
    expect(errs.length === 0, "page errors in Chrome: " + errs.join("; "));
    await chrome.close();
    console.log("Previous, Next and Start again, pressed while the page plays in Chrome: each stops every sound and shows its step, paused");
  }
  const { playThrough, report } = require("../crescent_clef_satb/narration_check.js");
  const result = await playThrough(file, { probe: "STAFF_ACROSS", frame: "staff" });
  failures.push(...result.failures);
  // The M5's sentence is said twice: on the glide from the top, and again on the glide from 12-edo to the bottom.
  const saidWanted = ["5-edo", "moving", "12-edo", "moving", "7-edo", "back", "three"];
  const saidOrder = result.steps.filter(st => st.say).map(st => st.say);
  expect(JSON.stringify(saidOrder) === JSON.stringify(saidWanted), `the sentences are said in the order ${saidOrder.join(", ")}`);
  // Every caption shown in the play-through is said whole while it is shown, and no sentence is cut short.
  const throughSamples = result.samples.map(s => ({ at: s.at, caption: s.sig.split("|")[1], playing: s.playing }));
  const wholeThrough = heardWhole(result.log, throughSamples, result.t0, result.t0 + result.total + 0.05, narration, "the play-through");
  expect(JSON.stringify(wholeThrough.map(h => h[0])) === JSON.stringify(saidWanted), `the play-through says ${wholeThrough.map(h => h[0]).join(", ")} whole`);
  console.log("sentences heard whole in the play-through (start, played of recorded seconds): " + wholeThrough.map(([name, at, played]) => `${name} ${at.toFixed(2)} s, ${played.toFixed(2)} of ${narration[name].toFixed(2)}`).join("; "));
  // ---- Each step played on its own, reached with Previous or Next, in Google Chrome ----------------------------------
  // From its start to the start of the next step, every caption the step shows is said whole while it is shown.
  {
    const chrome = await chromium.launch({ channel: "chrome", args: ["--autoplay-policy=no-user-gesture-required"] });
    const pgTab = await chrome.newPage({ viewport: { width: 1280, height: 900 } });
    const errs = []; pgTab.on("pageerror", e => errs.push(String(e)));
    await pgTab.goto("file://" + require("path").resolve(file));
    const pg = await inside(pgTab);
    await pg.waitForFunction(() => window.STAFF_ACROSS); await pg.waitForTimeout(1200);
    const alone = [];
    for (let index = 0; index < STEPS.length; index++) {
      // Steps 1, 3 and 5 are reached with Previous from the step after; steps 2, 4 and 6 with Next from the step before.
      const back = index % 2 === 0, from = back ? index + 1 : index - 1;
      await pg.click("#replay"); for (let k = 0; k < from; k++) await pg.click("#next");
      await pg.click(back ? "#previous" : "#next"); await pg.waitForTimeout(200);
      expectShown(await pg.evaluate(shown), index, `step ${index + 1} reached with ${back ? "Previous" : "Next"}`);
      const t0 = await pg.evaluate(() => {
        STAFF_ACROSS.log.length = 0; window.__samples = [];
        window.__sampler = setInterval(() => window.__samples.push({ at: performance.now() / 1000, caption: document.getElementById("caption").textContent, playing: STAFF_ACROSS.state().playing }), 50);
        const at = performance.now() / 1000; document.getElementById("play").click(); return at;
      });
      await pg.waitForFunction(i => !STAFF_ACROSS.state().playing || STAFF_ACROSS.log.some(e => e.what === "step" && e.index > i), index, { timeout: 180000, polling: 20 });
      const { log, samples, end } = await pg.evaluate(i => {
        clearInterval(window.__sampler);
        const next = STAFF_ACROSS.log.find(e => e.what === "step" && e.index > i), finished = STAFF_ACROSS.log.find(e => e.what === "finished");
        const end = next ? next.at : finished ? finished.at : performance.now() / 1000;
        if (STAFF_ACROSS.state().playing) document.getElementById("play").click();
        return { log: STAFF_ACROSS.log.slice(), samples: window.__samples, end };
      }, index);
      const where = `step ${index + 1} (${STEPS[index].key}) played on its own`;
      const heard = heardWhole(log, samples, t0, end, narration, where);
      const want = index === 2 ? ["12-edo", "moving"] : [STAFF_ACROSS_SAY[index]];
      expect(JSON.stringify(heard.map(h => h[0])) === JSON.stringify(want), `${where}: says ${heard.map(h => h[0]).join(", ") || "nothing"} whole, not ${want.join(", ")}`);
      alone.push(`${index + 1} ${heard.map(([name, , played]) => `${name} ${played.toFixed(2)} of ${narration[name].toFixed(2)} s`).join(" + ")} in ${(end - t0).toFixed(1)} s`);
    }
    expect(errs.length === 0, "page errors in Chrome: " + errs.join("; "));
    await chrome.close();
    console.log("each step played on its own in Chrome, every caption said whole (played of recorded seconds): " + alone.join("; "));
  }
  // At each stop the notes are sung only after the stop's sentence has been said.
  for (const name of ["5-edo", "12-edo", "7-edo"]) {
    const sentence = result.steps.find(st => st.say === name), sung = result.sounds.filter(x => x.name.startsWith(`sung:${name}:`));
    expect(sentence && sentence.voice && sung.length > 0 && sung.every(x => x.from >= sentence.voice[1] - 0.05), `at ${name} the notes are not sung after the sentence`);
  }
  console.log(report(result, "Staff across the field"));
  const starts = result.steps.filter(st => st.say);
  expect(starts.length === saidWanted.length, `the play-through has ${starts.length} narrated sentences, not ${saidWanted.length}`);
  const begun = new Map(); for (const e of result.log) if (e.what === "step" && !begun.has(e.index)) begun.set(e.index, e.at - result.t0);
  console.log("step starts in the play-through: " + STEPS.map((st, i) => `${i + 1} ${st.key} ${(begun.get(i) || NaN).toFixed(2)} s`).join("; ") + `; the end ${result.total.toFixed(2)} s`);
  if (failures.length) { for (const failure of [...new Set(failures)].slice(0, 30)) console.log("FAIL: " + failure); console.log(`\n${new Set(failures).size} failures`); process.exit(1); }
  console.log(`PASS: ${kernel.tunings.length} tunings and 3 widths between them; ${kernel.cells.length} note-buttons; ${heard.length} notes named and sung at the stops (${wantedHeard.map(stop => stop.name + ": " + stop.groups[0].map(n => n.label).join(", ")).join("; ")}); the animation runs from ${kernel.stops[0]} down to ${kernel.stops[kernel.stops.length - 1]} and back to 12-edo, where ${close.lines.length} edges of the tonnetz join Re[Even], in ${(last.at / 1000).toFixed(0)} s`);
})();
