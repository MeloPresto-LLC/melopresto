// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
// Loads After_Guido.html headless and checks it, step by step: each caption against captions.txt; the picture shown;
// in step 2, every triad of the three collections named with the Kernel's name on its own note-buttons, each isotone
// through the centres of the note-buttons that sound its note's pitch, the staff's scale dots and Do-lines at the
// Kernel's heights at 12-edo, and the staff's marks against MeloPresto Score's PNG; no page errors; no scrolling on a
// phone held upright or sideways.
//   NODE_PATH=$(npm root -g) node Lessons/guido/verify_guido.js <page> <directory of Score's exports> <directory for pictures>
const { chromium } = require("playwright");
const fs = require("fs"), path = require("path"), { execFileSync } = require("child_process");
const [file, exportsDir, out] = process.argv.slice(2);
const PYTHON = "python3";
const COMPARE = path.resolve(__dirname, "..", "crescent_clef_satb", "compare_with_score.py");
const failures = [], expect = (ok, message) => { if (!ok) failures.push(message); };

// captions.txt, read here on its own: {section: {field: text}}.
const said = {};
let key = null;
for (const line of fs.readFileSync(path.join(__dirname, "captions.txt"), "utf8").split("\n")) {
  const head = line.trim().match(/^\[([a-z0-9.\-]+)\]$/);
  if (head) { key = head[1]; said[key] = {}; continue; }
  const field = !line.startsWith("#") && line.match(/^([a-z]+): (.*)$/);
  if (key && field) said[key][field[1]] = field[2].trim();
}
const PICTURES = { "guido.goal": "pic-goal", "guido.adds": "pic-adds", "guido.same": "pic-same", "guido.launch": "pic-launch" };
const TINT = { "White Notes": "#FBF6EC", "Parallel Minor Notes": "#9DB9DF", "Parallel Major Notes": "#E7A27F" };

