// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
// Loads Crescent_Clef_SATB.html headless, checks its stages, and draws the finished open SATB system and the lead
// sheet at the scale of MeloPresto Score's PNG exports, for compare_with_score.py to set beside them.
//   NODE_PATH=$(npm root -g) node Lessons/crescent_clef_satb/verify_page.js <page> <directory for pictures> <pixels per inch of the PNG exports>
const { chromium } = require("playwright");
const [file, out, dpi] = process.argv.slice(2);
const failures = [], expect = (ok, message) => { if (!ok) failures.push(message); };
(async () => {
  require("fs").mkdirSync(out, { recursive: true });
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1400, height: 900 }, deviceScaleFactor: 1 });
  const problems = []; page.on("pageerror", e => problems.push(String(e))); page.on("console", m => { if (m.type() === "error") problems.push(m.text()); });
  await page.goto("file://" + require("path").resolve(file));
  await page.waitForFunction(() => window.CLEF);
  const facts = await page.evaluate(() => CLEF.facts), stages = await page.evaluate(() => CLEF.stages);
  // MeloPresto Score's page is 1200 units to the inch.
  const scale = Number(dpi) / 1200;
  const measure = () => page.evaluate(() => {
    const y = node => new DOMMatrix(getComputedStyle(node).transform).m42, shown = node => Number(getComputedStyle(node).opacity) > 0.99;
    return {
      parts: CLEF.facts.parts.map(p => { const g = document.getElementById("part-" + p.letter); return { letter: p.letter, shift: y(g), clef: shown(g.querySelector(".own-clef")), name: shown(g.querySelector(".own-name")), time: shown(g.querySelector(".own-time")), notes: shown(g.querySelector(".own-notes")), shown: shown(g) }; }),
      shared: [...document.querySelectorAll(".shared-clef")].filter(shown).map(n => n.id), sharedNotes: [...document.querySelectorAll(".shared-notes")].filter(shown).map(n => n.id), system: shown(document.getElementById("system")), spines: shown(document.getElementById("spines")), lead: shown(document.getElementById("lead")), phone: shown(document.getElementById("phone")),
    };
  });
  const letters = facts.parts.map(p => p.letter).join("");
  for (let i = 0; i < stages.length; i++) {
    await page.evaluate(k => CLEF.still(k), i);
    await page.waitForTimeout(150);
    const m = await measure(), s = stages[i], done = s.lifted === facts.parts.length - 1, where = `step ${i + 1}`;
    m.parts.forEach((p, k) => {
      const own = k < s.lifted || done, part = facts.parts[k];
      expect(Math.abs(p.shift - (own ? 0 : part.lift)) < 0.01, `${where}: ${part.name} is not ${own ? "on its own staff" : "at its place on the shared staff"}`);
      expect(p.clef === own && p.name === own, `${where}: ${part.name}'s own clef and name are ${own ? "hidden" : "shown on the shared staff"}`);
      expect(p.notes === own, `${where}: ${part.name}'s own stems and beams are ${own ? "hidden" : "shown on the shared staff"}`);
    });
    expect(JSON.stringify(m.shared) === JSON.stringify(done ? [] : ["clef-" + letters.slice(s.lifted)]), `${where}: the clef of the shared staff is ${m.shared.join(", ") || "none"}`);
    expect(JSON.stringify(m.sharedNotes) === JSON.stringify(done ? [] : ["notes-" + letters.slice(s.lifted)]), `${where}: the notes of the shared staff are ${m.sharedNotes.join(", ") || "none"}`);
    expect(m.phone === !!s.lead, `${where}: the phone is ${m.phone ? "shown" : "hidden"}`);
    expect(m.system === (done && !s.lead) && m.spines === !done && m.lead === !!s.lead, `${where}: the lines that join the staves, or the lead sheet, are shown at the wrong step`);
    await (await page.$("#stage")).screenshot({ path: `${out}/step_${i + 1}.png` });
  }
  // On the shared staff each part's Do-line lies a whole number of octaves from the lowest part's.
  facts.parts.forEach(p => expect(Number.isFinite(p.lift) && p.lift >= 0, `${p.name} has no place on the shared staff`));
  // The phone that plays along with the lead sheet: at the middle of every note and chord of the lead sheet, the lit
  // note-buttons are the notes sounding then, each on the screen; and nothing is lit once the sound stops.
  await page.evaluate(k => CLEF.still(k), stages.length - 1);
  await page.waitForTimeout(150);
  const pane = facts.phone.pane, onScreen = new Map(pane.cells.map(c => [c.label, Math.abs(c.cx) < pane.width / 2 && Math.abs(c.cy) < pane.height / 2]));
  let moments = 0;
  for (const event of facts.sounding) {
    const t = (event.from + event.to) / 2 * 60 / facts.music.tempo;
    const want = [...new Set(facts.sounding.filter(e => t >= e.from * 60 / facts.music.tempo && t < e.to * 60 / facts.music.tempo - 0.07).flatMap(e => e.notes))].sort();
    const lit = await page.evaluate(at => { CLEF.pressAt(at); return [...document.querySelectorAll("#phone .cell.pressed")].map(n => n.dataset.note).sort(); }, t);
    expect(JSON.stringify(lit) === JSON.stringify(want), `at ${t.toFixed(2)} s the phone lights ${lit.join(" ")} and the lead sheet sounds ${want.join(" ")}`);
    expect(event.notes.every(label => lit.includes(label)), `at ${t.toFixed(2)} s the phone does not light ${event.notes.join(" ")}`);
    expect(lit.every(label => onScreen.get(label) === true), `at ${t.toFixed(2)} s a lit note-button is not on the phone's screen: ${lit.join(" ")}`);
    moments += 1;
  }
  await page.evaluate(at => CLEF.pressAt(at), 4.5 * 60 / facts.music.tempo);
  await (await page.$("#stage")).screenshot({ path: `${out}/lead_with_phone.png` });
  expect((await page.evaluate(() => { CLEF.pressAt(null); return document.querySelectorAll("#phone .cell.pressed").length; })) === 0, "note-buttons stay lit after the sound stops");
  expect(facts.phone.anchors.includes(facts.phone.anchor.label), "the phone's view anchor is not one the Kernel gave");
  console.log(`phone: ${pane.cells.length} note-buttons with ${facts.phone.anchor.label} at the center (the Kernel's view anchors for the lead sheet: ${facts.phone.anchors.join(", ")}); lit as the lead sheet sounds at ${moments} moments`);
  // The finished system and the lead sheet, drawn at the PNG exports' scale over MeloPresto Score's whole page.
  for (const [name, index, view] of [["satb", stages.findIndex(s => s.lifted === facts.parts.length - 1 && !s.lead), facts.view], ["lead", stages.findIndex(s => s.lead), null]]) {
    await page.evaluate(k => CLEF.still(k), index);
    const box = await page.evaluate(([v, k, shift]) => {
      const svg = document.getElementById("stage"), view = v || [0, -shift, 20400, 6000 + 0];
      svg.setAttribute("viewBox", view.join(" ")); svg.style.width = view[2] * k + "px"; svg.style.height = view[3] * k + "px"; svg.style.border = "0"; svg.style.borderRadius = "0";
      document.getElementById("cursor").style.display = "none"; document.getElementById("phone").style.display = "none";   // the phone is not part of MeloPresto Score's page
      return view;
    }, [view, scale, facts.lead_shift]);
    await page.waitForTimeout(200);
    await (await page.$("#stage")).screenshot({ path: `${out}/${name}_page.png` });
  }
  // On a phone's screen, upright and sideways, the whole page is seen without scrolling, at every step.
  for (const [name, width, height] of [["upright", 360, 740], ["sideways", 740, 360]]) {
    const phonePage = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
    await phonePage.goto("file://" + require("path").resolve(file));
    await phonePage.waitForFunction(() => window.CLEF);
    let worst = { wide: 0, tall: 0 };
    for (let i = 0; i < stages.length; i++) {
      await phonePage.evaluate(k => CLEF.still(k), i);
      await phonePage.waitForTimeout(150);
      const seen = await phonePage.evaluate(() => ({ wide: document.documentElement.scrollWidth, tall: document.documentElement.scrollHeight, w: innerWidth, h: innerHeight, bottom: document.getElementById("note").getBoundingClientRect().bottom, picture: document.getElementById("stage").getBoundingClientRect().height }));
      expect(seen.wide <= seen.w && seen.tall <= seen.h && seen.bottom <= seen.h, `on a phone held ${name} (${width} by ${height}) step ${i + 1} must be scrolled: it is ${seen.wide} by ${seen.tall}`);
      if (seen.tall >= worst.tall) worst = seen;
      if (i === stages.length - 1) await phonePage.screenshot({ path: `${out}/phone_${name}_lead.png` });
    }
    console.log(`phone held ${name} (${width} by ${height}): the page is at most ${worst.wide} by ${worst.tall} at every step, no scrolling; the picture is ${worst.picture.toFixed(0)} pixels tall`);
    await phonePage.close();
  }
  expect(problems.length === 0, "page errors: " + problems.join("; "));
  await browser.close();
  // ---- The narrated play-through, in Google Chrome ----------------------------------------------------------------
  // Each step's sentence is said while its parts lift; at the four parts sung, and at the lead sheet, the sentences are
  // said first and the recording then plays. No two sounds overlap.
  const wanted = ["clef.stack", "clef.soprano", "clef.alto", "clef.tenor", "clef.sung", "clef.lead", "clef.phone"];
  expect(JSON.stringify(Object.keys(facts.spoken || {})) === JSON.stringify(wanted), `the page carries the narration of ${Object.keys(facts.spoken || {}).join(", ") || "nothing"}`);
  const { playThrough, report } = require("./narration_check.js");
  const result = await playThrough(file, { probe: "CLEF" });
  failures.push(...result.failures);
  const saidOrder = result.steps.filter(st => st.say).map(st => st.say);
  expect(JSON.stringify(saidOrder) === JSON.stringify(wanted), `the sentences are said in the order ${saidOrder.join(", ")}`);
  for (const key of ["satb", "lead"]) {
    const heard = result.sounds.find(x => x.name === "sound:" + key);
    expect(!!heard && heard.complete, `the recording ${key} is not played to its end`);
  }
  // The lead sheet's two sentences are said back to back.
  const lead = result.steps.find(st => st.say === "clef.lead"), phoneSaid = result.steps.find(st => st.say === "clef.phone");
  expect(lead && phoneSaid && lead.voice && phoneSaid.voice && phoneSaid.voice[0] - lead.voice[1] < 0.3, "the lead sheet's two sentences are not said back to back");
  console.log(report(result, "Crescent clef"));
  if (failures.length) { for (const failure of [...new Set(failures)].slice(0, 20)) console.log("FAIL: " + failure); process.exit(1); }
  console.log(`PASS: ${stages.length} steps; parts lie ${facts.parts.map(p => `${p.name} ${p.lift.toFixed(0)}`).join(", ")} units down on the shared staff`);
})();
