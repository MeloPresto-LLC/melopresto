// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
// Rendered-state and playback regression for mode-relative circle numerals.
"use strict";
const assert = require("node:assert/strict");
const path = require("node:path");
const fs = require("node:fs");
const { chromium } = require("playwright");
const names = ["Do", "Re", "Mi", "Fa", "So", "La", "Ti"];
const file = path.resolve(process.argv[2] || path.join(__dirname, "Two_Circles_and_the_Triads.html"));
const shots = process.argv[3];
function visible() {
  return [...document.querySelectorAll("#ring-degrees text")]
    .filter(n => n.getAttribute("opacity") === "1")
    .map(n => [n.dataset.name, Number(n.textContent)]).sort();
}
(async () => {
  const browser = await chromium.launch({ headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 1100, height: 1000 } });
    const errors = [];
    page.on("pageerror", e => errors.push(e.message));
    await page.goto("file://" + file + "?speed=40");
    await page.waitForFunction(() => window.LESSON);
    const cases = await page.evaluate(() => ["two_circles", "the_triads"].flatMap(id =>
      LESSON.scenes.animatics[id].beats.flatMap((beat, i) => {
        const tonic = beat.actions.find(a => a.do === "ring-tonic" && a.note);
        return tonic ? [{ id, i, tonic: tonic.note }] : [];
      })));
    assert.equal(cases.length, 10, "three seconds modes and seven circle triads");
    for (const c of cases) {
      const degrees = c.id === "two_circles" ? [1, 2, 3, 4, 5, 6, 7] : [1, 3, 5];
      const expected = degrees.map(d => [names[(names.indexOf(c.tonic) + d - 1) % 7], d]).sort();
      await page.evaluate(c => LESSON.still(c.id, c.i), c);
      assert.deepEqual(await page.evaluate(visible), expected, `${c.id} ${c.tonic}: seeking`);
      await page.evaluate(() => {
        window.degreeFrames = [];
        window.degreeObserver = new MutationObserver(() => {
          const frame = [...document.querySelectorAll("#ring-degrees text")]
            .filter(n => n.getAttribute("opacity") === "1")
            .map(n => [n.dataset.name, Number(n.textContent)]).sort();
          if (JSON.stringify(frame) !== JSON.stringify(degreeFrames.at(-1))) degreeFrames.push(frame);
        });
        degreeObserver.observe(document.getElementById("ring-degrees"), { subtree: true, attributes: true, childList: true });
      });
      await page.evaluate(c => LESSON.move(c.id, c.i), c);
      const frames = await page.evaluate(() => { degreeObserver.disconnect(); return degreeFrames; });
      const progression = [[], ...degrees.map((_, i) => degrees.slice(0, i + 1)
        .map(d => [names[(names.indexOf(c.tonic) + d - 1) % 7], d]).sort())];
      // move() first reconstructs the preceding beat, then starts this beat's
      // actions. Measure from this mode's reset rather than that prior frame.
      assert.ok(frames.some(f => f.length === 0), "mode clears preceding numerals");
      assert.deepEqual(frames.slice(frames.findIndex(f => f.length === 0)), progression, `${c.id} ${c.tonic}: reset and synchronized reveal`);
    }
    for (const id of ["two_circles", "the_triads"]) {
      const count = await page.evaluate(id => LESSON.scenes.animatics[id].beats.length, id);
      for (let i = 0; i < count; i++) {
        await page.evaluate(({ id, i }) => LESSON.still(id, i), { id, i });
        const onCircle = await page.evaluate(() => LESSON.state().place === "ring" && LESSON.state().ringTonic);
        if (!onCircle) assert.deepEqual(await page.evaluate(visible), [], `${id} ${i}: no stale numerals`);
      }
    }
    assert.equal(await page.locator("#arrows .scale-degree, #arrow-names .scale-degree, #buttons .scale-degree").count(), 0);
    if (shots) fs.mkdirSync(shots, { recursive: true });
    for (const viewport of [{ width: 1100, height: 1000 }, { width: 390, height: 844 }]) {
      await page.setViewportSize(viewport);
      for (const c of cases) {
        await page.evaluate(c => LESSON.still(c.id, c.i), c);
        if (shots && c.tonic === "Do") await page.screenshot({ path: path.join(shots, `${c.id}-${viewport.width}.png`), fullPage: true });
        const collisions = await page.evaluate(() => {
          const degrees = [...document.querySelectorAll("#ring-degrees text")].filter(n => n.getAttribute("opacity") === "1");
          const obstacles = [...document.querySelectorAll("#ring-notes .button, #arcs .arrow-name, #ring-indicator .indicator")];
          const hits = (a,b) => a.left < b.right && b.left < a.right && a.top < b.bottom && b.top < a.bottom;
          const stage = document.getElementById("stage").getBoundingClientRect();
          return degrees.flatMap(n => {
            const r = n.getBoundingClientRect();
            const bad = r.left < stage.left || r.right > stage.right || r.top < stage.top || r.bottom > stage.bottom;
            return bad || [...degrees.filter(m => m !== n), ...obstacles].some(m => hits(r, m.getBoundingClientRect())) ? [n.dataset.name] : [];
          });
        });
        assert.deepEqual(collisions, [], `${viewport.width}px ${c.id} ${c.tonic}: clear labels`);
      }
    }
    await page.goto("file://" + path.join(path.dirname(file), "Chord_Names.html"));
    await page.waitForFunction(() => window.LESSON);
    await page.evaluate(() => {
      for (const id of LESSON.scenes.order) for (let i = 0; i < LESSON.scenes.animatics[id].beats.length; i++) {
        LESSON.still(id, i);
        if ([...document.querySelectorAll("#ring-degrees text")].some(n => n.getAttribute("opacity") === "1")) throw Error("numerals leaked into chord names");
      }
    });
    assert.deepEqual(errors, []);
    console.log("PASS: 10 mode sequences; live reveal, seeking, reset, circle-only scope, desktop/phone clearance, unchanged chord-name circles");
  } finally { await browser.close(); }
})().catch(e => { console.error(e); process.exitCode = 1; });