(async () => {
  fs.mkdirSync(out, { recursive: true });
  // Google Chrome, which decodes MP3 and lets the page speak without a click.
  const browser = await chromium.launch({ channel: "chrome", args: ["--autoplay-policy=no-user-gesture-required"] });
  const page = await browser.newPage({ viewport: { width: 1280, height: 860 }, deviceScaleFactor: 1.5 });
  const problems = []; page.on("pageerror", e => problems.push(String(e))); page.on("console", m => { if (m.type() === "error") problems.push(m.text()); });
  await page.goto("file://" + path.resolve(file));
  await page.waitForFunction(() => window.GUIDO);
  const steps = await page.evaluate(() => GUIDO.steps), F = await page.evaluate(() => GUIDO.facts);
  expect(JSON.stringify(steps) === JSON.stringify(["guido.goal", "guido.adds", "guido.same", "guido.launch"]), `the steps are ${steps.join(", ")}`);

  // ---- The page opens on content: the first step's picture and sentence --------------------------------------------
  const opening = await page.evaluate(() => ({ step: document.getElementById("stage").dataset.step, ink: Number(getComputedStyle(document.getElementById("pic-goal")).opacity), caption: document.getElementById("caption").textContent }));
  expect(opening.step === "guido.goal" && opening.ink === 1 && opening.caption === said["guido.goal"].caption, "the page does not open on the first step's picture and sentence");
  expect(await page.textContent("#title") === said["page.guido"].title + " (draft)", "the page's title is not captions.txt's");

  // ---- Every step: its sentence, its picture ------------------------------------------------------------------------
  for (let i = 0; i < steps.length; i++) {
    const name = steps[i];
    await page.evaluate(i => GUIDO.still(i), i);
    await page.waitForTimeout(100);
    const m = await page.evaluate(() => {
      const svg = document.getElementById("stage");
      return { step: svg.dataset.step, caption: document.getElementById("caption").textContent, where: document.getElementById("where").textContent,
        pictures: Object.fromEntries(["pic-goal", "pic-adds", "pic-same", "pic-launch"].map(id => [id, Number(getComputedStyle(document.getElementById(id)).opacity)])),
        monk: !!document.querySelector("#pic-goal #monk"), singers: document.querySelectorAll("#pic-goal #singers .person").length,
        people: [...document.querySelectorAll("#pic-same .person")].map(n => n.dataset.age), phones: document.querySelectorAll("#pic-same .phone").length,
        launch: [...document.querySelectorAll("#pic-launch text")].map(n => n.textContent) };
    });
    expect(m.step === name && m.where === `Step ${i + 1} of ${steps.length}`, `step ${i + 1}: the page shows ${m.step}`);
    expect(m.caption === said[name].caption, `step ${i + 1} (${name}): the caption is not captions.txt's: "${m.caption}"`);
    for (const [id, opacity] of Object.entries(m.pictures)) expect((opacity === 1) === (PICTURES[name] === id) && (opacity === 0 || opacity === 1), `step ${i + 1} (${name}): ${id} has opacity ${opacity}`);
    await (await page.$("#stage")).screenshot({ path: `${out}/step_${i + 1}_${name.split(".")[1]}.png` });
    if (name === "guido.goal") expect(m.monk && m.singers === 4, "step 1: the drawing has no monk, or not four singers");
    if (name === "guido.same") expect(new Set(m.people).size >= 3 && m.people.length >= 6 && m.phones >= 3, `step 3: the people are ${m.people.join(", ")} with ${m.phones} phones`);
    if (name === "guido.launch") { const p = said["guido.launch.picture"]; expect(JSON.stringify(m.launch) === JSON.stringify([p.name, p.day, p.date]) && m.launch[0].endsWith("™"), `step 4: the launch reads ${m.launch.join(" / ")}`); }
  }
  console.log(`${steps.length} steps: each caption is captions.txt's, each step shows its own picture`);

  // ---- Step 3: every phone shows the Kernel's button-field held sideways --------------------------------------------------
  // Read straight from the exporter here, not from the page: the held-sideways screen and its note-buttons.
  const exported = JSON.parse(execFileSync("cargo", ["run", "-q", "-p", "jammer-lessons-export"], { cwd: path.resolve(__dirname, "..", "..", "Libraries", "melo"), encoding: "utf8", maxBuffer: 64 << 20 }));
  const held = exported.phone.landscape, sideways = exported.cells.filter(c => c.landscape);
  const phones = await page.evaluate(() => [...document.querySelectorAll("#pic-same .phone")].map(p => {
    const field = p.querySelector(".phone-field"), screen = p.querySelector(".phone-screen"), clip = p.querySelector("clipPath rect");
    const t = field.getAttribute("transform").match(/translate\(([-\d.]+), ([-\d.]+)\) scale\(([-\d.]+)\)/).slice(1).map(Number);
    return { t, screen: ["x", "y", "width", "height"].map(k => Number(screen.getAttribute(k))), clip: ["x", "y", "width", "height"].map(k => Number(clip.getAttribute(k))),
      cells: [...field.querySelectorAll(".phone-cell")].map(c => ({ label: c.dataset.label, fill: c.getAttribute("fill"), points: c.getAttribute("points") })) };
  }));
  expect(phones.length >= 3 && sideways.length === held.buttons, `${phones.length} phones; the export has ${sideways.length} held-sideways note-buttons for ${held.buttons}`);
  for (const [i, p] of phones.entries()) {
    const [cx, cy, k] = p.t, where = `phone ${i + 1}`;
    // The screen is the Kernel's held-sideways screen, scaled once about its centre, and the note-buttons are clipped to it.
    expect(Math.abs(p.screen[2] - k * held.width) < 0.01 && Math.abs(p.screen[3] - k * held.height) < 0.01 && Math.abs(p.screen[0] + p.screen[2] / 2 - cx) < 0.01 && Math.abs(p.screen[1] + p.screen[3] / 2 - cy) < 0.01, `${where}: the screen is not the Kernel's held-sideways screen, scaled`);
    expect(Math.abs(p.clip[0] + held.width / 2) < 1e-6 && Math.abs(p.clip[2] - held.width) < 1e-6 && Math.abs(p.clip[1] + held.height / 2) < 1e-6 && Math.abs(p.clip[3] - held.height) < 1e-6, `${where}: the note-buttons are not clipped to the screen`);
    expect(p.cells.length === sideways.length, `${where}: ${p.cells.length} note-buttons, the Kernel's screen has ${sideways.length}`);
    const byLabel = new Map(p.cells.map(c => [c.label, c]));
    for (const c of sideways) {
      const drawn = byLabel.get(c.label);
      expect(drawn && drawn.points === c.vertices.map(v => v.join(",")).join(" ") && drawn.fill === (c.white ? "#F6EFE2" : "#4A2220"), `${where}: ${c.label} is not at the Kernel's place and outline, or not in its color (${c.white ? "White Note, bone" : "rosewood"})`);
    }
  }
  console.log(`step 3: ${phones.length} phones, each showing the Kernel's held-sideways screen (${held.width.toFixed(1)} by ${held.height.toFixed(1)}) with its ${sideways.length} note-buttons at the Kernel's places and outlines, ${sideways.filter(c => c.white).length} White Notes in bone and the others in rosewood`);

  // ---- Step 2: the named tonnetz, the isotones, the staff ---------------------------------------------------------------
  await page.evaluate(i => GUIDO.still(i), steps.indexOf("guido.adds"));
  const tonnetz = await page.evaluate(() => {
    const centre = new Map([...document.querySelectorAll("#buttons .note-button")].map(b => [b.dataset.label, [Number(b.dataset.x), Number(b.dataset.y), Number(b.getAttribute("opacity"))]]));
    return {
      names: [...document.querySelectorAll("#names .triad-name")].map(t => ({ name: t.textContent, collection: t.dataset.collection })),
      triangles: [...document.querySelectorAll("#triangles .triangle")].map(p => ({ name: p.dataset.name, collection: p.dataset.collection, fill: p.getAttribute("fill"), points: p.getAttribute("points").split(" ").map(xy => xy.split(",").map(Number)), corners: p.dataset.nodes.split(" ").map(l => centre.get(l)) })),
      legend: [...document.querySelectorAll("#legend .legend-collection")].sort((a, b) => a.getBoundingClientRect().x - b.getBoundingClientRect().x).map(r => r.dataset.collection),
      triangleOrder: [...new Set([...document.querySelectorAll("polygon.triangle")].map(p => p.dataset.collection))].map(name => { const xs = [...document.querySelectorAll(`polygon.triangle[data-collection="${name}"]`)].map(p => { const r = p.getBoundingClientRect(); return r.x + r.width / 2; }); return { name, x: xs.reduce((a, b) => a + b, 0) / xs.length }; }).sort((a, b) => a.x - b.x).map(t => t.name),
    };
  });
  let named = 0;
  for (const collection of F.tonnetz.collections) {
    expect(collection.triads.length === 6, `${collection.name}: the Kernel names ${collection.triads.length} triads`);
    for (const triad of collection.triads) {
      const shown = tonnetz.names.filter(n => n.name === triad && n.collection === collection.name), faces = tonnetz.triangles.filter(t => t.name === triad && t.collection === collection.name);
      expect(shown.length >= 1 && faces.length === shown.length && faces.every(t => t.fill === TINT[collection.name]), `${collection.name}: ${triad} is not named on a triangle tinted for its collection`);
      named += shown.length > 0;
    }
  }
  // Each triangle stands on its three note-buttons: its corners are their centres, and they are Re[Even] (fully drawn).
  const offCorner = Math.max(...tonnetz.triangles.flatMap(t => t.points.map((p, i) => Math.hypot(p[0] - t.corners[i][0], p[1] - t.corners[i][1]))));
  expect(offCorner < 1e-6 && tonnetz.triangles.every(t => t.corners.every(c => c[2] === 1)), `a triangle's corner lies ${offCorner} units from its note-button's centre, or on a faded note-button`);
  // The legend names the three collections from left to right in the order the tonnetz shows them (owner, 2026-11-27).
  expect(JSON.stringify([...tonnetz.legend].sort()) === JSON.stringify(F.tonnetz.collections.map(c => c.name).sort()) && JSON.stringify(tonnetz.legend) === JSON.stringify(tonnetz.triangleOrder), `the legend reads ${tonnetz.legend.join(", ")} from left to right, not the three collections in the tonnetz's order ${tonnetz.triangleOrder.join(", ")}`);
  console.log(`step 2: all ${named} triads of the White Notes, the Parallel Minor Notes and the Parallel Major Notes named with the Kernel's names, on ${tonnetz.triangles.length} triangles whose corners are their note-buttons' centres`);

  // Each isotone passes through the centre of every note-button that sounds its note's pitch at 12-edo, and of no other.
  const lines = await page.evaluate(() => [...document.querySelectorAll("#isotones .isotone")].map(l => ({ note: l.dataset.note, x1: +l.getAttribute("x1"), y1: +l.getAttribute("y1"), x2: +l.getAttribute("x2"), y2: +l.getAttribute("y2") })));
  expect(lines.length === F.staff_notes.length && lines.every((l, i) => l.note === F.staff_notes[i]), `the isotones are of ${lines.map(l => l.note).join(", ")}`);
  let worstThrough = 0, through = 0;
  for (const line of lines) {
    const len = Math.hypot(line.x2 - line.x1, line.y2 - line.y1), gap = c => Math.abs((c.x - line.x1) * (line.y2 - line.y1) - (c.y - line.y1) * (line.x2 - line.x1)) / len;
    const pitch = F.staff_cents[line.note];
    for (const c of F.cells) {
      const same = Math.abs(c.cents - pitch) < 1e-6, g = gap(c);
      if (same) { worstThrough = Math.max(worstThrough, g); through += 1; expect(g < 0.05, `${c.label} lies ${g.toFixed(3)} units from the isotone of ${line.note}`); }
      else expect(g > 2, `${c.label} lies on the isotone of ${line.note} (${g.toFixed(3)} units) but sounds another pitch`);
    }
  }
  console.log(`step 2: ${lines.length} isotones pass through ${through} note-buttons that sound their notes' pitches at ${F.tuning}, each centre within ${worstThrough.toFixed(4)} units, and through no other note-button`);

  // The staff: MeloPresto Score's scale dots and Do-lines, read where the page draws them, at the Kernel's heights.
  const staff = await page.evaluate(() => {
    const world = document.getElementById("world"), toWorld = (n, x, y) => { const m = world.getCTM().inverse().multiply(n.getCTM()); return [m.a * x + m.c * y + m.e, m.b * x + m.d * y + m.f]; };
    const marks = [...document.querySelectorAll("#staff path, #staff polyline")];
    const sizes = {}; marks.forEach(n => { const b = n.getBBox(); const k = `${b.width.toFixed(0)}x${b.height.toFixed(0)}`; sizes[k] = (sizes[k] || 0) + 1; });
    const dotSize = Object.entries(sizes).filter(([k]) => !k.startsWith("0x") && !k.endsWith("x0")).sort((p, q) => q[1] - p[1])[0][0];
    const dots = marks.filter(n => { const b = n.getBBox(); return `${b.width.toFixed(0)}x${b.height.toFixed(0)}` === dotSize; }).map(n => { const b = n.getBBox(); return toWorld(n, b.x + b.width / 2, b.y + b.height / 2); });
    const red = [...document.querySelectorAll('#staff polyline[stroke="#e03030"]')].map(n => { const b = n.getBBox(); return [toWorld(n, b.x, b.y), toWorld(n, b.x + b.width, b.y)]; });
    const clef = [...document.querySelectorAll("#staff path[clip-path]")].map(n => { const b = n.getBBox(); return [b.y, b.y + b.height]; });
    const lines = [...document.querySelectorAll("#staff polyline")].map(n => { const b = n.getBBox(); return toWorld(n, b.x + b.width, b.y); });
    return { dots, red, clef, lines, doLines: GUIDO.facts.do_lines };
  });
  const [a, b, c] = F.plane, centsAt = p => a * p[0] + b * p[1] + c;
  const dotCents = staff.dots.map(centsAt).sort((p, q) => p - q), want = F.staff_notes.map(l => F.staff_cents[l]).sort((p, q) => p - q);
  const offDots = Math.max(...want.map((w, i) => Math.abs(w - dotCents[i])));
  expect(dotCents.length === want.length && offDots < 2, `the staff's scale dots sound ${dotCents.map(v => v.toFixed(1))} cents, the Kernel's notes ${want.map(v => v.toFixed(1))}`);
  const doCents = [F.staff_cents[F.staff_notes[0]], F.staff_cents[F.staff_notes[F.staff_notes.length - 1]]];
  const offDo = Math.max(...staff.red.flatMap(([p, q]) => [p, q].map(pt => Math.min(...doCents.map(d => Math.abs(centsAt(pt) - d))))));
  expect(staff.red.length === 2 && offDo < 1, `the Do-lines lie ${offDo.toFixed(2)} cents from the isotones of Do`);
  // The staff keeps its full octave, clef included, and its lines run on to the button-field.
  expect(staff.clef.every(([y0, y1]) => Math.abs(y0 - staff.doLines[0]) < 15 && Math.abs(y1 - staff.doLines[1]) < 15), "the crescent clef does not span the octave from Do-line to Do-line");
  const reach = Math.min(...staff.lines.map(p => p[0]));
  expect(reach >= F.clip_x, `a line of the staff ends at ${reach.toFixed(1)}, before the button-field (${F.clip_x.toFixed(1)})`);
  console.log(`step 2: MeloPresto Score's ${dotCents.length} scale dots lie within ${offDots.toFixed(2)} cents of the Kernel's heights at ${F.tuning}; its Do-lines within ${offDo.toFixed(3)} cents of the isotones of Do; the crescent clef spans the octave, and every line of the staff runs on to the button-field`);
  await (await page.$("#stage")).screenshot({ path: `${out}/step_2_adds.png` });

  // ---- The staff's marks are MeloPresto Score's: the page's staff at the scale of Score's PNG -------------------------------
  {
    const shot = await browser.newPage({ viewport: { width: 1280, height: 1000 }, deviceScaleFactor: 1.5 });
    await shot.goto("file://" + path.resolve(file));
    await shot.waitForFunction(() => window.GUIDO);
    // The controls are hidden: the picture alone is compared, and a control behind it would show through.
    await shot.evaluate(([k, view]) => { GUIDO.reference(); document.querySelectorAll(".controls").forEach(c => { c.style.visibility = "hidden"; }); const svg = document.getElementById("stage"); Object.assign(svg.style, { width: view[2] * k + "px", height: view[3] * k + "px", border: "0", borderRadius: "0", position: "fixed", left: "0", top: "0" }); }, [150 / 1200 / 1.5, F.view]);
    await shot.waitForTimeout(200);
    const picture = `${out}/staff_${F.tuning}_page.png`;
    await (await shot.$("#stage")).screenshot({ path: picture });
    await shot.close();
    try {
      const result = execFileSync(PYTHON, [COMPARE, picture, path.join(exportsDir, `staff_${F.tuning}-1.png`), `${out}/staff_${F.tuning}_difference.png`], { encoding: "utf8" });
      console.log(`the staff against MeloPresto Score's PNG: ${result.trim()}`);
    } catch (e) { expect(false, `the staff does not lie on MeloPresto Score's PNG: ${(e.stdout || "") + (e.stderr || "")}`); }
  }

  // ---- On a phone's screen, upright and sideways, every step is seen whole without scrolling ------------------------------
  for (const [name, width, height] of [["upright", 360, 740], ["sideways", 740, 360]]) {
    const phone = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
    phone.on("pageerror", e => problems.push(String(e)));
    await phone.goto("file://" + path.resolve(file));
    await phone.waitForFunction(() => window.GUIDO);
    const sizes = [];
    for (let i = 0; i < steps.length; i++) {
      await phone.evaluate(i => GUIDO.still(i), i);
      await phone.waitForTimeout(120);
      const seen = await phone.evaluate(() => { const e = document.documentElement, box = document.getElementById("stage").getBoundingClientRect(), words = document.getElementById("caption").getBoundingClientRect();
        return { wide: e.scrollWidth, tall: e.scrollHeight, w: innerWidth, h: innerHeight, picture: [Math.round(box.width), Math.round(box.height)], bottom: words.bottom }; });
      expect(seen.wide <= seen.w && seen.tall <= seen.h && seen.bottom <= seen.h, `on a phone held ${name} (${width} by ${height}), step ${i + 1} must be scrolled: the page is ${seen.wide} by ${seen.tall}, the caption ends at ${seen.bottom}`);
      sizes.push(seen.picture.join("x"));
      await phone.screenshot({ path: `${out}/phone_${name}_step_${i + 1}.png` });
    }
    expect(new Set(sizes).size === 1, `on a phone held ${name} the picture changes size from step to step: ${sizes.join(", ")}`);
    console.log(`phone held ${name} (${width} by ${height}): all ${steps.length} steps without scrolling; the picture is ${sizes[0]} pixels at every step`);
    await phone.close();
  }

  // ---- Play runs the whole page, spoken: each step's narration starts with the step and ends before the next -------------
  {
    const run = await browser.newPage({ viewport: { width: 1280, height: 860 } });
    const errors = []; run.on("pageerror", e => errors.push(String(e))); run.on("console", m => { if (m.type() === "error") errors.push(m.text()); });
    const opened = Date.now();
    await run.goto("file://" + path.resolve(file));
    await run.waitForFunction(() => window.GUIDO);
    const decodeMs = await run.evaluate(() => GUIDO.ready), readyMs = Date.now() - opened;
    const decoded = await run.evaluate(() => GUIDO.decodedSeconds()), narration = await run.evaluate(() => GUIDO.narration);
    expect(Object.keys(decoded).length === steps.length && steps.every(k => Math.abs(decoded[k] - narration[k].seconds) < 0.15), `the narration did not all decode, or a decoded length differs from the recording's: ${JSON.stringify(decoded)}`);
    expect(decodeMs < 1000, `decoding the narration took ${decodeMs.toFixed(0)} ms`);
    await run.click("#play");
    const samples = [], began = Date.now();
    for (;;) {
      const s = await run.evaluate(() => ({ at: performance.now(), sig: GUIDO.signature(), sounding: GUIDO.sounding(), playing: GUIDO.state().playing, done: GUIDO.log.some(e => e.what === "done") }));
      samples.push(s);
      if (s.done || Date.now() - began > 180000) break;
      await run.waitForTimeout(200);
    }
    const log = await run.evaluate(() => GUIDO.log);
    const t0 = log.find(e => e.what === "play").at, done = log.find(e => e.what === "done");
    expect(!!done, "Play did not reach the end of the page");
    const entered = log.filter(e => e.what === "step");
    expect(JSON.stringify(entered.map(e => e.key)) === JSON.stringify(steps), `Play ran the steps ${entered.map(e => e.key).join(", ")}`);
    const starts = [];
    entered.forEach((e, i) => {
      const next = i + 1 < entered.length ? entered[i + 1].at : (done ? done.at : Infinity);
      const start = log.find(x => x.what === "start" && x.key === e.key && x.at >= e.at), end = log.find(x => x.what === "end" && x.key === e.key && start && x.at >= start.at);
      expect(start && start.at - e.at < 300, `[${e.key}]: its narration starts ${start ? (start.at - e.at).toFixed(0) + " ms" : "never"} after the step`);
      expect(end && !end.cut && end.at <= next + 50, `[${e.key}]: its narration ${end ? (end.cut ? "was cut off" : `ends ${((end.at - next) / 1000).toFixed(2)} s after the next step begins`) : "never ends"}`);
      starts.push(`${e.key} ${((e.at - t0) / 1000).toFixed(1)} s`);
    });
    // No two sounds at once: each start comes after the previous sound's end.
    const sounds = log.filter(e => e.what === "start" || e.what === "end");
    let open = 0, overlap = false;
    for (const e of sounds) { open += e.what === "start" ? 1 : -1; if (open > 1) overlap = true; }
    expect(!overlap, "two sounds overlap");
    // No dead time: no stretch over 1.5 s in which the picture stands still and nothing sounds.
    let dead = 0, since = null;
    for (let i = 1; i < samples.length; i++) {
      const still = samples[i].sig === samples[i - 1].sig && !samples[i].sounding && !samples[i - 1].sounding;
      if (still) { since = since === null ? samples[i - 1].at : since; dead = Math.max(dead, samples[i].at - since); } else since = null;
    }
    const last = samples.length - 1;
    expect(dead <= 1500, `${(dead / 1000).toFixed(2)} s of stillness and silence`);
    const total = (done.at - t0) / 1000;
    console.log(`Play, spoken (Google Chrome): narration decoded in ${decodeMs.toFixed(0)} ms (page ready ${readyMs} ms after opening); steps start at ${starts.join(", ")}; the whole page runs ${total.toFixed(1)} s; every narration starts within 0.3 s of its step and ends before the next; no two sounds overlap; longest stillness with silence ${(dead / 1000).toFixed(2)} s`);
    // Next stops the narration.
    await run.evaluate(() => { GUIDO.still(0); GUIDO.play(); });
    await run.waitForTimeout(1200);
    const speaking = await run.evaluate(() => GUIDO.sounding());
    await run.click("#next");
    await run.waitForTimeout(150);
    expect(speaking === steps[0] && (await run.evaluate(() => GUIDO.sounding())) === null && (await run.evaluate(() => GUIDO.state().step)) === 1, "Next does not stop the narration and show the next step");
    const note = await run.evaluate(() => document.getElementById("note").textContent);
    expect(note === said["guido.narration"].note, `the note under the picture reads "${note}"`);
    console.log(`Next stops the narration; the note reads "${note}"`);
    expect(errors.length === 0, "page errors while playing: " + errors.join("; "));
    await run.close();
  }
  expect(problems.length === 0, "page errors: " + problems.join("; "));
  await browser.close();
  if (failures.length) { for (const failure of [...new Set(failures)].slice(0, 25)) console.log("FAIL: " + failure); process.exit(1); }
  console.log(`PASS: ${steps.length} steps, each with its sentence from captions.txt and its picture; every triad named; the isotones through their note-buttons; the staff MeloPresto Score's, at the Kernel's heights; the narration plays through, step by step`);
})();
