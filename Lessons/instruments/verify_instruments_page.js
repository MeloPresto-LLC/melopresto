// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
// Loads Instruments.html in Google Chrome (Playwright's own browser cannot decode H.264 and AAC) and checks it:
// - every step's caption against captions.txt, and the picture it shows;
// - real photographs and video for the Thummer, the Striso and the Axis, and no drawing of any of them;
// - every phone screen on the page against the exporter's own button-field;
// - the credits, only while their photograph or video is shown;
// - the phone's tilt against the control paths, and the sound in time with it;
// - the step-up picture ends with all three jammers shown;
// - no list of lessons is drawn; step 4 says its after-clip sentence (inst.joysticks-after) once its clip ends, within
//   the step, before the page goes on;
// - played whole from start to end: each step's start, every clip and video step going on by itself when its media
//   ends, and no step ending with more than 1.5 s of stillness and silence;
// - no page errors, no request to another site, and no scrolling at 360 by 740 and 740 by 360.
//   NODE_PATH=$(npm root -g) node Lessons/instruments/verify_instruments_page.js <page> <directory for pictures> [--quick]
const { chromium } = require("playwright");
const fs = require("fs"), path = require("path"), crypto = require("crypto"), { execFileSync } = require("child_process");
const [file, out, mode] = process.argv.slice(2);
const failures = [], expect = (ok, message) => { if (!ok) failures.push(message); };
const url = "file://" + path.resolve(file);

// The sentences, read here from captions.txt itself, not from the page.
const captions = {}; let key = null;
for (const line of fs.readFileSync(path.join(__dirname, "captions.txt"), "utf8").split("\n")) {
  const found = line.trim().match(/^\[([a-z0-9.\-]+)\]$/);
  if (found) { key = found[1]; continue; }
  if (key && line.startsWith("caption: ")) captions[key] = line.slice(9).trim();
}
// The sentence said in step 4 once its clip ends (owner, 2026-11-28).
const AFTER = { "inst.joysticks": "inst.joysticks-after" };
// The exporter's button-field of the phone held sideways: every drawn screen must be this one.
const exported = JSON.parse(execFileSync("cargo", ["run", "-q", "-p", "jammer-lessons-export"], { cwd: path.join(__dirname, "..", "..", "Libraries", "melo"), maxBuffer: 1 << 26 }).toString());
const FIELD = exported.cells.filter(c => c.landscape).map(c => `${c.label}|${c.white ? "white" : "other"}|M${c.vertices.map(v => v.join(",")).join("L")}Z`).sort();

const ORDER = ["inst.phone", "inst.thummer", "inst.motion", "inst.joysticks", "inst.striso", "inst.axis", "inst.step-up", "inst.everyone", "inst.expressive", "inst.vibrato", "inst.arousal", "inst.bend", "inst.free", "inst.sixty"];
const SCENE = { "inst.phone": "phone", "inst.thummer": "thummer", "inst.motion": "media", "inst.joysticks": "media", "inst.striso": "media", "inst.axis": "media", "inst.step-up": "step-up", "inst.everyone": "everyone", "inst.expressive": "expressive", "inst.vibrato": "tilt", "inst.arousal": "tilt", "inst.bend": "tilt", "inst.free": "phone", "inst.sixty": "sixty" };
// Each media step: its video, the second it starts at, its photographs, its credits and its link to YouTube; for the
// third-party videos, the longest the excerpt may be (the owner's 2026-11-27 notes: the Striso's at most half of its
// 63.7 s; the Axis's ended before the instrument leaves the screen, 13.98 s into its media file).
const MEDIA = {
  "inst.motion": { video: "inst.motion", start: 17, photos: 0, credits: [], watch: "https://www.youtube.com/watch?v=Oe6WiJazJwI&t=17s", titleWord: "clip.motion" },
  "inst.joysticks": { video: "inst.joysticks", start: 0, photos: 0, credits: [], watch: "https://www.youtube.com/watch?v=PE8nJaZhq6U", titleWord: "clip.joysticks" },
  "inst.striso": { video: "striso", start: 0, photos: 3, photoCredit: "striso-photos", credits: ["striso-video"], title: "Striso", maxSeconds: 31.8 },
  "inst.axis": { video: "axis", start: 0, photos: 0, credits: ["axis-video"], title: "Axis", maxSeconds: 13.9 },
};
const along = (p, t) => { if (t <= p[0][0]) return p[0][1]; for (let i = 1; i < p.length; i++) if (t <= p[i][0]) return p[i - 1][1] + (p[i][1] - p[i - 1][1]) * (t - p[i - 1][0]) / (p[i][0] - p[i - 1][0]); return p[p.length - 1][1]; };

