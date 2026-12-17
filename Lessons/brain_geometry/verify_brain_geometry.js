// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
// Loads Brain_Geometry.html headless (in Google Chrome, which decodes H.264 and AAC) and steps through every sentence,
// checking what each step shows: the caption is captions.txt's sentence; the paper's title, authors and journal, then
// the head with its marked area; the video, shown only at [why.ipanema] and during the cross-fade, playing its own
// frames; the cross-fade, in which the video's sound falls with its picture and reaches silence as the tonnetz reaches
// full opacity; and the tonnetz, every triad of the three collections named with the Kernel's name for it. Then it
// checks that the page needs no scrolling on a phone held upright (360 by 740) and sideways (740 by 360).
//   NODE_PATH=$(npm root -g) node Lessons/brain_geometry/verify_brain_geometry.js <page> <directory for pictures>
const { chromium } = require("playwright");
const fs = require("fs"), path = require("path");
const [file, out] = process.argv.slice(2);
const failures = [], expect = (ok, message) => { if (!ok) failures.push(message); };

// The sentences, read from captions.txt the way the builder reads them.
function captions() {
  const entries = {}; let key = null;
  for (const line of fs.readFileSync(path.join(__dirname, "captions.txt"), "utf8").split("\n")) {
    const found = line.trim().match(/^\[([a-z0-9.\-]+)\]$/);
    if (found) { key = found[1]; entries[key] = entries[key] || {}; }
    else if (key && /^(caption|spoken|instruct|title|label): /.test(line)) { const at = line.indexOf(": "); entries[key][line.slice(0, at)] = line.slice(at + 2).trim(); }
  }
  return entries;
}

const { inside: hostedFrame } = require("../introduction_narration/hosted.js");
// The page itself or, in the series page that hosts it (Staff_Across_Field_and_Brain_Geometry.html), its frame.
const inside = tab => hostedFrame(tab, "brain");

