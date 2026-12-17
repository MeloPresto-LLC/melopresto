// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
//
// The playback controls every narrated animatic page shares, checked in Google Chrome.
//
// Every page shows, in this order from left to right: Play (which reads Pause while the page plays), Previous,
// "Step X of Y", Next, Start again, and Proceed. Nothing else stands among them. Next moves to the next step, Previous
// moves back, and Start again returns to step 1.
//
// Proceed (Lessons/introduction_narration/series_controls.py) is disabled when the page opens. It is enabled once the
// viewer is at the last step and that step's narration and media have ended: the check reaches the last step by Next
// and waits; then it goes back one step, presses Play, and watches every 200 ms that Proceed stays disabled while
// anything still sounds and is enabled once the last step has ended. Last, it presses Proceed and checks that the page
// named after this one in Lessons/series.json opens at its first step (the index page after the last page), and that
// it plays from step 1 by itself; a page opened any other way (here, by its address) does not play by itself.
//
// Usage: NODE_PATH=$(npm root -g) node Lessons/introduction_narration/verify_playback_controls.js <page.html>...
//        NODE_PATH=$(npm root -g) node Lessons/introduction_narration/verify_playback_controls.js --chain <first page.html>
//   --chain opens the first page and, page after page, steps to its end with Next, waits for Proceed and presses it,
//   until the index page opens; it checks that every page of the series is visited, in order. It runs in Google Chrome
//   as a viewer has it, without the flag that lets pages start sound by themselves, and reports for each page reached
//   by Proceed whether it played by itself or showed its Continue button (which it then presses, and checks that the
//   page plays). Then it opens every page with the Proceed marker where sound is refused until a click on the page:
//   each must show Continue and start on one click on it. --shots=<folder> keeps pictures.
const { chromium } = require("playwright");
const fs = require("fs");
const path = require("path");

const ORDER = ["Play", "Previous", "Step", "Next", "Start again", "Proceed"];
const SERIES = JSON.parse(fs.readFileSync(path.join(__dirname, "..", "series.json"), "utf8"));
const FILES = SERIES.pages.map((p) => p.file);
const after = (file) => { const i = FILES.indexOf(file); return i < 0 ? null : i + 1 < FILES.length ? FILES[i + 1] : SERIES.index; };

const bar = (page) => page.evaluate(() => {
  const visible = (e) => { const s = getComputedStyle(e), r = e.getBoundingClientRect(); return s.display !== "none" && s.visibility !== "hidden" && r.width > 0 && r.height > 0; };
  const play = [...document.querySelectorAll("button")].find((b) => /^(Play|Pause)$/.test(b.innerText.trim()) && visible(b));
  if (!play) return null;
  const box = play.closest(".controls") || play.parentElement;
  const items = [];
  for (const e of box.querySelectorAll("button, input, [data-step-counter]")) {
    if (!visible(e)) continue;
    const r = e.getBoundingClientRect();
    const text = e.tagName === "INPUT" ? (e.labels && e.labels[0] ? e.labels[0].innerText : "") : e.innerText;
    items.push({ tag: e.tagName.toLowerCase(), type: e.type || "", text: text.trim().replace(/\s+/g, " "), x: r.x, y: r.y + r.height / 2, disabled: !!e.disabled });
  }
  const counter = [...box.querySelectorAll("*")].find((e) => visible(e) && e.children.length === 0 && /^Step \d+ of \d+$/.test(e.innerText.trim()));
  if (counter && !items.some((i) => i.text === counter.innerText.trim())) {
    const r = counter.getBoundingClientRect();
    items.push({ tag: "counter", type: "", text: counter.innerText.trim(), x: r.x, y: r.y + r.height / 2 });
  }
  // Reading order: rows from top to bottom (by each control's vertical centre), then left to right within a row.
  items.sort((a, b) => (Math.abs(a.y - b.y) > 12 ? a.y - b.y : a.x - b.x));
  return items;
});
const count = async (page) => { const c = ((await bar(page)) || []).find((i) => i.tag === "counter"); return c ? c.text.match(/^Step (\d+) of (\d+)$/).slice(1).map(Number) : null; };
const button = (page, name) => page.locator(".controls button", { hasText: new RegExp(`^${name}$`) }).first();
// Whether sound is heard: a media element of the page or of a page it hosts plays, or the Web Audio of a Jammer lesson
// runs and sounds.
const audible = (page) => page.evaluate(() => {
  const frames = [...document.querySelectorAll("iframe")].map((f) => f.contentWindow).filter(Boolean);
  const hosted = frames.some((w) => [...(w.__MELO_MEDIA__ || []), ...w.document.querySelectorAll("audio, video")].some((m) => !m.loop && !m.paused && !m.ended && !m.muted));
  const web = !!(window.LESSON && window.LESSON.sound.context && window.LESSON.sound.context.state === "running" && window.LESSON.sound.playing.length > 0);
  return window.MELO_SERIES.sounding() || hosted || web;
});
// A hosted sentence can be refused even when the parent passes its silent autoplay probe.
// Exercise the accepted explicit retry button, then still require actual playback below.
async function retryNarration(page) {
  for (const frame of page.frames()) {
    const retry = frame.getByRole("button", { name: "Play narration", exact: true });
    if (await retry.isVisible()) { await retry.click(); return true; }
  }
  return false;
}
const state = (page) => page.evaluate(() => ({ last: window.MELO_SERIES.atLast(), busy: window.MELO_SERIES.busy(), enabled: window.MELO_SERIES.enabled(),
  next: !!document.getElementById("next") && document.getElementById("next").disabled }));