(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({ channel: "chrome", args: ["--autoplay-policy=no-user-gesture-required"] });
  const open = async (viewport, extra) => {
    const page = await browser.newPage(Object.assign({ viewport, deviceScaleFactor: 1 }, extra || {}));
    const problems = [], asked = [];
    page.on("pageerror", e => problems.push(String(e)));
    page.on("console", m => { if (m.type() === "error") problems.push(m.text()); });
    // Nothing leaves the machine: every request to another site is refused and recorded.
    await page.route(u => u.protocol !== "file:" && u.protocol !== "data:", route => { asked.push(route.request().url()); route.abort(); });
    await page.goto(url);
    await page.waitForFunction(() => window.INST);
    return { page, problems, asked };
  };
  const { page, problems, asked } = await open({ width: 1280, height: 800 });
  const facts = await page.evaluate(() => INST.facts);
  expect(JSON.stringify(facts.steps.map(s => s.key)) === JSON.stringify(ORDER), "the steps are not the sentences of captions.txt in order");
  await page.waitForTimeout(700);
  const opening = await page.evaluate(() => ({ scene: document.getElementById("stage").dataset.scene, caption: document.getElementById("caption").textContent }));
  expect(opening.scene === "phone" && opening.caption === captions["inst.phone"], "the page does not open on the phone and the first sentence");

  // ---- Every phone screen on the page is the exporter's button-field --------------------------------------------
  const screens = await page.evaluate(() => [...document.querySelectorAll("g.phone")].map(g => ({ where: g.closest("symbol") ? "symbol:" + g.closest("symbol").id : g.closest("svg[data-demo]") ? "tilt:" + g.closest("svg[data-demo]").dataset.demo : g.closest("g.scene") ? g.closest("g.scene").dataset.scene : "?", held: g.dataset.held,
    cells: [...g.querySelectorAll(".cell")].map(c => `${c.dataset.note}|${c.classList.contains("white") ? "white" : "other"}|${c.querySelector("path").getAttribute("d")}`).sort() })));
  const uses = await page.evaluate(() => [...document.querySelectorAll('[data-scene="everyone"] use')].map(u => u.getAttribute("href")));
  for (const s of screens) expect(s.held === "sideways" && JSON.stringify(s.cells) === JSON.stringify(FIELD), `the phone screen in ${s.where} is not the exporter's button-field (${s.cells.length} note-buttons against ${FIELD.length})`);
  expect(screens.length >= 8 && uses.length >= 25 && uses.every(h => h === "#household-phone") && screens.some(s => s.where === "symbol:household-phone"), `phone screens: ${screens.map(s => s.where).join(", ")}; household phones: ${uses.length}`);
  console.log(`phone screens compared with the exporter's button-field (${FIELD.length} note-buttons, White Notes and others): ${screens.map(s => s.where).join(", ")}; the households show the same screen ${uses.length} times`);
  // No drawing of the Thummer, the Striso or the Axis remains.
  const html = fs.readFileSync(file, "utf8");
  // No list of lessons is drawn (owner, 2026-11-28: the bulleted list of lessons is deleted).
  expect(!/lesson-list|data-lesson|lesson-line/.test(html) && facts.lessons === undefined && !Object.keys(facts.words).some(w => w.startsWith("lesson-list")), "a list of lessons is still in the page");
  // Only step 4 carries an after-clip sentence, and it is captions.txt's.
  for (const st of facts.steps) expect(AFTER[st.key] ? st.after && st.after.key === AFTER[st.key] && st.after.caption === captions[AFTER[st.key]] : !st.after, `${st.key}: its after-clip sentence is ${JSON.stringify(st.after)}`);
  for (const k of Object.values(AFTER)) expect(facts.narration && facts.narration[k], `${k}: no recording of the after-clip sentence`);
  expect(!/data-scene="(striso|axis)"/.test(html) && !/scene\("(striso|axis)"\)/.test(html) && !/harmonic table|Wicki-Hayden layout: offset rows|button lattice/i.test(html), "a drawing of the Thummer, the Striso or the Axis is still in the page");

  const state = () => page.evaluate(() => {
    const shown = n => Number(getComputedStyle(n).opacity) > 0.99, stage = document.getElementById("stage"), body = document.getElementById("tilt-body"), v = INST.video(), credit = document.getElementById("credit");
    return {
      step: stage.dataset.step, scene: stage.dataset.scene, caption: document.getElementById("caption").textContent, note: document.getElementById("note").textContent,
      on: [...document.querySelectorAll("#drawing .scene")].filter(shown).map(g => g.dataset.scene), tilt: shown(document.getElementById("tilt-scene")), media: shown(document.getElementById("media-scene")),
      video: v ? { media: v.dataset.media, data: v.src.startsWith("data:video/mp4;base64,"), start: Number(v.dataset.start), now: v.currentTime, ready: v.readyState, width: v.videoWidth, duration: v.duration } : null,
      photos: [...document.querySelectorAll("#media img")].filter(i => Number(i.style.opacity) > 0.5).map(i => ({ key: i.dataset.photo, jpeg: i.src.startsWith("data:image/jpeg"), w: i.naturalWidth })),
      title: document.getElementById("media-title").textContent,
      link: (a => !a.hidden && a.getAttribute("href") ? { href: a.href, target: a.target, text: a.textContent } : null)(document.getElementById("clip-link")),
      credits: credit.hidden ? [] : [...credit.querySelectorAll("a")].map(a => ({ key: a.dataset.credit, href: a.href, target: a.target, text: a.textContent })),
      thummer: (i => i ? { jpeg: i.getAttribute("href").startsWith("data:image/jpeg"), box: i.getBBox().width * i.getBBox().height } : null)(document.querySelector('#drawing .scene.on > image[data-photo="thummer"]')),
      jammers: [...document.querySelectorAll('[data-scene="step-up"] [data-jammer]')].map(g => ({ key: g.dataset.jammer, arrived: g.dataset.arrived === "1", shown: g.style.opacity === "1", jpeg: g.querySelector("image").getAttribute("href").startsWith("data:image/jpeg") })),
      households: [...document.querySelectorAll('[data-scene="everyone"] .household')].map(h => ({ kind: h.dataset.kind, has: h.classList.contains("has") })),
      pressed: [...document.querySelectorAll("#drawing .scene.on .phone .cell.pressed")].map(c => c.dataset.note),
      lessons: [...document.querySelectorAll("#drawing .scene.on [data-lesson]")].filter(t => Number(getComputedStyle(t.parentNode).opacity) > 0.5).map(t => t.textContent),
      tiltPressed: [...body.querySelectorAll("svg")].filter(v => v.style.display !== "none").flatMap(v => [...v.querySelectorAll(".cell.pressed")].map(c => c.dataset.note)),
      axisLines: document.querySelectorAll("#tilt-axis line").length, axisDots: document.querySelectorAll("#tilt-axis circle").length, meters: [...document.querySelectorAll("#meters text")].map(t => t.textContent),
      angles: { yaw: Number(body.dataset.yaw), pitch: Number(body.dataset.pitch), roll: Number(body.dataset.roll) },
    };
  });
  const DEMO_AT = { "inst.vibrato": ["vibrato", [0, 4.5, 9.0, 12]], "inst.arousal": ["arousal", [0, 5.0, 9.0]], "inst.bend": ["bend", [0, 4.5, 6.6, 9.0, 11.5]] };
  const shotName = (i, k, suffix) => `${out}/step_${String(i + 1).padStart(2, "0")}_${k.slice(5)}${suffix || ""}.png`;
  for (let i = 0; i < ORDER.length; i++) {
    const k = ORDER[i], where = `step ${i + 1} [${k}]`, demo = DEMO_AT[k], length = await page.evaluate(i => INST.lengthOf(i), i), photoTime = MEDIA[k] ? await page.evaluate(i => INST.photoTimeOf(i), i) : 0;
    const times = demo ? demo[1] : MEDIA[k] ? (MEDIA[k].photos ? [1, photoTime / 2, photoTime - 0.5, photoTime + 10] : [5]) : ["inst.everyone", "inst.step-up", "inst.sixty"].includes(k) ? [0.3, length / 2, length] : [length / 2];
    for (const t of times) {
      await page.evaluate(([i, t]) => INST.still(i, t), [i, t]);
      if (MEDIA[k] && t >= photoTime) await page.waitForFunction(() => { const v = INST.video(); return v && v.readyState >= 2 && v.paused; }, null, { timeout: 15000 }).catch(() => {});
      await page.waitForTimeout(700);
      const s = await state();
      expect(s.step === k && s.caption === captions[k], `${where}: the caption is not captions.txt's`);
      expect(s.scene === SCENE[k], `${where}: the picture is ${s.scene}, not ${SCENE[k]}`);
      if (Object.keys(facts.narration || {}).length) expect(s.note.includes(facts.words["note.narration"]), `${where}: the note does not credit the narration`);
      const drawn = SCENE[k] === "tilt" ? s.on.length === 0 && s.tilt && !s.media : SCENE[k] === "media" ? s.on.length === 0 && s.media && !s.tilt : s.on.length === 1 && s.on[0] === SCENE[k] && !s.tilt && !s.media;
      expect(drawn, `${where}: shown are ${JSON.stringify({ drawing: s.on, tilt: s.tilt, media: s.media })}`);
      const creditKeys = s.credits.map(c => c.key);
      for (const c of s.credits) expect(c.href === facts.credits[c.key].href && c.target === "_blank" && c.text === facts.credits[c.key].link, `${where}: the credit ${c.key} links ${c.href}`);
      if (MEDIA[k]) {
        const m = MEDIA[k], photoPhase = t < photoTime;
        if (photoPhase) {
          expect(s.photos.length === 1 && s.photos[0].jpeg && s.photos[0].w > 300 && s.video === null && JSON.stringify(creditKeys) === JSON.stringify([m.photoCredit]), `${where} at ${t} s: the maker's photograph or its credit is not shown: ${JSON.stringify({ photos: s.photos, credits: creditKeys })}`);
        } else {
          expect(s.video && s.video.media === m.video && s.video.data && s.video.width > 0 && Math.abs(s.video.now - (m.start + t - photoTime)) < 0.6 && s.photos.length === 0, `${where} at ${t} s: the video is ${JSON.stringify(s.video)}`);
          expect(JSON.stringify(creditKeys) === JSON.stringify(m.credits), `${where}: the credits are ${creditKeys}, not ${m.credits}`);
          if (m.maxSeconds) expect(s.video.duration > 5 && s.video.duration <= m.maxSeconds, `${where}: the video lasts ${s.video.duration} s, longer than ${m.maxSeconds} s`);
        }
        expect(m.watch ? s.link && s.link.href === m.watch && s.link.target === "_blank" && s.link.text === facts.words["clip.link"] : s.link === null, `${where}: the link to YouTube is ${JSON.stringify(s.link)}`);
        expect((m.titleWord ? facts.words[m.titleWord] : m.title || "") === s.title, `${where}: the picture's title is "${s.title}"`);
      } else {
        expect(s.video === null && s.link === null, `${where}: a video or a link to YouTube is shown`);
        if (k === "inst.thummer") expect(s.thummer && s.thummer.jpeg && s.thummer.box > 1e5 && JSON.stringify(creditKeys) === '["thummer"]', `${where}: the photograph or its credit is wrong`);
        else if (k === "inst.step-up") {
          const arrived = s.jammers.filter(j => j.arrived && j.shown && j.jpeg).map(j => j.key), want = ["thummer", "striso0", "axis-still"].filter((_, n) => t >= length * (0.2 + 0.17 * n) + 0.9);
          expect(JSON.stringify(arrived) === JSON.stringify(want) && JSON.stringify(creditKeys) === JSON.stringify(["thummer", "striso-photos", "axis-video"].filter((_, n) => t >= length * (0.2 + 0.17 * n))), `${where} at ${t.toFixed(1)} s: the jammers shown are ${arrived}, the credits ${creditKeys}`);
          if (t === length) expect(arrived.length === 3, `${where}: by its end the step-up picture does not show all three jammers`);
          expect(s.pressed.length === 3 || t >= length, `${where} at ${t} s: the phone is not being played (${s.pressed})`);
        } else expect(creditKeys.length === 0, `${where}: credits shown without their media: ${creditKeys}`);
      }
      if (k === "inst.everyone") {
        const kinds = new Set(s.households.map(h => h.kind)), filled = s.households.filter(h => h.has).length;
        expect(kinds.size >= 4 && s.households.length >= 25 && (t < 1 ? filled === 0 : t >= length ? filled >= s.households.length - 3 && filled < s.households.length : filled > 0 && filled < s.households.length - 2), `${where} at ${t.toFixed(1)} s: ${filled} of ${s.households.length} households have a phone (${kinds.size} kinds)`);
      }
      if (["inst.phone", "inst.free", "inst.expressive", "inst.sixty"].includes(k) && t < length) expect(s.pressed.length === 3, `${where}: the phone does not show a chord being played (${s.pressed})`);
      if (k === "inst.sixty") expect(s.lessons.length === 0, `${where}: a list of lessons is drawn: ${s.lessons}`);
      if (demo) {
        const [name] = demo, d = facts.demos[name], full = facts.full_tilt_degrees, a = s.angles;
        const want = name === "vibrato" ? { yaw: full * along(d.controls.vibrato_intensity, t) - full * along(d.controls.tremolo_intensity, t), pitch: 0, roll: 0 }
          : name === "arousal" ? { yaw: 0, pitch: full * along(d.controls.arousal, t), roll: 0 } : { yaw: 0, pitch: 0, roll: full * along(d.controls.blue_axis, t) };
        expect(Math.abs(a.yaw - want.yaw) < 1e-6 && Math.abs(a.pitch - want.pitch) < 1e-6 && Math.abs(a.roll - want.roll) < 1e-6, `${where} at ${t} s: the phone is turned ${JSON.stringify(a)}, the paths say ${JSON.stringify(want)}`);
        expect(JSON.stringify([...s.tiltPressed].sort()) === JSON.stringify([...d.notes].sort()) && (d.axis === "roll" ? s.axisDots > 0 : s.axisLines === 1), `${where}: the held notes or the axis are not drawn`);
        expect(JSON.stringify(s.meters) === JSON.stringify(name === "vibrato" ? [facts.words["meter.vibrato"], facts.words["meter.tremolo"]] : name === "arousal" ? [facts.words["meter.arousal"]] : [facts.words["meter.bend"], facts.words["meter.septimal"], facts.words["meter.undecimal"]]), `${where}: the meters are ${s.meters}`);
      }
      await (await page.$("#stage")).screenshot({ path: shotName(i, k, times.length > 1 ? "_" + t.toFixed(1).replace(".", "_") + "s" : "") });
    }
  }
  expect(problems.length === 0, "page errors: " + problems.join("; "));
  expect(asked.length === 0, "the page asked another site for: " + asked.join(", "));

  // ---- On a phone's screen, upright and sideways, every step is seen whole without scrolling ------------------------
  for (const [name, width, height] of [["upright", 360, 740], ["sideways", 740, 360]]) {
    const { page: phone, problems: phoneProblems } = await open({ width, height }, { isMobile: true, hasTouch: true, deviceScaleFactor: 2 });
    for (let i = 0; i < ORDER.length; i++) {
      const length = await phone.evaluate(i => INST.lengthOf(i), i);
      await phone.evaluate(([i, t]) => INST.still(i, t), [i, DEMO_AT[ORDER[i]] ? DEMO_AT[ORDER[i]][1][1] : MEDIA[ORDER[i]] ? 10 : length]);
      await phone.waitForTimeout(800);
      // A step with an after-clip sentence is seen whole with that sentence as its caption also.
      for (const withAfter of AFTER[ORDER[i]] ? [false, true] : [false]) {
      if (withAfter) { await phone.evaluate(i => INST.afterCaption(i), i); await phone.waitForTimeout(300); }
      const seen = await phone.evaluate(() => { const e = document.documentElement, words = document.getElementById("words").getBoundingClientRect(), stage = document.getElementById("stage").getBoundingClientRect(), say = ["h1", "#caption", "#note", ".controls"].map(q => document.querySelector(q).getBoundingClientRect());
        return { wide: e.scrollWidth, tall: e.scrollHeight, w: innerWidth, h: innerHeight, stage: [stage.width, stage.height], inside: say.every(b => b.bottom <= Math.min(innerHeight, words.bottom) + 0.5 && b.right <= innerWidth + 0.5 && b.top >= 0), clipped: document.getElementById("caption").scrollHeight > document.getElementById("caption").clientHeight + 1 }; });
      expect(seen.wide <= seen.w && seen.tall <= seen.h && seen.inside && !seen.clipped && seen.stage[1] >= 120, `phone held ${name}, step ${i + 1} [${ORDER[i]}]${withAfter ? " with its after-clip sentence" : ""}: the page must be scrolled or its words are cut (${JSON.stringify(seen)})`);
      await phone.screenshot({ path: `${out}/phone_${name}_${String(i + 1).padStart(2, "0")}_${ORDER[i].slice(5)}${withAfter ? "_after" : ""}.png` });
      }
    }
    console.log(`phone held ${name} (${width} by ${height}): all ${ORDER.length} steps seen whole, no scrolling`);
    expect(phoneProblems.length === 0, `phone held ${name}: page errors: ` + phoneProblems.join("; "));
    await phone.close();
  }

  // ---- Played whole, from start to end -----------------------------------------------------------------------------
  // The picture is sampled as fast as it can be taken; a step's last change of picture or sound must come no more than
  // 1.5 s before the next step begins. The sound's own clock must drive the turning phone.
  if (mode !== "--quick") {
    const { page: run, problems: runProblems, asked: runAsked } = await open({ width: 960, height: 600 });
    // Every sound is decoded when the page opens, so Play starts at once.
    await run.waitForFunction(() => INST.ready(), null, { timeout: 20000 }).catch(() => {});
    const pressed = await run.evaluate(() => { INST.play(); return performance.now(); });
    const begun = Date.now(), log = [], starts = [];
    let lastHash = null, lastIndex = -1, syncWorst = 0, syncReadings = 0;
    while (Date.now() - begun < 900000) {
      const r = await run.evaluate(() => { const a = INST.audio(), v = INST.video(), b = document.getElementById("tilt-body");
        return { index: INST.index(), playing: INST.playing(), caption: document.getElementById("caption").textContent, sounding: !!(a && !a.paused && !a.ended) || !!(v && !v.paused && !v.ended && !v.muted) || !!(INST.voice() && !INST.voice().paused && !INST.voice().ended),
          audioNow: a && !a.paused ? a.currentTime : null, drawnT: Number(b.dataset.t), video: v ? { now: v.currentTime, duration: v.duration, start: Number(v.dataset.start), ended: v.ended } : null }; });
      const t = (Date.now() - begun) / 1000;
      if (r.index !== lastIndex) { starts.push({ index: r.index, at: t }); lastIndex = r.index; lastHash = null; }
      const shot = await (await run.$("#stage")).screenshot({ type: "png" });
      const hash = crypto.createHash("md5").update(shot).digest("hex");
      log.push({ t, index: r.index, changed: hash !== lastHash, sounding: r.sounding, video: r.video, caption: r.caption });
      lastHash = hash;
      if (r.audioNow !== null && r.audioNow > 0.5) { syncWorst = Math.max(syncWorst, Math.abs(r.drawnT - r.audioNow)); syncReadings++; }
      if (!r.playing) break;
    }
    const end = (Date.now() - begun) / 1000;
    expect(starts.length === ORDER.length && starts.every((s, n) => s.index === n), `played whole, the steps began in the order ${starts.map(s => s.index + 1).join(", ")}`);
    console.log("played whole in Google Chrome; each step began at (seconds):");
    starts.forEach((s, n) => {
      const stop = n + 1 < starts.length ? starts[n + 1].at : end, mine = log.filter(e => e.index === s.index);
      const lastActive = Math.max(s.at, ...mine.filter(e => e.changed || e.sounding).map(e => e.t));
      const still = stop - lastActive, k = ORDER[s.index];
      const vids = mine.filter(e => e.video).map(e => e.video), lastVid = vids[vids.length - 1];
      let goesOn = "";
      if (MEDIA[k]) {
        // A clip or video step goes on by itself when its video has played to its end.
        const played = lastVid ? lastVid.now : 0;
        expect(lastVid && lastVid.duration - played < 1.0 && n + 1 < starts.length, `${k}: the step did not go on by itself at its video's end (${JSON.stringify(lastVid)})`);
        goesOn = `; its video played from ${MEDIA[k].start} s to ${played.toFixed(1)} of ${lastVid ? lastVid.duration.toFixed(1) : "?"} s and the page went on by itself`;
      }
      if (n + 1 < starts.length) expect(still <= 1.5, `${k}: the step ends with ${still.toFixed(2)} s of stillness and silence`);
      console.log(`  ${String(s.index + 1).padStart(2)} ${k.padEnd(16)} ${s.at.toFixed(1).padStart(6)}  (lasts ${(stop - s.at).toFixed(1)} s; still and silent at its end for ${Math.max(0, still).toFixed(2)} s${goesOn})`);
    });
    console.log(`  the page stopped playing at ${end.toFixed(1)} s; ${log.length} pictures sampled; while a demonstration sounded, the phone's angle followed the sound's clock within ${syncWorst.toFixed(3)} s at ${syncReadings} readings`);
    expect(syncReadings > 20 && syncWorst < 0.1, `the turning phone does not follow the sound (${syncReadings} readings, worst ${syncWorst.toFixed(3)} s)`);
    expect(runProblems.length === 0 && runAsked.length === 0, "played whole: " + runProblems.concat(runAsked).join("; "));
    // The narration: each step's sentence starts within 0.3 s of the step, plays to its end before the step moves on,
    // and no sound starts over it: the video or the demonstration begins only once the sentence has ended.
    const events = await run.evaluate(() => INST.events());
    const narrated = facts.narration || {}, said = [];
    if (Object.keys(narrated).length) {
      const firstVoice = events.find(e => e.type === "voice-playing");
      expect(firstVoice && firstVoice.t - pressed < 1000, `Play does not start at once: the first sentence begins ${firstVoice ? (firstVoice.t - pressed).toFixed(0) : "never"} ms after Play`);
      const stepEvents = events.filter(e => e.type === "step");
      stepEvents.forEach((st, n) => {
        const nextAt = n + 1 < stepEvents.length ? stepEvents[n + 1].t : Infinity, within = events.filter(e => e.t >= st.t && e.t < nextAt);
        if (!narrated[st.key]) { expect(false, `${st.key}: no narration`); return; }
        const play = within.find(e => e.type === "voice-playing" && e.key === st.key), ended = within.find(e => e.type === "voice-ended" && e.key === st.key);
        expect(play && play.t - st.t <= 300, `${st.key}: the sentence begins ${play ? (play.t - st.t).toFixed(0) + " ms" : "never"} after the step`);
        expect(ended, `${st.key}: the sentence is cut off before the step moves on`);
        const own = within.filter(e => e.type === "video-playing" || e.type === "demo-playing");
        for (const o of own) expect(ended && o.t >= ended.t - 50, `${st.key}: ${o.type} begins ${ended ? ((ended.t - o.t) / 1000).toFixed(2) + " s before the sentence ends" : "with no sentence ended"}`);
        said.push(`${st.key} ${play ? ((play.t - st.t) / 1000).toFixed(2) : "?"}→${ended ? ((ended.t - st.t) / 1000).toFixed(1) : "?"} s${own.length ? `, then ${own[0].type.split("-")[0]} at ${((own[0].t - st.t) / 1000).toFixed(1)} s` : ""}`);
      });
      console.log("  narration in each step (sentence start → end, from the step's start): " + said.join("; "));
      // The after-clip sentence: within its step, after the clip has ended, it is shown and said to its end, and only
      // then does the page go on.
      for (const [k, a] of Object.entries(AFTER)) {
        const n = stepEvents.findIndex(e => e.key === k), st = stepEvents[n], nextAt = n + 1 < stepEvents.length ? stepEvents[n + 1].t : Infinity;
        const within = st ? events.filter(e => e.t >= st.t && e.t < nextAt) : [];
        const clipEnd = within.find(e => e.type === "video-ended" && e.key === k), shown = within.find(e => e.type === "after" && e.key === a);
        const play = within.find(e => e.type === "voice-playing" && e.key === a), ended = within.find(e => e.type === "voice-ended" && e.key === a);
        const ownEnd = within.find(e => e.type === "voice-ended" && e.key === k);
        expect(clipEnd && shown && play && ended && ownEnd && ownEnd.t < clipEnd.t && clipEnd.t <= shown.t && shown.t <= play.t && play.t - clipEnd.t <= 300 && ended.t < nextAt && n + 1 < stepEvents.length,
          `${k}: the after-clip sentence is not said after the clip within the step: ${JSON.stringify({ clipEnd, shown, play, ended, ownEnd, nextAt })}`);
        const index = ORDER.indexOf(k), samples = log.filter(e => e.index === index), captionAt = samples.find(e => e.caption === captions[a]);
        expect(captionAt && samples.filter(e => e.t < captionAt.t).every(e => e.caption === captions[k]) && samples.filter(e => e.t >= captionAt.t).every(e => e.caption === captions[a]),
          `${k}: the caption does not change from the step's sentence to the after-clip sentence once, within the step`);
        if (clipEnd && play && ended) console.log(`  ${k}: the clip ended at ${((clipEnd.t - st.t) / 1000).toFixed(1)} s into step ${index + 1}; "${captions[a]}" was shown and said from ${((play.t - st.t) / 1000).toFixed(1)} to ${((ended.t - st.t) / 1000).toFixed(1)} s; step ${index + 2} began at ${((nextAt - st.t) / 1000).toFixed(1)} s`);
      }
    }
    fs.writeFileSync(`${out}/play_through.json`, JSON.stringify({ starts, end, samples: log.length, events }, null, 1));
  }
  await browser.close();
  if (failures.length) { for (const failure of [...new Set(failures)].slice(0, 30)) console.log("FAIL: " + failure); process.exit(1); }
  console.log(`PASS: ${ORDER.length} steps, each with captions.txt's sentence and its picture; real photographs and video of the Thummer, the Striso and the Axis, with their credits; every phone screen is the exporter's button-field; the tilt follows the paths and the sound${mode === "--quick" ? "" : "; played whole, every step goes on by itself and none ends still and silent for more than 1.5 s"}; no list of lessons; step 4's after-clip sentence ${mode === "--quick" ? "set in the page" : "said after its clip, within the step"}; no scrolling at 360 by 740 or 740 by 360`);
})();