(async () => {
  fs.mkdirSync(out, { recursive: true });
  const said = captions();
  const browser = await chromium.launch({ channel: "chrome", args: ["--autoplay-policy=no-user-gesture-required"] });
  const tab = await browser.newPage({ viewport: { width: 1280, height: 900 }, deviceScaleFactor: 1.5 });
  const problems = []; tab.on("pageerror", e => problems.push(String(e))); tab.on("console", m => { if (m.type() === "error") problems.push(m.text()); });
  await tab.goto("file://" + path.resolve(file));
  const page = await inside(tab);
  await page.waitForFunction(() => window.BRAIN);
  await page.waitForFunction(() => document.getElementById("clip").readyState >= 1, null, { timeout: 20000 }).catch(() => {});
  const facts = await page.evaluate(() => BRAIN.facts), keys = facts.steps.map(s => s.key), lengths = await page.evaluate(() => [0, 1, 2, 3].map(k => BRAIN.lengthOf(k)));
  const spoken = k => (facts.narration[keys[k]] || { seconds: 0 }).seconds, DIP = await page.evaluate(() => BRAIN.DIP);
  const under = (t, s) => s > 0 ? DIP + (1 - DIP) * Math.min(1, Math.max(0, (t - s) / 0.4)) : 1;
  const shot = async name => (await page.$("#frame")).screenshot({ path: `${out}/${name}.png` });
  // Seek the page to a moment and wait until the video shows that frame.
  const at = async (k, t) => { await page.evaluate(([k, t]) => BRAIN.still(k, t), [k, t]); await page.waitForFunction(() => { const v = document.getElementById("clip"); return !v.seeking && v.readyState >= 2; }, null, { timeout: 10000 }).catch(() => {}); await page.waitForTimeout(60); };
  const look = () => page.evaluate(() => {
    const opacity = id => { const n = document.getElementById(id), s = getComputedStyle(n); return s.visibility === "hidden" ? 0 : Number(s.opacity); };
    const v = document.getElementById("clip");
    return { step: document.getElementById("stage").dataset.step, caption: document.getElementById("caption").textContent, count: document.getElementById("count").textContent, title: document.getElementById("title").textContent,
      paper: opacity("scene-paper"), head: opacity("scene-head"), tonnetz: opacity("scene-tonnetz"), video: opacity("clip"), credit: opacity("credit"), volume: v.volume, time: v.currentTime, duration: v.duration, ready: v.readyState };
  });
  // The video's picture: a few pixel values of the current frame, to tell frames apart.
  const frameSample = () => page.evaluate(() => { const v = document.getElementById("clip"), c = document.createElement("canvas"); c.width = 48; c.height = 38; const g = c.getContext("2d"); g.drawImage(v, 0, 0, 48, 38); const d = g.getImageData(0, 0, 48, 38).data; let s = 0; for (let i = 0; i < d.length; i += 4) s += d[i] * 3 + d[i + 1] * 5 + d[i + 2] * 7; return { sum: s, lit: [...d].some((x, i) => i % 4 !== 3 && x > 40) }; });

  // The page opens on content: the paper, with the first sentence.
  let m = await look();
  expect(m.step === "why.experiment" && m.paper === 1 && m.video === 0 && m.caption === said["why.experiment"].caption.replace(/\*\*/g, "") && m.title === said["lesson.brain"].title, "the page does not open on the paper, its title and the first sentence");
  expect(m.duration > 50 && m.ready >= 1, `the video does not load (duration ${m.duration})`);

  for (let k = 0; k < keys.length; k++) {
    const name = keys[k], end = lengths[k];
    for (const t of [0, end]) {
      await at(k, t); m = await look();
      if (said[name].caption.includes("**")) { const bold = await page.evaluate(() => [...document.querySelectorAll("#caption strong")].map(b => b.textContent)); const want = said[name].caption.split("**").filter((_, i) => i % 2); expect(JSON.stringify(bold) === JSON.stringify(want), `${name}: the bold words are ${JSON.stringify(bold)}, not ${JSON.stringify(want)}`); }
      expect(m.step === name && m.caption === said[name].caption.replace(/\*\*/g, "") && m.count === `Step ${k + 1} of ${keys.length}`, `${name} at ${t} s: the sentence or the count is not captions.txt's`);
      // The video stands only at [why.ipanema] and in the cross-fade.
      if (name === "why.experiment" || name === "why.so") expect(m.video === 0 && m.credit === 0, `${name}: the video or its credit shows`);
      // The credit stands only with the video, and fades out with it.
      expect(m.credit <= m.video && (m.video === 1 ? m.credit === 1 : true) && (m.video === 0 ? m.credit === 0 : true), `${name} at ${t} s: the credit (${m.credit}) does not show with the video (${m.video})`);
    }
    if (name === "why.experiment") {
      await at(k, 1); await shot("step_1a_why_experiment_paper");
      const words = (await page.evaluate(() => [...document.querySelectorAll("#scene-paper text")].map(t => t.textContent))).join(" ");
      expect(said["label.paper-title"].label.split(" ").every(w => words.includes(w)) && ["Janata", "Birk", "Van Horn", "Leman", "Tillmann", "Bharucha"].every(a => words.includes(a)) && words.includes(said["label.paper-journal"].label), "the paper's title, authors or journal are not typeset");
      m = await look(); expect(m.paper === 1 && m.head === 0, "the paper is not shown first");
      await at(k, end); await shot("step_1b_why_experiment_head");
      m = await look(); expect(m.paper === 0 && m.head === 1, "the head does not follow the paper");
      const head = await page.evaluate(() => ({ mark: Number(getComputedStyle(document.getElementById("brain-mark")).opacity), label: document.querySelector("#brain-label text").textContent, front: document.getElementById("ear").getBoundingClientRect().x > document.getElementById("brain-mark").getBoundingClientRect().x }));
      expect(head.mark > 0.99 && head.label === said["label.brain-area"].label && head.front, "the marked area at the front of the brain, or its name, is not shown");
    }
    if (name === "why.ipanema") {
      const samples = [];
      for (const t of [1, end / 3, (2 * end) / 3, end - 0.5]) {
        await at(k, t); m = await look();
        // The video's sound dips to DIP under the narration, and is back to full after it.
        expect(m.video === 1 && Math.abs(m.volume - under(t, spoken(k))) < 1e-6 && m.tonnetz === 0 && Math.abs(m.time - t) < 0.1, `why.ipanema at ${t.toFixed(1)} s: video ${m.video}, volume ${m.volume} (want ${under(t, spoken(k))}), time ${m.time.toFixed(2)}`);
        samples.push(await frameSample());
      }
      expect(samples.every(s => s.lit) && new Set(samples.map(s => s.sum)).size === samples.length, "why.ipanema: the video does not show changing frames");
      await at(k, end / 2); await shot("step_2_why_ipanema");
      // The credit: captions.txt's words, its link to the video's page on YouTube, opening in a new tab.
      const credit = await page.evaluate(() => { const c = document.getElementById("credit"), a = c.querySelector("a"), v = document.getElementById("clip").getBoundingClientRect(), b = c.getBoundingClientRect(); return { text: c.textContent, link: a && a.textContent, href: a && a.href, target: a && a.target, below: b.top >= v.bottom - 1, links: c.querySelectorAll("a").length }; });
      expect(credit.text === said["label.video-credit"].label && credit.link === said["label.video-credit-link"].label && credit.links === 1, `why.ipanema: the credit reads "${credit.text}"`);
      expect(credit.href === facts.video.page && credit.href === "https://www.youtube.com/watch?v=7WcViyk7noo" && credit.target === "_blank" && credit.below, `why.ipanema: the credit's link is ${credit.href} (target ${credit.target}), below the video: ${credit.below}`);
      // Clicking it opens a new tab at that address (the request is answered here with an empty page: nothing is fetched).
      await tab.context().route(/youtube\.com/, route => route.fulfill({ status: 200, contentType: "text/html", body: "<title>stub</title>" }));
      const [popup] = await Promise.all([tab.waitForEvent("popup", { timeout: 5000 }).catch(() => null), page.click("#credit a")]);
      expect(popup && popup.url().startsWith(facts.video.page), `why.ipanema: the credit's link does not open a new tab at the video's page (${popup && popup.url()})`);
      if (popup) await popup.close();
      console.log(`why.ipanema: credit "${credit.text}", its link opening ${credit.href} in a new tab`);
      console.log(`why.ipanema: the video plays ${facts.video.ipanema_seconds.toFixed(1)} s of its ${facts.video.seconds.toFixed(1)}, its frames changing, its sound at ${DIP} under the ${spoken(k).toFixed(1)} s of narration and full after it`);
    }
    if (name === "why.tonnetz") {
      const fade = facts.timing.fade, rows = [];
      for (const t of [0, fade / 4, fade / 2, (3 * fade) / 4, fade, end]) {
        await at(k, t); m = await look(); rows.push({ t, ...m });
        // The sound falls with the picture, and the two together hand over to the tonnetz.
        expect(Math.abs(m.volume - m.video * under(t, spoken(k))) < 1e-6 && Math.abs(m.video + m.tonnetz - 1) < 1e-6, `why.tonnetz at ${t} s: video ${m.video}, volume ${m.volume}, tonnetz ${m.tonnetz}`);
        // The credit fades with the video, and is gone before the tonnetz's legend, which stands in its place, comes in.
        const legend = await page.evaluate(() => Number(getComputedStyle(document.getElementById("tonnetz-legend")).opacity));
        expect(m.credit <= m.video && !(m.credit > 0 && legend > 0), `why.tonnetz at ${t} s: credit ${m.credit} and legend ${legend} stand together`);
        if (t === fade / 2) await shot("step_3a_why_tonnetz_mid_fade");
      }
      expect(rows[0].video === 1 && rows[0].tonnetz === 0 && rows[2].video > 0 && rows[2].video < 1, "why.tonnetz: the cross-fade does not start from the video");
      expect(rows[4].tonnetz === 1 && rows[4].volume === 0 && rows[4].video === 0, `why.tonnetz: at ${fade} s the tonnetz is ${rows[4].tonnetz} and the sound ${rows[4].volume}`);
      expect(rows.every((r, i) => i === 0 || r.video <= rows[i - 1].video), "why.tonnetz: the picture does not fade steadily");
      expect(fade < end, "why.tonnetz: the tonnetz is not whole before the next sentence");
      await shot("step_3b_why_tonnetz_end");
      console.log(`why.tonnetz: video and sound ${rows.map(r => r.volume.toFixed(2)).join(" → ")} while the tonnetz goes ${rows.map(r => r.tonnetz.toFixed(2)).join(" → ")}; silent and whole at ${fade} s of ${end.toFixed(1)} s`);
    }
    if (name === "why.so") {
      await shot("step_4_why_so");
      m = await look(); expect(m.tonnetz === 1, "why.so: the tonnetz is not fully in view");
      // Every triad of the three collections is named with the Kernel's name, in its collection's triangle.
      const seen = await page.evaluate(() => [...document.querySelectorAll("#triad-names .triad-name")].map(n => { const b = n.getBoundingClientRect(); return { name: n.textContent, kernel: n.dataset.name, collection: n.dataset.collection, w: b.width }; }));
      const tonnetz = facts.tonnetz, missing = [];
      for (const c of tonnetz.collections) for (const triad of c.triads) if (!seen.some(s => s.name === triad && s.collection === c.name && s.w > 0)) missing.push(`${c.name}: ${triad}`);
      expect(missing.length === 0, `why.so: triads without their Kernel name: ${missing.join("; ")}`);
      expect(seen.every(s => s.name === s.kernel) && seen.length === tonnetz.triangles.length, "why.so: a triangle is named otherwise than the Kernel names it");
      // The legend names the three collections from left to right in the order the tonnetz shows them (owner, 2026-11-27).
      const legend = await page.evaluate(() => ({ names: [...document.querySelectorAll(".legend-collection")].sort((a, b) => a.getBoundingClientRect().x - b.getBoundingClientRect().x).map(r => r.dataset.collection), order: [...new Set([...document.querySelectorAll("polygon.triangle")].map(p => p.dataset.collection))].map(name => { const xs = [...document.querySelectorAll(`polygon.triangle[data-collection="${name}"]`)].map(p => { const r = p.getBoundingClientRect(); return r.x + r.width / 2; }); return { name, x: xs.reduce((a, b) => a + b, 0) / xs.length }; }).sort((a, b) => a.x - b.x).map(t => t.name) }));
      expect(JSON.stringify([...legend.names].sort()) === JSON.stringify(tonnetz.collections.map(c => c.name).sort()) && JSON.stringify(legend.names) === JSON.stringify(legend.order), `why.so: the legend reads ${legend.names.join(", ")} from left to right, not the three collections in the tonnetz's order ${legend.order.join(", ")}`);
      const counts = await page.evaluate(() => ({ edges: document.querySelectorAll("#edges line").length, triangles: document.querySelectorAll("#triangles polygon").length }));
      expect(counts.edges === tonnetz.edges.length && counts.triangles === tonnetz.triangles.length, "why.so: edges or triangles are missing");
      console.log(`why.so: ${tonnetz.collections.map(c => `${c.name}: ${c.triads.join(", ")}`).join("; ")}: every one named, in ${seen.length} triangles`);
    }
    console.log(`${name}: "${said[name].caption.replace(/\*\*/g, "").slice(0, 60)}…" (${end.toFixed(1)} s)`);
  }
  // The controls. Play starts the page at once, spoken; Next and Previous move between steps, stopping the sound before
  // and playing on; Start again stops every sound.
  const sample = () => page.evaluate(() => BRAIN.sample());
  await page.evaluate(() => BRAIN.still(0, 0)); await page.evaluate(() => document.body.classList.remove("still"));
  const clicked = await page.evaluate(() => { document.getElementById("play").click(); return performance.now() / 1000; });
  await page.waitForTimeout(1200);
  const first = await page.evaluate(() => BRAIN.log.find(e => e.what === "voice-start"));
  expect(first && first.key === keys[0] && first.at - clicked < 1.0, `Play does not start the narration at once (${first && (first.at - clicked).toFixed(2)} s)`);
  await page.click("#next"); await page.waitForTimeout(800);
  let s1 = await sample(); m = await look();
  expect(s1.step === keys[1] && JSON.stringify(s1.voices) === JSON.stringify([keys[1]]) && s1.video && m.volume <= DIP + 1e-6, `Next does not move to [why.ipanema], speak it over the dipped video: ${JSON.stringify(s1)}`);
  await page.click("#previous"); await page.waitForTimeout(500);
  s1 = await sample();
  expect(s1.step === keys[0] && JSON.stringify(s1.voices) === JSON.stringify([keys[0]]) && !s1.video, `Previous does not move back, stop the video and speak the first step: ${JSON.stringify(s1)}`);
  await page.click("#replay"); await page.waitForTimeout(300);
  s1 = await sample();
  expect(s1.step === keys[0] && s1.voices.length === 0 && !s1.video && !s1.playing, "Start again does not stop every sound");
  expect(problems.length === 0, "page errors: " + problems.join("; "));

  // The whole page, played from Play to its end, spoken. A sample every 100 ms records what sounds and what moves.
  const fullTab = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  const fullProblems = []; fullTab.on("pageerror", e => fullProblems.push(String(e))); fullTab.on("console", x => { if (x.type() === "error") fullProblems.push(x.text()); });
  await fullTab.goto("file://" + path.resolve(file));
  const full = await inside(fullTab);
  await full.waitForFunction(() => window.BRAIN && document.getElementById("clip").readyState >= 2 && [...BRAIN.voices.values()].every(a => !a || a.readyState >= 3), null, { timeout: 20000 }).catch(() => {});
  await full.evaluate(() => { window.SAMPLES = []; setInterval(() => window.SAMPLES.push(BRAIN.sample()), 100); document.getElementById("play").click(); });
  await full.waitForFunction(() => BRAIN.log.some(e => e.what === "end"), null, { timeout: 240000, polling: 500 });
  const run = await full.evaluate(() => ({ log: BRAIN.log, samples: window.SAMPLES }));
  const t0 = run.log.find(e => e.what === "step").at, starts = keys.map(key => run.log.find(e => e.what === "step" && e.key === key)), endAt = run.log.find(e => e.what === "end").at;
  const startTimes = starts.map(e => e ? e.at - t0 : NaN);
  expect(starts.every(Boolean), "the whole page did not pass through every step");
  for (let k = 0; k < keys.length; k++) {
    if (!facts.narration[keys[k]]) continue;
    const begin = run.log.find(e => e.what === "voice-start" && e.key === keys[k]), done = run.log.find(e => e.what === "voice-end" && e.key === keys[k]);
    const next = k < keys.length - 1 ? starts[k + 1].at : endAt;
    expect(begin && begin.at - starts[k].at < 0.3, `${keys[k]}: its narration starts ${begin ? (begin.at - starts[k].at).toFixed(2) : "never"} s into the step`);
    expect(done && done.at <= next + 0.05, `${keys[k]}: its narration does not end before the step moves on`);
  }
  // No two sounds at once, except the video's own sound dipped under the narration at [why.ipanema] and [why.tonnetz].
  const clash = run.samples.filter(x => x.voices.length > 1 || (x.voice && x.videoVolume > DIP + 1e-6) || (x.voice && x.videoVolume > 0 && !["why.ipanema", "why.tonnetz"].includes(x.step)));
  expect(clash.length === 0, `sounds overlap: ${JSON.stringify(clash.slice(0, 3))}`);
  // No dead time: no stretch over 1.5 s with nothing spoken, playing or moving.
  let dead = 0, longest = 0, last = null;
  for (const x of run.samples.filter(x => x.at <= endAt)) { const still = !x.voice && !x.video && !x.moving; if (still && last !== null) { dead += x.at - last; longest = Math.max(longest, dead); } else if (!still) dead = 0; last = x.at; }
  expect(longest <= 1.5, `dead time of ${longest.toFixed(2)} s`);
  expect(fullProblems.length === 0, "page errors while playing: " + fullProblems.join("; "));
  const total = endAt - t0;
  console.log(`whole page, spoken: ${keys.map((key, k) => `[${key}] at ${startTimes[k].toFixed(1)} s`).join(", ")}; ends at ${total.toFixed(1)} s; longest stillness and silence ${longest.toFixed(2)} s; no sounds overlapping beyond the dipped video`);
  for (let k = 0; k < keys.length; k++) { const b = run.log.find(e => e.what === "voice-start" && e.key === keys[k]), d = run.log.find(e => e.what === "voice-end" && e.key === keys[k]); if (b) console.log(`  [${keys[k]}] narration ${(b.at - t0).toFixed(2)}–${(d.at - t0).toFixed(2)} s (${spoken(k).toFixed(2)} s recorded)`); }
  await fullTab.close();

  // On a phone's screen, upright and sideways, the whole page is seen without scrolling, at every step.
  for (const [name, width, height] of [["upright", 360, 740], ["sideways", 740, 360]]) {
    const phoneTab = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
    phoneTab.on("pageerror", e => problems.push(String(e)));
    await phoneTab.goto("file://" + path.resolve(file));
    const phone = await hostedFrame(phoneTab, "brain", { controls: false });
    await phone.waitForFunction(() => window.BRAIN);
    let worst = { wide: 0, tall: 0, bottom: 0 };
    for (let k = 0; k < keys.length; k++) {
      await phone.evaluate(([k, t]) => { BRAIN.still(k, t); BRAIN.fit(); }, [k, k === 1 ? 20 : lengths[k]]);
      await phone.waitForTimeout(300);
      const seen = await phone.evaluate(() => { const e = document.documentElement, v = document.getElementById("clip").getBoundingClientRect(), s = document.getElementById("stage").getBoundingClientRect(); return { wide: e.scrollWidth, tall: e.scrollHeight, bottom: document.getElementById("note").getBoundingClientRect().bottom, picture: s.width, inside: v.left >= s.left - 1 && v.right <= s.right + 1 && v.top >= s.top - 1 && v.bottom <= s.bottom + 1 }; });
      worst = { wide: Math.max(worst.wide, seen.wide), tall: Math.max(worst.tall, seen.tall), bottom: Math.max(worst.bottom, seen.bottom), picture: seen.picture };
      expect(seen.inside, `on a phone held ${name}, the video stands outside the picture`);
      if (k === 1 || k === 3) await phoneTab.screenshot({ path: `${out}/phone_${name}_${keys[k].replace(".", "_")}.png` });
    }
    expect(worst.wide <= width && worst.tall <= height && worst.bottom <= height, `on a phone held ${name} (${width} by ${height}) the page must be scrolled: ${worst.wide} by ${worst.tall}, caption ends at ${worst.bottom}`);
    console.log(`phone held ${name} (${width} by ${height}): at every step the page is at most ${worst.wide} by ${worst.tall}, no scrolling; the picture is ${worst.picture.toFixed(0)} pixels wide`);
    await phoneTab.close();
  }
  expect(problems.length === 0, "page errors: " + problems.join("; "));
  await browser.close();
  if (failures.length) { for (const failure of [...new Set(failures)].slice(0, 25)) console.log("FAIL: " + failure); process.exit(1); }
  console.log(`PASS: ${keys.length} steps, each with captions.txt's sentence and its picture, each spoken in the owner's cloned voice from its start to its end; the video only at [why.ipanema] and the cross-fade, its sound dipped under the narration and silent as the tonnetz is whole; no overlapping sounds or dead time; every triad named by the Kernel; no scrolling on a phone`);
})();