// Next until the page is at its last step (a page of several lessons counts each lesson's steps from 1).
async function toEnd(page) {
  for (let i = 0; i < 400; i++) {
    const s = await state(page);
    if (s.last) return true;
    await button(page, "Next").click(); await page.waitForTimeout(120);
  }
  return false;
}
// Wait until Proceed is enabled; fail if it is enabled while the page is not at its end or still sounds.
async function waitForProceed(page, seconds, errors, how) {
  const until = Date.now() + seconds * 1000;
  while (Date.now() < until) {
    const s = await state(page);
    if (s.enabled && (!s.last || s.busy)) { errors.push(`${how}: Proceed was enabled while ${!s.last ? "the page was not at its last step" : "the page still sounded"}`); return false; }
    if (s.enabled) return true;
    await page.waitForTimeout(200);
  }
  errors.push(`${how}: Proceed was not enabled within ${seconds} s of the last step`);
  return false;
}

async function check(browser, file, viewport, proceed) {
  const page = await browser.newPage({ viewport });
  const errors = [];
  page.on("pageerror", (e) => errors.push(`page error: ${e.message}`));
  await page.goto("file://" + path.resolve(file));
  await page.waitForTimeout(1200);
  const items = await bar(page);
  if (!items) return [`${viewport.width}x${viewport.height}: no visible Play button`];
  // Opened by its address, not by Proceed: the page waits for Play.
  const opened = await page.evaluate(() => ({ arrived: window.MELO_SERIES.arrived, cover: !!document.getElementById("melo-continue") }));
  const playItem = items.find((i) => /^(Play|Pause)$/.test(i.text));
  if (opened.arrived || opened.cover || (playItem && playItem.text !== "Play")) errors.push(`opened by its address, the page does not wait for Play (${JSON.stringify({ ...opened, play: playItem && playItem.text })})`);
  const label = (i) => (i.tag === "counter" ? "Step" : i.text);
  if (JSON.stringify(items.map(label)) !== JSON.stringify(ORDER)) errors.push(`controls read ${JSON.stringify(items.map((i) => i.text))}; they must be ${JSON.stringify(ORDER).replace('"Step"', '"Step X of Y"')}`);
  const proceedItem = items.find((i) => i.text === "Proceed");
  if (proceedItem && !proceedItem.disabled) errors.push("Proceed is enabled when the page opens");
  const first = await count(page);
  if (!first) { await page.close(); return errors.map((e) => `${viewport.width}x${viewport.height}: ${e}`); }
  if (first[0] !== 1) errors.push(`the page opens on step ${first[0]}, not step 1`);
  if (first[1] > 1) {
    await button(page, "Next").click(); await page.waitForTimeout(400);
    const next = await count(page);
    if (next[0] !== 2) errors.push(`Next went from step 1 to step ${next[0]}`);
    await button(page, "Previous").click(); await page.waitForTimeout(400);
    const back = await count(page);
    if (back[0] !== 1) errors.push(`Previous went from step 2 to step ${back[0]}`);
    await button(page, "Next").click(); await page.waitForTimeout(300);
    await button(page, "Next").click(); await page.waitForTimeout(300);
  }
  await button(page, "Start again").click(); await page.waitForTimeout(600);
  const restarted = await count(page);
  if (restarted[0] !== 1) errors.push(`Start again went to step ${restarted[0]}`);
  const playLabel = async () => (await bar(page)).find((i) => /^(Play|Pause)$/.test(i.text)).text;
  if ((await playLabel()) === "Pause") { await button(page, "Pause").click(); await page.waitForTimeout(400); }
  await button(page, "Play").click(); await page.waitForTimeout(800);
  if ((await playLabel()) !== "Pause") errors.push("Play does not read Pause while the page plays");
  await button(page, "Pause").click(); await page.waitForTimeout(500);
  if ((await playLabel()) !== "Play") errors.push("Pause does not read Play again once the page stops");
  if ((await state(page)).enabled) errors.push("Proceed is enabled before the last step");

  if (proceed) {
    // By Next: the last step, then its end.
    if (!(await toEnd(page))) errors.push("Next never reached the last step");
    else await waitForProceed(page, 240, errors, "by Next");
    // By Play: from the step before the last, played to the end.
    await button(page, "Previous").click(); await page.waitForTimeout(300);
    if ((await state(page)).enabled) errors.push("Proceed stays enabled after Previous left the last step");
    if ((await playLabel()) === "Pause") { await button(page, "Pause").click(); await page.waitForTimeout(300); }
    await button(page, "Play").click(); await page.waitForTimeout(300);
    let sawLastBusy = false;
    const until = Date.now() + 300 * 1000;
    while (Date.now() < until) {
      const s = await state(page);
      if (s.enabled && (!s.last || s.busy)) { errors.push(`by Play: Proceed was enabled while ${!s.last ? "the page was not at its last step" : "the page still sounded"}`); break; }
      if (s.last && s.busy) sawLastBusy = true;
      if (s.enabled) break;
      await page.waitForTimeout(200);
    }
    const ended = await state(page);
    if (!ended.enabled) errors.push("by Play: Proceed was not enabled after the last step ended");
    if (!sawLastBusy) errors.push("by Play: the last step was never seen playing");
    // Proceed opens the next page at its first step.
    const want = after(path.basename(file));
    if (!want) errors.push(`${path.basename(file)} is not in series.json`);
    else if (ended.enabled) {
      try { await Promise.all([page.waitForNavigation({ timeout: 15000 }), button(page, "Proceed").click()]); }
      catch (e) { errors.push(`Proceed did not open ${want}: ${e.message.split("\n")[0]}`); }
      await page.waitForTimeout(1200);
      const landed = decodeURIComponent(new URL(page.url()).pathname);
      if (path.basename(landed) !== want) errors.push(`Proceed opened ${path.basename(landed)}, not ${want}`);
      else if (want !== SERIES.index) {
        const c = await count(page);
        if (!c || c[0] !== 1) errors.push(`Proceed opened ${want} at ${c ? "step " + c[0] : "no step"}, not step 1`);
        // Opened by Proceed, the page plays from step 1 by itself (this browser lets pages start sound by themselves).
        await page.waitForFunction(() => window.MELO_SERIES && window.MELO_SERIES.autoplay !== null, null, { timeout: 15000 }).catch(() => {});
        await page.waitForTimeout(800);
        const landed = await page.evaluate(() => ({ arrived: window.MELO_SERIES.arrived, autoplay: window.MELO_SERIES.autoplay, busy: window.MELO_SERIES.busy(), search: location.search }));
        const label = ((await bar(page)) || []).find((i) => /^(Play|Pause)$/.test(i.text));
        if (!landed.arrived || landed.autoplay !== "played" || !label || label.text !== "Pause" || !landed.busy) errors.push(`opened by Proceed, ${want} does not play by itself (${JSON.stringify({ ...landed, play: label && label.text })})`);
        if (landed.search) errors.push(`${want} keeps the marker ${landed.search} in its address`);
      }
    }
  }
  await page.close();
  return errors.map((e) => `${viewport.width}x${viewport.height}: ${e}`);
}

