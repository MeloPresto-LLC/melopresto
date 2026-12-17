// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
// Headless check of Lessons/FaTi_Traversal.html.
//
// For both lessons, at every step, at a desktop and a phone size:
//   * the page's own contract check passes; no console error, no request leaves
//     the page, the page does not scroll sideways;
//   * the arrows on screen are the ones the contract requires, each from its
//     starting note to the note the Kernel's interval vector reaches;
//   * every arrowhead ends inside its target note-button, at least 55% of every
//     arrow's length is drawn, and no arrow's ink touches the note name at its
//     start or at its end;
//   * no interval name overlaps another interval name or a note name;
//   * arrows that lie on one line from one starting note have different widths,
//     the longer one wider and underneath;
//   * the tonic indicator stands on the step's tonic;
//   * from each step to the next the tonic indicator moves by one and the same
//     vector on screen, the M5 between two note-buttons, upward: the seven
//     tonics lie on one straight line, from Fa up to Ti;
//   * in the first lesson every arrow is the same object, unmoved, at every
//     step: only the tonic indicator moves. The seven steps from the tonic are
//     at full strength, and the other steps of the arrow-stack are faint.
// Then the page is given broken scenes, among them one arrow that stands for two
// intervals, and the check requires the page to refuse each one and draw no arrow.
//
// Optional second argument: a directory for screenshots.
// Usage: NODE_PATH=$(npm root -g) node Lessons/verify_lessons.js Lessons/FaTi_Traversal.html [shots]
const { chromium } = require("playwright");
const path = require("path");
const fs = require("fs");

const LESSONS = ["FaTi_Diatonic_Traversal", "FaTi_Interval_Traversal"];

