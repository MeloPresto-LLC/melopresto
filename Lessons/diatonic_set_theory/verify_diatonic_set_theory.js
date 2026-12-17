// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
//
// Chrome check of Diatonic_Set_Theory.html (Lessons/diatonic_set_theory/build_diatonic_set_theory.py).
//
// 1. Step 1: the button-field grown past the phone's edges, rows -4 to 4, every row-pair with 21 note-buttons, one of
//    each note-class from -10 to 10, and no row 5.
// 2. Played through (at four times the speed): the chromatic notes fade, leaving the White Notes; the flats come back;
//    the sharps come back; then each scale appears on its row-pair in the contract's order, and row 5 appears with
//    the 19-note scale.
// 3. The last step: each row-pair shows exactly its scale's note-classes, a band centred on Re, each inside the next,
//    with its label at the stage's left margin, left of every note-button its row-pair shows, and a line under the
//    row-pair across the whole stage; nothing else is shown.
// 4. No step needs scrolling at 1280 by 800, 360 by 740 or 740 by 360.
//
// Usage: NODE_PATH=$(npm root -g) node Lessons/diatonic_set_theory/verify_diatonic_set_theory.js <Diatonic_Set_Theory.html> [shots dir]
const { chromium } = require("playwright");
const fs = require("fs");
const path = require("path");

const pageFile = path.resolve(process.argv[2]);
const shots = process.argv[3] ? path.resolve(process.argv[3]) : null;
const contract = JSON.parse(fs.readFileSync(path.join(__dirname, "scales-contract.json"), "utf8"));
const SIZES = [[1280, 800], [360, 740], [740, 360]];
const ID = "diatonic_set_theory";
let failures = 0;
const expect = (ok, what) => { if (!ok) { failures++; console.log("FAIL " + what); } return ok; };
const range = ([lo, hi]) => Array.from({ length: hi - lo + 1 }, (_, i) => lo + i);
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

