// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
//
// Chrome check of Neo_Riemannian_Flips.html (Lessons/neo_riemannian/build_neo_riemannian.py).
//
// 1. The first step is exactly the last step of The tonnetz: at 1280 by 800 and at 360 by 740 every note-button,
//    triangle, triad name, edge and the legend stand at the same place on the screen (within half a pixel) with the
//    same opacity; at 740 by 360, where this page lays its words beside the stage, the same in the stage's own units.
// 2. Step 2: only Do5's three notes and the notes of Mi5, La5 and Do:La5 remain, with those four triangles and names,
//    and Do5's three edges alone; what remains has grown by the contract's factor, centred, inside the stage.
// 3. Steps 2 to 4: each flip's edge is the contract's interval, drawn in the contract's colour, labelled with its letter,
//    and the triad across it, lit, is the contract's; step 5 shows the three labels, none lit.
// 4. No step needs scrolling at 1280 by 800, 360 by 740 or 740 by 360.
// 5. Played through (at four times the speed), the flips are labelled L, R, P in that order and the page reaches its end.
//
// Usage: NODE_PATH=$(npm root -g) node Lessons/neo_riemannian/verify_neo_riemannian.js <Neo_Riemannian_Flips.html> [shots dir]
const { chromium } = require("playwright");
const fs = require("fs");
const path = require("path");

const pageFile = path.resolve(process.argv[2]);
const shots = process.argv[3] ? path.resolve(process.argv[3]) : null;
const tonnetzFile = path.join(path.dirname(pageFile), "..", "jammer_first_lessons", "The_Tonnetz.html");
const contract = JSON.parse(fs.readFileSync(path.join(__dirname, "flips-contract.json"), "utf8"));
const SIZES = [[1280, 800], [360, 740], [740, 360]];
let failures = 0;
const expect = (ok, what) => { if (!ok) { failures++; console.log("FAIL " + what); } return ok; };

// Every drawn item of the tonnetz, by what it is: its box on the screen, its box in the stage's units, its opacity.
const snapshot = () => {
  const svg = document.getElementById("stage"), m = svg.getScreenCTM().inverse(), out = {};
  const visible = e => { let o = 1; for (let n = e; n && n !== svg; n = n.parentNode) o *= Number(n.getAttribute("opacity") ?? 1) * Number(getComputedStyle(n).opacity); return Math.round(o * 100) / 100; };
  const put = (name, e) => {
    const r = e.getBoundingClientRect(), a = new DOMPoint(r.left, r.top).matrixTransform(m), b = new DOMPoint(r.right, r.bottom).matrixTransform(m);
    out[name] = { screen: [r.left, r.top, r.right, r.bottom], stage: [a.x, a.y, b.x, b.y], opacity: visible(e) };
  };
  document.querySelectorAll("#buttons .cell").forEach(e => put("cell " + e.dataset.note, e));
  document.querySelectorAll("#names .cell").forEach(e => put("name " + e.dataset.note, e));
  document.querySelectorAll(".triangle").forEach(e => put("triangle " + e.dataset.nodes, e));
  document.querySelectorAll(".triad-name").forEach(e => put("triad " + e.dataset.nodes, e));
  document.querySelectorAll(".edge").forEach(e => put("edge " + e.dataset.from + "-" + e.dataset.to, e));
  document.querySelectorAll("#legend g").forEach((e, i) => put("legend " + i, e));
  put("ground", document.getElementById("wide-ground"));
  return out;
};