async function chain(browser, file) {
  const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
  const errors = [], visited = [], outcomes = [], drafts = [], narrationRetries = [];
  page.on("pageerror", (e) => errors.push(`page error on ${path.basename(page.url())}: ${e.message}`));
  await page.goto("file://" + path.resolve(file));
  for (let n = 0; n <= FILES.length; n++) {
    await page.waitForTimeout(1200);
    const name = path.basename(decodeURIComponent(new URL(page.url()).pathname));
    visited.push(name);
    if (name === SERIES.index) break;
    const c = await count(page);
    if (!c || c[0] !== 1) { errors.push(`${name} opened at ${c ? "step " + c[0] : "no step"}, not step 1`); break; }
    // Reached by Proceed (every page but the first): it plays by itself, or shows Continue, which starts it.
    let arrival = "opened by its address";
    if (n > 0) {
      await page.waitForFunction(() => window.MELO_SERIES && window.MELO_SERIES.autoplay !== null, null, { timeout: 15000 }).catch(() => {});
      const how = await page.evaluate(() => window.MELO_SERIES.autoplay);
      if (how === "continue") {
        const cover = await page.$("#melo-continue button");
        if (!cover) { errors.push(`${name}: Chrome refused sound and no Continue button shows`); break; }
        await cover.click();
      } else if (how !== "played") { errors.push(`${name}: reached by Proceed, it neither played nor asked to continue (${how})`); break; }
      // Heard within 6 s of arriving (a page may show its first picture a moment before its first sound).
      let heard = false, retried = false;
      for (let k = 0; k < 30 && !heard; k++) {
        await page.waitForTimeout(200);
        if (!retried) retried = await retryNarration(page);
        heard = await audible(page);
      }
      if (retried) narrationRetries.push(name);
      // A page that carries no sound yet (a draft without recordings) is not asked to be heard.
      const silent = await page.evaluate(() => !document.documentElement.outerHTML.includes("data:audio"));
      if (!heard && !silent) errors.push(`${name}: reached by Proceed (${how}), nothing is heard within 6 s`);
      if (silent) drafts.push(name);
      const playing = await page.evaluate(() => ({ busy: window.MELO_SERIES.busy(), cover: !!document.getElementById("melo-continue") }));
      const label = ((await bar(page)) || []).find((i) => /^(Play|Pause)$/.test(i.text));
      if (!playing.busy || playing.cover || !label || label.text !== "Pause") { errors.push(`${name}: reached by Proceed (${how}), it does not play from step 1 (${JSON.stringify({ ...playing, play: label && label.text })})`); break; }
      arrival = retried ? "Chrome refused hosted narration; Play narration pressed, then it played" : how === "played" ? "played by itself" : "Chrome refused; Continue pressed, then it played";
      outcomes.push(how);
      await button(page, "Pause").click(); await page.waitForTimeout(300);
    } else {
      const first = await page.evaluate(() => ({ arrived: window.MELO_SERIES.arrived, busy: window.MELO_SERIES.busy() }));
      if (first.arrived || first.busy) errors.push(`${name}, opened by its address, plays by itself`);
    }
    const started = Date.now();
    if (!(await toEnd(page))) { errors.push(`${name}: Next never reached the last step`); break; }
    if (!(await waitForProceed(page, 240, errors, name))) break;
    console.log(`  ${name}: ${arrival}; last step reached by Next; Proceed enabled ${((Date.now() - started) / 1000).toFixed(1)} s after the first Next`);
    try { await Promise.all([page.waitForNavigation({ timeout: 15000 }), button(page, "Proceed").click()]); }
    catch (e) { errors.push(`${name}: Proceed did not open the next page: ${e.message.split("\n")[0]}`); break; }
  }
  const want = [...FILES, SERIES.index];
  if (JSON.stringify(visited) !== JSON.stringify(want)) errors.push(`visited ${JSON.stringify(visited)}; the series is ${JSON.stringify(want)}`);
  await page.close();
  return { errors, visited, outcomes, drafts, narrationRetries };
}