(async () => {
  const browser = await chromium.launch();
  const errors = [];
  const open = async (w, h, query = "", hash = `#${ID}/1`) => {
    const p = await browser.newPage({ viewport: { width: w, height: h } });
    p.on("pageerror", e => errors.push(e.message));
    await p.goto("file://" + pageFile + query + hash); await p.waitForTimeout(900);
    return p;
  };
  const view = p => p.evaluate(() => JSON.parse(document.getElementById("stage").dataset.view || "{}"));
  // The note-classes a row-pair shows undimmed.
  const pair = (v, rows) => [...(v[rows[0]] || []), ...(v[rows[1]] || [])].sort((a, b) => a - b);

  // ---- 1. Step 1 --------------------------------------------------------------------------------------------------
  const p = await open(1280, 800);
  expect(await p.evaluate(() => LESSON.check.ok), "the page's own check failed");
  let v = await view(p);
  const firstRows = range(contract.field.first_rows);
  expect(same(Object.keys(v).map(Number).sort((a, b) => a - b), firstRows), `step 1: the rows shown are ${Object.keys(v)}`);
  for (let r = firstRows[0]; r + 1 <= firstRows[firstRows.length - 1]; r += 2) expect(same(pair(v, [r, r + 1]), range(contract.field.note_classes)), `step 1: rows ${r} and ${r + 1} show ${pair(v, [r, r + 1])}`);
  console.log(`step 1: rows ${firstRows[0]} to ${firstRows[firstRows.length - 1]} shown, each row-pair with the ${range(contract.field.note_classes).length} note-classes ${contract.field.note_classes.join(" to ")}; no row ${contract.field.rows[1]}`);
  if (shots) { fs.mkdirSync(shots, { recursive: true }); await p.screenshot({ path: path.join(shots, "step1_1280x800.png") }); }

  // ---- 2. Played through ------------------------------------------------------------------------------------------
  const q = await open(1280, 800, "?speed=4");
  await q.evaluate(() => { window.__views = []; new MutationObserver(() => { const s = document.getElementById("stage"), x = s.dataset.view + "|" + s.dataset.scales; if (x !== window.__views[window.__views.length - 1]) window.__views.push(x); }).observe(document.getElementById("stage"), { attributes: true, attributeFilter: ["data-view", "data-scales"] }); });
  await q.click("#play");
  for (let t = 0; t < 240; t++) { await q.waitForTimeout(500); if (await q.evaluate(() => !LESSON.at.playing)) break; }
  const seq = (await q.evaluate(() => window.__views)).map(x => { const [a, b] = x.split("|"); return { v: JSON.parse(a), scales: b ? b.split(" ") : [] }; });
  const classesOf = x => [...new Set(Object.values(x.v).flat())].sort((a, b) => a - b);
  const want = [range([-3, 3]), range([-10, 3]), range([-10, 10])];
  let k = 0;
  for (const x of seq) if (k < want.length && same(classesOf(x), want[k]) && !x.scales.length) k++;
  expect(k === want.length, `played: the fades did not run White Notes, then the flats back, then the sharps back (reached ${k} of 3)`);
  const order = []; for (const x of seq) for (const s of x.scales) if (!order.includes(s)) order.push(s);
  expect(same(order, contract.scales.map((_, i) => `scale-${i + 1}`)), `played: the scales appeared in the order ${order}`);
  const rowAdded = seq.findIndex(x => x.v[contract.scales[4].added_row]);
  const fifth = seq.findIndex(x => x.scales.includes("scale-5"));
  expect(rowAdded >= 0 && rowAdded <= fifth && seq.slice(0, rowAdded).every(x => !x.v[contract.scales[4].added_row]), `played: row ${contract.scales[4].added_row} did not appear with the 19-note scale`);
  expect(await q.evaluate(() => LESSON.at.beat) === (await q.evaluate(() => LESSON.scenes.animatics.diatonic_set_theory.beats.length)) - 1, "played: the page did not reach its last step");
  console.log(`played: the chromatic notes faded, the flats then the sharps came back; the scales appeared in order ${contract.scales.map(s => s.label).join(", ")}; row ${contract.scales[4].added_row} appeared with the 19-note scale`);

  // ---- 3. The last step -------------------------------------------------------------------------------------------
  const n = await p.evaluate(() => LESSON.scenes.animatics.diatonic_set_theory.beats.length);
  await p.evaluate(n => LESSON.still("diatonic_set_theory", n - 1), n); await p.waitForTimeout(1200);
  v = await view(p);
  const shownRows = Object.keys(v).map(Number).sort((a, b) => a - b);
  expect(same(shownRows, range(contract.field.rows)), `last step: the rows with undimmed note-buttons are ${shownRows}`);
  const geometry = await p.evaluate(() => {
    const svg = document.getElementById("stage"), m = svg.getScreenCTM().inverse();
    const toStage = r => { const a = new DOMPoint(r.left, r.top).matrixTransform(m), b = new DOMPoint(r.right, r.bottom).matrixTransform(m); return [a.x, a.y, b.x, b.y]; };
    const shown = e => Number(e.getAttribute("opacity")) > 0.5;
    const cells = KERNEL.cells.filter(c => c.wide).map(c => { const n = document.querySelector(`#buttons .cell[data-note="${c.label}"]`); return { label: c.label, row: c.row, nGen: c.nGen, bright: shown(n), box: toStage(n.getBoundingClientRect()) }; });
    const scales = [...document.querySelectorAll(".scale-label")].map(t => ({ id: t.dataset.scale, text: t.textContent, shown: shown(t), box: toStage(t.getBoundingClientRect()),
      line: (() => { const l = document.querySelector(`.scale-line[data-scale="${t.dataset.scale}"]`); return { shown: shown(l), box: toStage(l.getBoundingClientRect()) }; })() }));
    const r = svg.getBoundingClientRect(), x = px => new DOMPoint(px, r.top).matrixTransform(m).x;
    return { cells, scales, left: x(r.left), right: x(r.right) };
  });
  const report = [];
  contract.scales.forEach((s, i) => {
    const got = pair(v, s.rows), wanted = range(s.note_classes);
    expect(same(got, wanted), `${s.label}: rows ${s.rows} show ${got}, not ${wanted}`);
    expect(got.every(g => got.includes(-g)), `${s.label}: not symmetric about Re`);
    if (i + 1 < contract.scales.length) { const next = pair(v, contract.scales[i + 1].rows); expect(got.every(g => next.includes(g)) && next.length > got.length && next[0] < got[0] && next[next.length - 1] > got[got.length - 1], `${s.label}: not symmetrically inside ${contract.scales[i + 1].label}`); }
    const L = geometry.scales.find(x => x.id === `scale-${i + 1}`);
    if (!expect(L && L.shown && L.text === s.label, `${s.label}: its label is ${L && L.text}, shown ${L && L.shown}`)) return;
    const bright = geometry.cells.filter(c => s.rows.includes(c.row) && c.bright);
    const leftmost = Math.min(...bright.map(c => c.box[0]));
    const rowTop = Math.min(...geometry.cells.filter(c => c.row === s.rows[0]).map(c => (c.box[1] + c.box[3]) / 2)), rowBottom = Math.max(...geometry.cells.filter(c => c.row === s.rows[1]).map(c => (c.box[1] + c.box[3]) / 2));
    expect(L.box[0] >= geometry.left + 4 && L.box[0] <= geometry.left + 24, `${s.label}: its label starts at ${L.box[0].toFixed(1)}, not at the stage's left margin (${geometry.left.toFixed(1)})`);
    expect(L.box[2] < leftmost - 4, `${s.label}: its label (to ${L.box[2].toFixed(1)}) reaches the note-buttons (from ${leftmost.toFixed(1)})`);
    const labelMid = (L.box[1] + L.box[3]) / 2;
    expect(labelMid > rowTop && labelMid < rowBottom, `${s.label}: its label is not beside its row-pair`);
    const lineY = (L.line.box[1] + L.line.box[3]) / 2;
    expect(L.line.shown && L.line.box[0] <= geometry.left + 1 && L.line.box[2] >= geometry.right - 1 && lineY > rowBottom, `${s.label}: its line is not across the stage under its row-pair`);
    const nextTop = contract.scales[i + 1] ? Math.min(...geometry.cells.filter(c => c.row === contract.scales[i + 1].rows[0]).map(c => (c.box[1] + c.box[3]) / 2)) : Infinity;
    expect(lineY < nextTop, `${s.label}: its line is below the next row-pair's first row`);
    report.push(`${s.label} (rows ${s.rows.join(", ")}): ${got.length} note-classes ${got[0]}..${got[got.length - 1]}: ${bright.sort((a, b) => a.nGen - b.nGen).map(c => c.label).join(" ")}`);
  });
  report.forEach(r => console.log("last step: " + r));
  if (shots) await p.screenshot({ path: path.join(shots, `last_1280x800.png`) });

  // ---- 4. No scrolling --------------------------------------------------------------------------------------------
  for (const [w, h] of SIZES) {
    const r = await open(w, h);
    for (let i = 0; i < n; i++) {
      await r.evaluate(i => LESSON.still("diatonic_set_theory", i), i);
      const m = await r.evaluate(() => { const e = document.scrollingElement; return { w: e.scrollWidth, h: e.scrollHeight, iw: innerWidth, ih: innerHeight }; });
      expect(m.w <= m.iw && m.h <= m.ih, `${w}x${h}, step ${i + 1}: the page needs scrolling (${m.w} by ${m.h})`);
      if (shots && w === 1280) { await r.waitForTimeout(800); await r.screenshot({ path: path.join(shots, `step${i + 1}_1280x800.png`) }); }
    }
    if (shots && w !== 1280) { await r.waitForTimeout(1000); await r.screenshot({ path: path.join(shots, `last_${w}x${h}.png`) }); }
    await r.close();
  }
  console.log(`fit: every step without scrolling at ${SIZES.map(s => s.join("x")).join(", ")}`);

  expect(!errors.length, "page errors: " + errors.join(" | "));
  await browser.close();
  console.log(failures ? `FAIL: ${failures} failures` : "PASS: Diatonic_Set_Theory.html shows the 21-note-class button-field, fades and restores the chromatic notes, and shows each well-formed scale on its own row-pair, centred on Re inside the next, labelled and underlined, at every window size");
  process.exit(failures ? 1 : 0);
})();