// Runs in the page: measures what is on screen at the current step.
function measure() {
  const svg = document.getElementById("field");
  const lesson = window.LESSON.state.lesson, stepIndex = window.LESSON.state.step;
  const scene = window.LESSON.scenes[lesson], step = scene.steps[stepIndex];
  const problems = [];
  const cells = new Map(KERNEL.cells.map(c => [c.nPer + "," + c.nGen, c]));
  const radius = KERNEL.pane.active_diameter_px / 2;
  const box = t => { const b = t.getBBox(); return { x0: b.x, y0: b.y, x1: b.x + b.width, y1: b.y + b.height }; };
  const boxesMeet = (a, b) => a.x0 < b.x1 && b.x0 < a.x1 && a.y0 < b.y1 && b.y0 < a.y1;
  // Distance from the segment p-q to a rectangle (0 when they meet).
  function segmentToBox(p, q, r) {
    const inside = pt => pt[0] >= r.x0 && pt[0] <= r.x1 && pt[1] >= r.y0 && pt[1] <= r.y1;
    if (inside(p) || inside(q)) return 0;
    const pointToSegment = (pt, a, b) => {
      const dx = b[0] - a[0], dy = b[1] - a[1], l2 = dx * dx + dy * dy;
      const t = l2 ? Math.max(0, Math.min(1, ((pt[0] - a[0]) * dx + (pt[1] - a[1]) * dy) / l2)) : 0;
      return Math.hypot(pt[0] - (a[0] + t * dx), pt[1] - (a[1] + t * dy));
    };
    const cross = (a, b, c, d) => {
      const o = (u, v, w) => Math.sign((v[0] - u[0]) * (w[1] - u[1]) - (v[1] - u[1]) * (w[0] - u[0]));
      return o(a, b, c) !== o(a, b, d) && o(c, d, a) !== o(c, d, b);
    };
    const corners = [[r.x0, r.y0], [r.x1, r.y0], [r.x1, r.y1], [r.x0, r.y1]];
    let best = Infinity;
    for (let i = 0; i < 4; i++) {
      const a = corners[i], b = corners[(i + 1) % 4];
      if (cross(p, q, a, b)) return 0;
      best = Math.min(best, pointToSegment(a, p, q), pointToSegment(p, a, b), pointToSegment(q, a, b));
    }
    return best;
  }
  const noteName = label => [...document.querySelectorAll("#note-names text")].find(t => t.getAttribute("data-note") === label);
  const chain = lesson === "FaTi_Diatonic_Traversal";
  const expected = chain ? scene.arrows : step.arrows;
  // What strength each arrow must have at this step.
  const firstLit = chain ? scene.arrows.findIndex(a => a.from.nPer === step.tonic.nPer && a.from.nGen === step.tonic.nGen) : 0;
  const litCount = chain ? CONTRACTS.lessons[lesson].steps_from_each_tonic : 0;
  const strength = index => {
    if (!chain) return { state: null, opacity: 1 };
    return index >= firstLit && index < firstLit + litCount ? { state: "lit", opacity: 1 } : { state: "faint", opacity: 0.3 };
  };
  if (chain && firstLit < 0) problems.push("the tonic is not the start of an arrow of the arrow-stack");
  let lit = 0;
  const groups = [...document.querySelectorAll("#arrows g.arrow")];
  if (groups.length !== expected.length) problems.push(`${groups.length} arrows on screen, ${expected.length} required`);
  const seen = [];
  for (const [arrowIndex, arrow] of expected.entries()) {
    const g = groups.find(x => x.getAttribute("data-id") === arrow.id);
    if (!g) { problems.push(`arrow ${arrow.id} is not on screen`); continue; }
    const from = cells.get(arrow.from.nPer + "," + arrow.from.nGen);
    const v = KERNEL.intervals[arrow.interval];
    const to = cells.get((arrow.from.nPer + arrow.direction * v.nPer) + "," + (arrow.from.nGen + arrow.direction * v.nGen));
    if (g.getAttribute("data-from") !== from.label || g.getAttribute("data-to") !== to.label) problems.push(`${arrow.id}: drawn from ${g.getAttribute("data-from")} to ${g.getAttribute("data-to")}, required ${from.label} to ${to.label}`);
    if (g.getAttribute("data-interval") !== arrow.interval) problems.push(`${arrow.id}: labelled ${g.getAttribute("data-interval")}`);
    const want = strength(arrowIndex);
    if (want.opacity === 1) lit++;
    if (Math.abs(Number(getComputedStyle(g).opacity) - want.opacity) > 0.01 || Math.abs(Number(g.getAttribute("opacity")) - want.opacity) > 0.01) problems.push(`${arrow.id}: drawn at strength ${getComputedStyle(g).opacity}, required ${want.opacity}`);
    if (g.getAttribute("data-state") !== want.state) problems.push(`${arrow.id}: state ${g.getAttribute("data-state")}, required ${want.state}`);
    const nameText = document.querySelector(`#arrows text.arrow-name[data-for="${arrow.id}"]`);
    if (!nameText || nameText.textContent !== arrow.interval || Math.abs(Number(getComputedStyle(nameText).opacity) - want.opacity) > 0.01) problems.push(`${arrow.id}: its interval name is missing or at another strength than its arrow`);
    if (Number(g.getAttribute("data-visible")) < 0.55) problems.push(`${arrow.id}: only ${g.getAttribute("data-visible")} of its length is drawn`);
    const tip = g.getAttribute("data-tip").split(",").map(Number);
    const depth = radius - Math.hypot(tip[0] - to.cx, tip[1] - to.cy);
    if (depth < 3) problems.push(`${arrow.id}: the arrowhead ends ${depth.toFixed(1)} px inside ${to.label}; 3 px required`);
    // The combined halo preserves the arrow's outer polygon for geometry checks.
    const d = g.querySelector("path.halo").getAttribute("d");
    const inkPaths = [...g.querySelectorAll("path.ink")];
    if (inkPaths.length !== 2) problems.push(`${arrow.id}: expected separate shaft and arrowhead`);
    else {
      const shaftPoints = inkPaths[0].getAttribute("d").slice(1, -1).split("L").map(s => s.split(",").map(Number));
      const headPoints = inkPaths[1].getAttribute("d").slice(1, -1).split("L").map(s => s.split(",").map(Number));
      const baseCenter = headPoints[0].map((v, i) => (v + headPoints[2][i]) / 2);
      const wantedEnd = baseCenter.map((v, i) => (v + headPoints[1][i]) / 2);
      const shaftEnd = shaftPoints[1].map((v, i) => (v + shaftPoints[2][i]) / 2);
      if (Math.hypot(shaftEnd[0] - wantedEnd[0], shaftEnd[1] - wantedEnd[1]) > 0.06) problems.push(`${arrow.id}: shaft does not end halfway inside its arrowhead`);
      const shaftHalfWidth = Math.hypot(shaftPoints[1][0] - shaftPoints[2][0], shaftPoints[1][1] - shaftPoints[2][1]) / 2;
      const headHalfWidth = Math.hypot(headPoints[0][0] - headPoints[2][0], headPoints[0][1] - headPoints[2][1]) / 4;
      if (shaftHalfWidth >= headHalfWidth) problems.push(`${arrow.id}: shaft sticks outside its arrowhead's narrowing edges`);
    }
    // Recover the tail from the outer polygon: its first point lies beside the tail.
    const points = d.slice(1, -1).split("L").map(s => s.split(",").map(Number));
    const tail = [(points[0][0] + points[6][0]) / 2, (points[0][1] + points[6][1]) / 2];
    const halfWidth = Math.hypot(points[2][0] - points[4][0], points[2][1] - points[4][1]) / 2;
    const shaftHalf = Math.hypot(points[0][0] - points[6][0], points[0][1] - points[6][1]) / 2;
    // The ink is the polygon of the path. No edge of it may come within half a pixel of the note name at either end.
    for (const end of [from, to]) {
      const name = box(noteName(end.label));
      let clear = Infinity;
      for (let i = 0; i < points.length; i++) clear = Math.min(clear, segmentToBox(points[i], points[(i + 1) % points.length], name));
      if (clear < 0.5) problems.push(`${arrow.id}: ink is ${clear.toFixed(1)} px from the note name ${end.label}`);
    }
    // The tail starts inside the starting note-button's own space, on the line of the interval.
    const along = Math.hypot(tail[0] - from.cx, tail[1] - from.cy), length = Math.hypot(to.cx - from.cx, to.cy - from.cy);
    const offLine = Math.abs((tail[0] - from.cx) * (to.cy - from.cy) - (tail[1] - from.cy) * (to.cx - from.cx)) / length;
    const tipOffLine = Math.abs((tip[0] - from.cx) * (to.cy - from.cy) - (tip[1] - from.cy) * (to.cx - from.cx)) / length;
    if (offLine > 0.05 || tipOffLine > 0.05) problems.push(`${arrow.id}: the ink leaves the straight line of the interval`);
    seen.push({ id: arrow.id, from: from.label, angle: Math.atan2(to.cy - from.cy, to.cx - from.cx).toFixed(4), length, shaftHalf, rank: Number(g.getAttribute("data-rank")), index: groups.indexOf(g), name: box(document.querySelector(`#arrows text.arrow-name[data-for="${arrow.id}"]`)), d, along });
  }
  // Arrows on one line from one note: longer is wider and drawn first (underneath).
  for (const a of seen) for (const b of seen) {
    if (a === b || a.from !== b.from || a.angle !== b.angle || a.length >= b.length) continue;
    if (!(b.shaftHalf > a.shaftHalf + 1)) problems.push(`${a.id} and ${b.id} lie on one line with equal widths`);
    if (!(b.index < a.index)) problems.push(`${b.id} is longer than ${a.id} on the same line and must be drawn underneath`);
  }
  // Interval names: clear of each other and of every note name.
  const noteBoxes = [...document.querySelectorAll("#note-names text")].map(t => ({ label: t.getAttribute("data-note"), b: box(t) }));
  seen.forEach((a, i) => {
    seen.slice(i + 1).forEach(b => { if (boxesMeet(a.name, b.name)) problems.push(`the interval names of ${a.id} and ${b.id} overlap`); });
    noteBoxes.forEach(n => { if (boxesMeet(a.name, n.b)) problems.push(`the interval name of ${a.id} overlaps the note name ${n.label}`); });
  });
  // Interval names: clear of every arrow's ink.
  seen.forEach(a => seen.forEach(b => {
    const pts = b.d.slice(1, -1).split("L").map(q => q.split(",").map(Number));
    let clear = Infinity;
    for (let i = 0; i < pts.length; i++) clear = Math.min(clear, segmentToBox(pts[i], pts[(i + 1) % pts.length], a.name));
    if (clear < 0.5) problems.push(`the interval name of ${a.id} touches the ink of ${b.id}`);
  }));
  if (chain && lit !== litCount) problems.push(`${lit} arrows at full strength, required ${litCount}`);
  // The tonic indicator.
  const tonic = cells.get(step.tonic.nPer + "," + step.tonic.nGen);
  const indicator = document.getElementById("tonic-indicator");
  if (indicator.getAttribute("data-note") !== tonic.label) problems.push(`the tonic indicator is on ${indicator.getAttribute("data-note")}, required ${tonic.label}`);
  const m = new DOMMatrixReadOnly(getComputedStyle(indicator).transform);
  if (Math.hypot(m.e - tonic.cx, m.f - tonic.cy) > 0.5) problems.push(`the tonic indicator is drawn ${Math.hypot(m.e - tonic.cx, m.f - tonic.cy).toFixed(1)} px from ${tonic.label}`);
  if (document.documentElement.scrollWidth > window.innerWidth) problems.push("the page scrolls sideways");
  if (!document.getElementById("banner").hidden) problems.push("the refusal banner is shown");
  return { problems, mode: document.getElementById("mode").textContent, steps: document.getElementById("steps").textContent, paths: seen.map(s => s.id + "=" + s.d), indicator: [m.e, m.f], tonic: tonic.name };
}