(async () => {
  const browser = await chromium.launch();
  const errors = [];
  const open = async (file, hash, w, h, query = "") => {
    const p = await browser.newPage({ viewport: { width: w, height: h } });
    p.on("pageerror", e => errors.push(e.message));
    await p.goto("file://" + file + query + hash); await p.waitForTimeout(900);
    return p;
  };

  // ---- 1. The first step is The tonnetz's last ------------------------------------------------------------------
  for (const [w, h] of SIZES) {
    const t = await open(tonnetzFile, "", w, h);
    const last = await t.evaluate(() => LESSON.scenes.animatics.the_tonnetz.beats.length);
    await t.evaluate(n => LESSON.still("the_tonnetz", n - 1), last); await t.waitForTimeout(900);
    const a = await t.evaluate(snapshot);
    const p = await open(pageFile, "#neo_riemannian/1", w, h);
    expect(await p.evaluate(() => LESSON.check.ok), `${w}x${h}: the page's own check failed`);
    const b = await p.evaluate(snapshot);
    const unit = w === 740 ? "stage" : "screen";
    let worst = 0, shown = 0, which = "";
    expect(Object.keys(a).length === Object.keys(b).length, `${w}x${h}: the pages draw ${Object.keys(a).length} and ${Object.keys(b).length} items`);
    for (const [name, x] of Object.entries(a)) {
      const y = b[name];
      if (!expect(!!y, `${w}x${h}: ${name} is missing`)) continue;
      expect(Math.abs(x.opacity - y.opacity) < 0.02, `${w}x${h}: ${name} has opacity ${y.opacity}, on The tonnetz ${x.opacity}`);
      if (x.opacity > 0) { shown++; const d = Math.max(...x[unit].map((v, i) => Math.abs(v - y[unit][i]))); if (d > worst) { worst = d; which = name; } }
    }
    expect(worst < 0.5, `${w}x${h}: ${which} stands ${worst.toFixed(2)} ${unit === "screen" ? "px" : "stage units"} from its place on The tonnetz`);
    console.log(`alignment ${w}x${h}: ${shown} visible items of The tonnetz's step ${last} at the same ${unit === "screen" ? "screen" : "stage"} place (largest difference ${worst.toFixed(3)}), same opacities`);
    if (shots) { fs.mkdirSync(shots, { recursive: true }); await t.screenshot({ path: path.join(shots, `tonnetz_last_${w}x${h}.png`) }); await p.screenshot({ path: path.join(shots, `step1_${w}x${h}.png`) }); }
    await t.close(); await p.close();
  }

  // ---- 2 and 3. The steps ---------------------------------------------------------------------------------------
  const p = await open(pageFile, "#neo_riemannian/1", 1280, 800);
  const NR = await p.evaluate(() => NR);
  const before = await p.evaluate(snapshot);
  const n = await p.evaluate(() => LESSON.scenes.animatics.neo_riemannian.beats.length);
  const flipOrder = ["L", "R", "P"];
  for (let i = 1; i < n; i++) {
    await p.evaluate(i => LESSON.still("neo_riemannian", i), i); await p.waitForTimeout(1200);
    const s = await p.evaluate(snapshot);
    const seen = Object.entries(s).filter(([, v]) => v.opacity > 0.05).map(([k]) => k);
    const cells = seen.filter(k => k.startsWith("cell ")).map(k => k.slice(5)).sort();
    expect(JSON.stringify(cells) === JSON.stringify([...NR.notes].sort()), `step ${i + 1}: the note-buttons shown are ${cells}`);
    const triangles = seen.filter(k => k.startsWith("triangle ")).map(k => k.slice(9)).sort();
    const wantTriangles = NR.triangles.map(t => t.join(" ")).sort();
    expect(JSON.stringify(triangles) === JSON.stringify(wantTriangles), `step ${i + 1}: the triangles shown are ${triangles.join(" / ")}`);
    expect(JSON.stringify(seen.filter(k => k.startsWith("triad ")).map(k => k.slice(6)).sort()) === JSON.stringify(wantTriangles), `step ${i + 1}: the triad names shown differ from the four kept triangles`);
    const edges = seen.filter(k => k.startsWith("edge ")).map(k => k.slice(5).split("-").sort().join("-")).sort();
    expect(JSON.stringify(edges) === JSON.stringify(NR.edges.map(e => [...e].sort().join("-")).sort()), `step ${i + 1}: the edges shown are ${edges}`);
    expect(!seen.some(k => k.startsWith("legend") || k === "ground"), `step ${i + 1}: the legend or the ground is still shown`);
    // The growth: the kept notes' box against their box on step 1, and its centre at the stage's centre.
    const box = (snap) => { const r = NR.notes.map(l => snap["cell " + l].stage); return [Math.min(...r.map(v => v[0])), Math.min(...r.map(v => v[1])), Math.max(...r.map(v => v[2])), Math.max(...r.map(v => v[3]))]; };
    const b0 = box(before), b1 = box(s), growth = (b1[2] - b1[0]) / (b0[2] - b0[0]);
    expect(growth >= contract.growth[0] - 0.01 && growth <= contract.growth[1] + 0.01, `step ${i + 1}: what remains grew ${growth.toFixed(3)} times`);
    expect(Math.abs((b1[0] + b1[2]) / 2) < 2 && Math.abs((b1[1] + b1[3]) / 2) < 2 && b1[0] > -400 && b1[2] < 400 && b1[1] > -300 && b1[3] < 300, `step ${i + 1}: what remains is not centred inside the stage: ${b1.map(v => v.toFixed(1))}`);
    // The flips.
    const f = await p.evaluate(() => ({
      labels: [...document.querySelectorAll(".flip-label")].filter(g => g.getAttribute("opacity") === "1").map(g => g.dataset.flip).sort((a, b) => "LRP".indexOf(a) - "LRP".indexOf(b)),
      litLabel: [...document.querySelectorAll(".flip-label.lit")].map(g => g.dataset.flip),
      litEdge: [...document.querySelectorAll(".edge.flip-lit")].map(e => ({ interval: e.dataset.interval, from: e.dataset.from, to: e.dataset.to, colour: e.getAttribute("stroke") })),
      litTriangle: [...document.querySelectorAll(".triangle.lit")].filter(e => e.getAttribute("opacity") === "1").map(e => e.dataset.name),
    }));
    const flip = i <= 3 ? contract.flips[i - 1] : null;
    if (flip) {
      expect(JSON.stringify(f.labels) === JSON.stringify(flipOrder.slice(0, i)), `step ${i + 1}: the labels shown are ${f.labels}`);
      expect(f.litLabel.join() === flip.id, `step ${i + 1}: the lit label is ${f.litLabel}`);
      expect(f.litEdge.length === 1 && f.litEdge[0].interval === flip.edge && f.litEdge[0].colour.toLowerCase() === contract.edge_colours[flip.edge].hex.toLowerCase()
        && NR.edges.some(e => e.includes(f.litEdge[0].from) && e.includes(f.litEdge[0].to)), `step ${i + 1}: the lit edge is ${JSON.stringify(f.litEdge)}`);
      expect(f.litTriangle.join() === flip.target, `step ${i + 1}: the lit triad is ${f.litTriangle}`);
      console.log(`step ${i + 1}: the ${contract.edge_colours[flip.edge].name} ${flip.edge} edge ${f.litEdge[0].from}-${f.litEdge[0].to} lit and labelled ${flip.id}; ${flip.target} lit; growth ${growth.toFixed(3)}`);
    } else {
      expect(f.labels.join() === "L,R,P" && !f.litLabel.length && !f.litEdge.length && !f.litTriangle.length, `step ${i + 1}: the labels are ${f.labels}, lit ${f.litLabel} ${f.litTriangle}`);
      console.log(`step ${i + 1}: the labels L, R and P shown, none lit`);
    }
    if (shots) await p.screenshot({ path: path.join(shots, `step${i + 1}_1280x800.png`) });
  }

  // ---- 4. No scrolling -------------------------------------------------------------------------------------------
  for (const [w, h] of SIZES) {
    const q = await open(pageFile, "#neo_riemannian/1", w, h);
    for (let i = 0; i < n; i++) {
      await q.evaluate(i => LESSON.still("neo_riemannian", i), i);
      const m = await q.evaluate(() => { const e = document.scrollingElement; return { w: e.scrollWidth, h: e.scrollHeight, iw: innerWidth, ih: innerHeight }; });
      expect(m.w <= m.iw && m.h <= m.ih, `${w}x${h}, step ${i + 1}: the page needs scrolling (${m.w} by ${m.h})`);
    }
    if (shots && w !== 1280) { await q.evaluate(n => LESSON.still("neo_riemannian", n - 1), n); await q.waitForTimeout(1200); await q.screenshot({ path: path.join(shots, `last_${w}x${h}.png`) }); }
    await q.close();
  }
  console.log(`fit: every step without scrolling at ${SIZES.map(s => s.join("x")).join(", ")}`);

  // ---- 5. Played through ------------------------------------------------------------------------------------------
  const r = await open(pageFile, "#neo_riemannian/1", 1280, 800, "?speed=4");
  await r.evaluate(() => { window.__flips = []; new MutationObserver(() => { const f = document.getElementById("stage").dataset.flips; if (f && f !== window.__flips[window.__flips.length - 1]) window.__flips.push(f); }).observe(document.getElementById("stage"), { attributes: true }); });
  await r.click("#play");
  for (let t = 0; t < 120; t++) { await r.waitForTimeout(500); if (await r.evaluate(() => !LESSON.at.playing)) break; }
  const played = await r.evaluate(() => ({ flips: window.__flips, at: [LESSON.at.animatic, LESSON.at.beat] }));
  expect(played.at[1] === n - 1, `played: the page stopped at step ${played.at[1] + 1}`);
  expect(JSON.stringify(played.flips.map(x => x.split(" ").pop())) === JSON.stringify(flipOrder), `played: the flips were labelled in the order ${played.flips}`);
  console.log(`played: the flips labelled in the order ${played.flips.map(x => x.split(" ").pop()).join(", ")}, ending at step ${played.at[1] + 1} of ${n}`);

  expect(!errors.length, "page errors: " + errors.join(" | "));
  await browser.close();
  console.log(failures ? `FAIL: ${failures} failures` : "PASS: Neo_Riemannian_Flips.html opens on The tonnetz's last step, keeps exactly Do5 and its L, R and P neighbours, grows them, names each flip on its edge, and fits every window");
  process.exit(failures ? 1 : 0);
})();
