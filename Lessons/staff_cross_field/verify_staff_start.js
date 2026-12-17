// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
// Run against the built two-part page. Both the direct Play and the series'
// Proceed entry must actually start the first spoken sentence in the staff frame.
const assert = require("node:assert/strict");
const { pathToFileURL } = require("node:url");
const { resolve } = require("node:path");
const { chromium } = require("playwright");

async function check(browser, url, proceed, rejectFirst) {
  const page = await browser.newPage();
  try {
    if (rejectFirst) await page.addInitScript(() => {
      const play = HTMLMediaElement.prototype.play;
      let blocked = false;
      HTMLMediaElement.prototype.play = function () {
        if (!blocked && this === window.STAFF_ACROSS?.voice["5-edo"]) {
          blocked = true;
          return Promise.reject(new DOMException("First sentence blocked", "NotAllowedError"));
        }
        return play.call(this);
      };
    });
    await page.goto(url + (proceed ? "?proceed=1" : ""));
    if (!proceed) await page.locator("#play").click();
    const staff = page.frame({ name: "staff" });
    if (rejectFirst) {
      const retry = staff.getByRole("button", { name: "Play narration", exact: true });
      await retry.waitFor({ timeout: 5000 });
      assert.equal(await staff.evaluate(() => STAFF_ACROSS.log.some(e => e.what === "start")), false);
      assert.equal(await staff.evaluate(() => STAFF_ACROSS.state().stage), 0);
      await retry.click();
    }
    await staff.waitForFunction(() => {
      const voice = STAFF_ACROSS.voice["5-edo"];
      return !voice.muted && !voice.paused && voice.currentTime > 0.1;
    }, null, { timeout: 5000 });
    assert.equal(await staff.evaluate(() => STAFF_ACROSS.log.find(e => e.what === "start").name), "voice:5-edo");
    console.log("PASS", proceed ? "Proceed" : "Play", rejectFirst ? "with first narration refused and retried" : "on first attempt");
  } finally {
    await page.close();
  }
}

(async () => {
  const browser = await chromium.launch({ args: ["--autoplay-policy=no-user-gesture-required"] });
  try {
    const url = pathToFileURL(resolve(process.argv[2])).href;
    for (const proceed of [false, true])
      for (const rejectFirst of [false, true])
        await check(browser, url, proceed, rejectFirst);
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
