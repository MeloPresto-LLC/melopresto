// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { chromium } = require("playwright");
const folder = path.resolve(process.argv[2]);
const shots = process.argv[3];
const series = JSON.parse(fs.readFileSync(path.join(__dirname, "../series.json"), "utf8"));
(async () => {
  const browser = await chromium.launch({ headless: true });
  try {
    if (shots) fs.mkdirSync(shots, { recursive: true });
    const context = await browser.newContext({ viewport: { width: 390, height: 844 } });
    const errors = [];
    for (const file of ["Two_Circles_and_the_Triads.html", ...series.pages.map(p => p.file).filter(f => f !== "Two_Circles_and_the_Triads.html")]) {
      const page = await context.newPage();
      page.on("pageerror", e => errors.push(`${file}: ${e.message}`));
      await page.goto("file://" + path.join(folder, file));
      for (const frame of page.frames()) {
        const notices = await frame.locator("#credit, #note").evaluateAll(nodes => nodes.map(n => ({ id: n.id, display: getComputedStyle(n).display, height: n.getBoundingClientRect().height })));
        assert.ok(notices.every(n => n.display === "none" && n.height === 0), `${file}: credits/notices still occupy screen space: ${JSON.stringify(notices)}`);
        // Dynamic media code may remove hidden; the series rule must still hold.
        await frame.locator("#credit, #note").evaluateAll(nodes => nodes.forEach(n => { n.hidden = false; n.style.visibility = "visible"; n.style.opacity = "1"; }));
        assert.ok(await frame.locator("#credit, #note").evaluateAll(nodes => nodes.every(n => getComputedStyle(n).display === "none")), `${file}: dynamic credit reappeared`);
      }
      if (file === "Two_Circles_and_the_Triads.html" && shots) {
        await page.evaluate(() => LESSON.still("the_triads", 2));
        await page.screenshot({ path: path.join(shots, "circle-without-footer.png"), fullPage: true });
      }
      await page.close();
    }
    const page = await context.newPage();
    await page.goto("file://" + path.join(folder, series.index));
    assert.equal(await page.getByRole("link", { name: "Credits", exact: true }).count(), 1);
    await page.getByRole("link", { name: "Credits", exact: true }).click();
    assert.equal(await page.title(), "Animatics — Credits");
    for (const text of ["digifishmusic", "Creative Commons Attribution 4.0", "No endorsement", "Jim Plamondon", "CC BY-SA 4.0", "Piers Titus van der Torren", "John Moriarty", "Steven Sutipen", "Fragile Cultures", "Janata Lab"]) {
      assert.ok((await page.locator("main").innerText()).includes(text), `missing attribution: ${text}`);
    }
    assert.equal(await page.locator('main a[href^="https://"]').count(), 9, "all original source and licence links");
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), "credits fit the phone width");
    if (shots) await page.screenshot({ path: path.join(shots, "credits-phone.png"), fullPage: true });
    await page.getByRole("link", { name: "Back to animatics" }).click();
    assert.equal(await page.title(), series.title);
    assert.deepEqual(errors, []);
    console.log(`PASS: ${series.pages.length} animatics and their frames have no visible credit/notice regions; Credits navigation, attribution text, nine source/licence links, and phone layout pass`);
  } finally { await browser.close(); }
})().catch(e => { console.error(e); process.exitCode = 1; });