(async () => {
  const args = process.argv.slice(2);
  if (!args.length) { console.error("name the pages to check"); process.exit(2); }
  const browser = await chromium.launch({ channel: "chrome", args: ["--autoplay-policy=no-user-gesture-required"] });
  let failed = 0;
  if (args[0] === "--chain") {
    // Google Chrome as a viewer has it: a window on the screen (muted here), and no flag that lets pages start sound by
    // themselves.
    const shots = args.filter((a) => a.startsWith("--shots=")).map((a) => a.slice(8));
    const real = await chromium.launch({ channel: "chrome", headless: false, args: ["--mute-audio"] });
    const { errors, visited, outcomes, drafts, narrationRetries } = await chain(real, args[1]);
    // Each page is then opened with the Proceed marker in a Chrome that refuses it sound until a click on the page (as
    // Chrome may when the page is reached without a click): its media will not play until a real click. It must show
    // Continue, and one click on Continue must start it, heard.
    let covered = 0;
    for (const file of FILES) {
      const fresh = await real.newContext({ viewport: { width: 1280, height: 800 } });
      await fresh.addInitScript(() => {
        // A click on the page lets it, and the same-origin frames it hosts with allow="autoplay", start sound.
        const play = HTMLMediaElement.prototype.play;
        document.addEventListener("click", (e) => { if (e.isTrusted) window.__meloClicked = true; }, true);
        const clicked = () => !!(window.__meloClicked || (window.top !== window && window.top.__meloClicked));
        HTMLMediaElement.prototype.play = function (...a) { return clicked() ? play.apply(this, a) : Promise.reject(new DOMException("refused until a click", "NotAllowedError")); };
      });
      const page = await fresh.newPage();
      await page.goto("file://" + path.join(path.dirname(path.resolve(args[1])), file) + "?proceed=1");
      await page.waitForFunction(() => window.MELO_SERIES && window.MELO_SERIES.autoplay !== null, null, { timeout: 15000 }).catch(() => {});
      const how = await page.evaluate(() => window.MELO_SERIES.autoplay);
      const cover = await page.$("#melo-continue button");
      if (how !== "continue" || !cover || (await cover.innerText()).trim() !== "Continue") { errors.push(`${file}: opened by Proceed without a click, it shows no Continue button (${how})`); await fresh.close(); continue; }
      const label = ((await bar(page)) || []).find((i) => /^(Play|Pause)$/.test(i.text));
      if (!label || label.text !== "Play") errors.push(`${file}: it plays before Continue is pressed`);
      if (shots.length) await page.screenshot({ path: path.join(shots[0], `continue_${file.replace(".html", "")}.png`) }).catch(() => {});
      await cover.click();
      let heard = false;
      for (let k = 0; k < 30 && !heard; k++) { await page.waitForTimeout(200); heard = await audible(page); }
      const after = await page.evaluate(() => ({ busy: window.MELO_SERIES.busy(), cover: !!document.getElementById("melo-continue"), silent: !document.documentElement.outerHTML.includes("data:audio") }));
      if (after.cover || !after.busy || (!heard && !after.silent)) errors.push(`${file}: Continue does not start the page (${JSON.stringify({ heard, ...after })})`);
      else covered++;
      await fresh.close();
    }
    await real.close();
    const played = outcomes.filter((o) => o === "played").length;
    if (errors.length) { failed++; console.log("FAIL chain\n  " + errors.join("\n  ")); }
    else console.log(`PASS chain: Proceed carried the viewer through all ${visited.length - 1} pages, in series order, to ${SERIES.index}; of the ${outcomes.length} pages reached by Proceed, ${played} passed the parent autoplay probe and ${outcomes.length - played} showed Continue; ${narrationRetries.length} used the visible Play narration retry, in Google Chrome without the autoplay flag, in a window; each was heard within 6 s${drafts.length ? ` (not asked of ${drafts.join(" and ")}, which carry no sound yet)` : ""}; opened with the marker where sound is refused until a click, all ${covered} pages showed Continue and started on one click`);
  } else {
    for (const file of args) {
      const errors = [];
      for (const viewport of [{ width: 1280, height: 800 }, { width: 360, height: 740 }, { width: 740, height: 360 }]) errors.push(...(await check(browser, file, viewport, viewport.width === 1280)));
      if (errors.length) { failed++; console.log(`FAIL ${path.basename(file)}\n  ` + errors.join("\n  ")); }
      else console.log(`PASS ${path.basename(file)}: Play/Pause, Previous, Step X of Y, Next, Start again, Proceed, in that order, at 1280x800, 360x740 and 740x360; Proceed disabled at first, enabled once the last step has ended (by Next and by Play), and opens ${after(path.basename(file))} at its first step, playing by itself; opened by its address it waits for Play`);
    }
  }
  await browser.close();
  process.exit(failed ? 1 : 0);
})();