// Broken scenes the page must refuse. Each takes the built scenes and returns a damaged copy.
const BROKEN = {
  "one M3 arrow in place of two M2 arrows": s => { const a = s.FaTi_Diatonic_Traversal.arrows; a.splice(0, 2, { id: "combined", interval: "M3", direction: 1, from: a[0].from }); },
  "the first arrow an M3": s => { const a = s.FaTi_Diatonic_Traversal.arrows; a[0] = { ...a[0], interval: "M3" }; },
  "an authored endpoint": s => { s.FaTi_Diatonic_Traversal.arrows[2].to = { nPer: 0, nGen: 0 }; },
  "a multiplier": s => { s.FaTi_Diatonic_Traversal.arrows[1].multiplier = 2; },
  "a break in the chain": s => { const a = s.FaTi_Diatonic_Traversal.arrows; a[3] = { ...a[3], from: a[0].from }; },
  "a step that changes an arrow": s => { s.FaTi_Diatonic_Traversal.steps[1].changes = [{ idx: 2, newName: "m2" }]; },
  "a tonic one P8 below the stack of M5s": s => { const t = s.FaTi_Diatonic_Traversal.steps[2].tonic; s.FaTi_Diatonic_Traversal.steps[2].tonic = { nPer: t.nPer - 1, nGen: t.nGen }; },
  "tonics that go up an M5 and down an M4 by turns": s => { for (const id of ["FaTi_Diatonic_Traversal", "FaTi_Interval_Traversal"]) s[id].steps.forEach((step, i) => { step.tonic = { nPer: step.tonic.nPer - Math.floor(i / 2), nGen: step.tonic.nGen }; }); },
  "an arrow-stack that stops below the last tonic's P8": s => { s.FaTi_Diatonic_Traversal.arrows.splice(-3, 3); },
  "a fan arrow with another interval": s => { s.FaTi_Interval_Traversal.steps[0].arrows[2].interval = "m4"; },
  "a fan arrow that does not start on the tonic": s => { const st = s.FaTi_Interval_Traversal.steps[1]; st.arrows[0] = { ...st.arrows[0], from: s.FaTi_Interval_Traversal.steps[0].tonic }; },
  "a fan with five arrows": s => { s.FaTi_Interval_Traversal.steps[3].arrows.pop(); },
  "a fan whose tonic is one P8 below the stack of M5s": s => { const st = s.FaTi_Interval_Traversal.steps[2]; const t = { nPer: st.tonic.nPer - 1, nGen: st.tonic.nGen }; st.tonic = t; st.arrows.forEach(a => { a.from = t; }); },
};

(async () => {
  const file = path.resolve(process.argv[2]);
  const shots = process.argv[3] ? path.resolve(process.argv[3]) : null;
  if (shots) fs.mkdirSync(shots, { recursive: true });
  const browser = await chromium.launch();
  let failed = false;
  const fail = message => { failed = true; console.error("FAIL " + message); };
  const views = [
    { name: "desktop", viewport: { width: 1280, height: 900 }, scheme: "light" },
    { name: "phone", viewport: { width: 390, height: 844 }, scheme: "dark" },
  ];
  let checked = 0;
  for (const v of views) {
    const page = await browser.newPage({ viewport: v.viewport, colorScheme: v.scheme, deviceScaleFactor: 2 });
    const errors = [];
    page.on("console", m => { if (m.type() === "error") errors.push(m.text()); });
    page.on("pageerror", e => errors.push(String(e)));
    page.on("request", r => { if (!r.url().startsWith("file:") && !r.url().startsWith("data:")) errors.push("external request: " + r.url()); });
    await page.goto("file://" + file + "?still");
    const ok = await page.evaluate(() => window.LESSON && window.LESSON.check.ok);
    if (!ok) { fail(`${v.name}: the page's own check failed: ${await page.evaluate(() => window.LESSON.check.errors.join(" | "))}`); continue; }
    for (const lesson of LESSONS) {
      const count = await page.evaluate(id => window.LESSON.scenes[id].steps.length, lesson);
      let firstPaths = null;
      const indicatorAt = [], tonicNames = [];
      for (let step = 0; step < count; step++) {
        await page.evaluate(([id, n]) => window.LESSON.go(id, n), [lesson, step]);
        if (lesson === "FaTi_Diatonic_Traversal" && step === 0) {
          await page.evaluate(() => document.querySelectorAll("#arrows g.arrow").forEach(g => { g.__sameObject = true; }));
        }
        const report = await page.evaluate(measure);
        checked++;
        for (const problem of report.problems) fail(`${v.name} ${lesson} step ${step + 1}: ${problem}`);
        indicatorAt.push(report.indicator);
        tonicNames.push(report.tonic);
        if (lesson === "FaTi_Diatonic_Traversal") {
          const persisted = await page.evaluate(() => [...document.querySelectorAll("#arrows g.arrow")].every(g => g.__sameObject === true));
          if (!persisted) fail(`${v.name} ${lesson} step ${step + 1}: an arrow was rebuilt; the arrows must stay the same objects`);
          if (firstPaths === null) firstPaths = report.paths.join("|");
          else if (firstPaths !== report.paths.join("|")) fail(`${v.name} ${lesson} step ${step + 1}: an arrow moved or changed shape`);
        }
        if (shots) await page.screenshot({ path: path.join(shots, `${v.name}-${lesson}-${step + 1}.png`), fullPage: true });
      }
      // The traversal: from Fa up to Ti, each move of the tonic indicator the same vector on screen,
      // which is the M5 between two note-buttons. Equal vectors put the seven tonics on one straight line.
      if (tonicNames.join(" ") !== "Fa Do So Re La Mi Ti") fail(`${v.name} ${lesson}: the tonics are ${tonicNames.join(" ")}`);
      const m5 = await page.evaluate(() => { const c = new Map(KERNEL.cells.map(x => [x.nPer + "," + x.nGen, x])); const a = KERNEL.traversal.tonics[0], v = KERNEL.intervals.M5; const from = c.get(a.nPer + "," + a.nGen), to = c.get((a.nPer + v.nPer) + "," + (a.nGen + v.nGen)); return [to.cx - from.cx, to.cy - from.cy]; });
      if (!(m5[1] < -1)) fail(`${v.name} ${lesson}: an M5 upward does not go up the button-field`);
      for (let i = 1; i < indicatorAt.length; i++) {
        const move = [indicatorAt[i][0] - indicatorAt[i - 1][0], indicatorAt[i][1] - indicatorAt[i - 1][1]];
        if (Math.hypot(move[0] - m5[0], move[1] - m5[1]) > 0.5) fail(`${v.name} ${lesson} step ${i + 1}: the tonic indicator moved by (${move.map(n => n.toFixed(1))}), and one M5 is (${m5.map(n => n.toFixed(1))})`);
      }
    }
    // With motion: the first lesson opens on content, and its arrows appear one after another.
    const moving = await browser.newPage({ viewport: v.viewport, colorScheme: v.scheme });
    await moving.goto("file://" + file);
    const opening = await moving.evaluate(() => ({ buttons: document.querySelectorAll("#buttons path").length, names: document.querySelectorAll("#note-names text").length, arrows: document.querySelectorAll("#arrows g.arrow").length }));
    opening.seen = await moving.evaluate(() => [...document.querySelectorAll("#arrows g.arrow")].filter(g => Number(g.getAttribute("opacity")) > 0.2).length);
    if (opening.buttons < 90 || opening.names < 90 || opening.arrows !== 31 || opening.seen !== 31) fail(`${v.name}: the page does not open on content (${JSON.stringify(opening)})`);
    await moving.waitForTimeout(2600);
    const shown = await moving.evaluate(() => [...document.querySelectorAll("#arrows g.arrow")].filter(g => Number(getComputedStyle(g).opacity) > 0.99).length);
    if (shown !== 7) fail(`${v.name}: ${shown} arrows at full strength after the build, required 7`);
    await moving.close();
    for (const e of errors) fail(`${v.name}: ${e}`);
    await page.close();
  }
  // Broken scenes must be refused.
  let refused = 0;
  for (const [name, damage] of Object.entries(BROKEN)) {
    const page = await browser.newPage({ viewport: views[0].viewport });
    const consoleErrors = [];
    page.on("console", m => { if (m.type() === "error") consoleErrors.push(m.text()); });
    // Read the built scenes from the page text, damage a copy, and hand the copy to the page before its script runs.
    const text = fs.readFileSync(file, "utf8");
    const built = JSON.parse(/const BUILT_SCENES = (\{.*\});\n/.exec(text)[1]);
    damage(built);
    await page.addInitScript(scenes => { window.__LESSON_TEST_SCENES__ = scenes; }, built);
    await page.goto("file://" + file + "?still");
    const result = await page.evaluate(() => ({ ok: window.LESSON.check.ok, errors: window.LESSON.check.errors, arrows: document.querySelectorAll("#arrows g.arrow").length, banner: !document.getElementById("banner").hidden }));
    if (result.ok || result.arrows !== 0 || !result.banner || !consoleErrors.some(e => e.includes("lesson check failed"))) fail(`broken scene accepted: ${name} (${JSON.stringify(result)})`);
    else refused++;
    if (shots && name === "one M3 arrow in place of two M2 arrows") await page.screenshot({ path: path.join(shots, "refused-combined-arrow.png"), fullPage: true });
    await page.close();
  }
  await browser.close();
  console.log(`${checked} steps checked; ${refused} of ${Object.keys(BROKEN).length} broken scenes refused`);
  if (failed) process.exit(1);
  console.log("lesson page verified");
})().catch(error => { console.error(error); process.exit(1); });
