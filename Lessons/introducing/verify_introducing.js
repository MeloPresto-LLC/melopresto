// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
//
// The check of Introducing_MeloPresto.html, in Google Chrome:
//
// 1. Each step shows its caption from captions.txt, and the images the owner's script asks for: at each image's entry it
//    stands front and centre, in front of every other; the tonnetz has no chord names until "new nomenclature", and then
//    has them while it is still front and centre.
// 2. Played with sound, each image comes in within 0.2 s of the moment the voice begins its phrase (narrate_beats.py --cues).
// 3. At the end, the logo, the phone, the staff and the tonnetz stand in four distinct corners, and the slider stands small
//    in the centre, clear of all four, at 1280x800, 360x740 and 740x360.
// 4. The narration plays whole, step by step, with no two sounds overlapping.
// 5. No step needs scrolling at 1280x800, 360x740 and 740x360.
// 6. The word "knowledgeably" is in italics.
// Pictures of each image's entry and of the final layout are written to the directory named.
//
// Usage: NODE_PATH=$(npm root -g) node Lessons/introducing/verify_introducing.js Lessons/introducing/Introducing_MeloPresto.html <directory for pictures>
const { chromium } = require("playwright");
const path = require("path");
const fs = require("fs");

const [file, out] = process.argv.slice(2);
if (!file || !out) { console.error("name the page and a directory for pictures"); process.exit(2); }
fs.mkdirSync(out, { recursive: true });
const failures = [];
const expect = (ok, why) => { if (!ok) failures.push(why); return ok; };
const SIZES = [{ width: 1280, height: 800, name: "1280x800" }, { width: 360, height: 740, name: "360x740" }, { width: 740, height: 360, name: "740x360" }];
const CORNERS = { logo: [0, 0], phone: [1, 0], staff: [0, 1], tonnetz: [1, 1] };

// The boxes of the five images and of the stage, in screen pixels.
const boxes = page => page.evaluate(() => {
  const r = e => { const b = e.getBoundingClientRect(); return { x: b.x, y: b.y, w: b.width, h: b.height }; };
  const out = { stage: r(document.getElementById("stage")) };
  for (const image of ["logo", "phone", "staff", "tonnetz", "slider"]) { const n = document.getElementById("img-" + image); out[image] = { ...r(n.querySelector(".card")), o: +n.style.opacity }; }
  return out;
});
// Which image is drawn in front at the centre of the stage.
const inFront = page => page.evaluate(() => { const s = document.getElementById("stage").getBoundingClientRect(), hit = document.elementFromPoint(s.x + s.width / 2, s.y + s.height / 2);
  const image = hit && hit.closest(".image"); return image ? image.dataset.image : null; });
const overlap = (a, b) => Math.max(0, Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x)) * Math.max(0, Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y));

function finalLayout(b, where) {
  const S = b.stage, cx = S.x + S.w / 2, cy = S.y + S.h / 2;
  for (const [image, [qx, qy]] of Object.entries(CORNERS)) {
    const B = b[image], left = B.x - S.x, top = B.y - S.y, right = S.x + S.w - (B.x + B.w), bottom = S.y + S.h - (B.y + B.h);
    expect(B.o > 0.99, `${where}: the ${image} is not shown at the end`);
    // In its own quarter of the stage, and close to that corner's two edges.
    expect((qx ? B.x >= cx - 1 : B.x + B.w <= cx + 1) && (qy ? B.y >= cy - 1 : B.y + B.h <= cy + 1), `${where}: the ${image} is not in its own quarter`);
    const edgeX = qx ? right : left, edgeY = qy ? bottom : top;
    expect(edgeX >= 0 && edgeX < 0.05 * S.w && edgeY >= 0 && edgeY < 0.05 * S.h, `${where}: the ${image} does not stand in its corner (${edgeX.toFixed(0)}, ${edgeY.toFixed(0)} px from its edges)`);
  }
  const images = Object.keys(CORNERS);
  for (let i = 0; i < images.length; i++) for (let j = i + 1; j < images.length; j++) expect(overlap(b[images[i]], b[images[j]]) < 1, `${where}: the ${images[i]} and the ${images[j]} overlap`);
  const Sl = b.slider, sx = Sl.x + Sl.w / 2, sy = Sl.y + Sl.h / 2;
  expect(Math.abs(sx - cx) < 0.03 * S.w && Math.abs(sy - cy) < 0.03 * S.h, `${where}: the slider's centre is ${(sx - cx).toFixed(0)}, ${(sy - cy).toFixed(0)} px from the stage's`);
  expect(Sl.w < 0.65 * S.w && Sl.h < 0.6 * S.h, `${where}: the slider is not small (${Sl.w.toFixed(0)} by ${Sl.h.toFixed(0)} of ${S.w.toFixed(0)} by ${S.h.toFixed(0)})`);
  for (const image of images) expect(overlap(Sl, b[image]) < 1, `${where}: the slider overlaps the ${image}`);
}

(async () => {
  const browser = await chromium.launch({ channel: "chrome", args: ["--autoplay-policy=no-user-gesture-required"] });
  const url = "file://" + path.resolve(file);
  const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  await page.goto(url);
  await page.waitForTimeout(800);
  const F = await page.evaluate(() => INTRO.facts);
  const C = F.cues, ORDER = ["logo", ...F.images.filter(i => i !== "names")];

  // ---- 1. Captions, and each image front and centre at its entry ------------------------------------------------------------
  for (let i = 0; i < F.steps.length; i++) {
    await page.evaluate(i => INTRO.still(i), i);
    const caption = await page.evaluate(() => document.getElementById("caption").textContent);
    expect(caption === F.steps[i].caption.replace(/\*/g, ""), `step ${i + 1}: the caption is not captions.txt's: ${caption}`);
  }
  const entryAt = { logo: 0.45, ...Object.fromEntries(Object.entries(C).map(([k, v]) => [k, v + 0.55])) };
  for (const image of ORDER) {
    const t = image === "slider" ? entryAt[image] : Math.min(entryAt[image], (C[ORDER[ORDER.indexOf(image) + 1]] ?? 99) - 0.02);
    await page.evaluate(t => INTRO.still(0, t), t);
    const b = await boxes(page), front = await inFront(page), S = b.stage, B = b[image];
    expect(front === image, `at ${t.toFixed(2)} s the image in front at the centre is the ${front}, not the ${image}`);
    expect(B.w > 0.6 * S.w || B.h > 0.6 * S.h, `at its entry the ${image} does not occupy most of the centre (${B.w.toFixed(0)} by ${B.h.toFixed(0)})`);
    const later = ORDER.slice(ORDER.indexOf(image) + 1).filter(k => b[k].o > 0.01);
    expect(!later.length, `at the ${image}'s entry, ${later.join(", ")} already shows`);
    if (image === "tonnetz") expect(+(await page.evaluate(() => getComputedStyle(document.getElementById("chord-names")).opacity)) === 0, "the tonnetz shows chord names before \"new nomenclature\"");
    await page.screenshot({ path: path.join(out, `entry_${ORDER.indexOf(image) + 1}_${image}.png`) });
  }
  await page.evaluate(t => INTRO.still(0, t), Math.min(C.names + 0.7, C.slider - 0.02));
  const named = await page.evaluate(() => ({ o: +getComputedStyle(document.getElementById("chord-names")).opacity, n: document.querySelectorAll("#chord-names text").length }));
  expect(named.o > 0.99 && named.n > 0, `after "new nomenclature" the chord names are not shown (${named.n} names, opacity ${named.o})`);
  expect((await inFront(page)) === "tonnetz", "the tonnetz is not front and centre while its chord names appear");
  await page.screenshot({ path: path.join(out, "entry_4b_chord_names.png") });
  console.log(`entries: the logo, then ${F.images.join(", ")} at ${F.images.map(k => C[k].toFixed(2) + " s").join(", ")}; each front and centre, in front of every other, at its entry; no chord names until "new nomenclature", then ${named.n}`);

  // ---- 6. The italic word ------------------------------------------------------------------------------------------------
  await page.evaluate(() => INTRO.still(2));
  const italic = await page.evaluate(() => [...document.querySelectorAll("#caption em")].map(e => [e.textContent, getComputedStyle(e).fontStyle]));
  expect(italic.length === 1 && italic[0][0] === "knowledgeably" && italic[0][1] === "italic", `the italic words of step 3 are ${JSON.stringify(italic)}`);
  console.log(`italic: step 3 shows "${italic.map(e => e[0]).join(", ")}" in italics`);

  // ---- 3 and 5. The final layout and no scrolling at three sizes ------------------------------------------------------------
  for (const size of SIZES) {
    const p = await browser.newPage({ viewport: { width: size.width, height: size.height } });
    p.on("pageerror", e => errors.push(e.message));
    await p.goto(url); await p.waitForTimeout(600);
    for (let i = 0; i < F.steps.length; i++) {
      await p.evaluate(i => INTRO.still(i), i);
      const seen = await p.evaluate(() => { const e = document.scrollingElement, w = document.getElementById("words").getBoundingClientRect(), m = document.querySelector("main").getBoundingClientRect();
        return { wide: e.scrollWidth, tall: e.scrollHeight, w: innerWidth, h: innerHeight, words: w.bottom, main: m.bottom, right: Math.max(w.right, m.right) }; });
      expect(seen.wide <= seen.w && seen.tall <= seen.h && seen.words <= seen.h + 0.5 && seen.main <= seen.h + 0.5 && seen.right <= seen.w + 0.5,
        `${size.name}, step ${i + 1}: the page would need scrolling (${seen.wide} by ${seen.tall}; the words end at ${seen.words.toFixed(0)})`);
    }
    finalLayout(await boxes(p), size.name);
    await p.screenshot({ path: path.join(out, `final_${size.name}.png`) });
    await p.close();
  }
  console.log(`layout: at ${SIZES.map(s => s.name).join(", ")}, every step without scrolling; at the end the logo top left, the phone top right, the staff bottom left, the tonnetz bottom right, none overlapping, and the slider small in the centre, clear of all four`);

  // ---- 2 and 4. Played with sound: the entries on their phrases, the narration whole ------------------------------------------
  const ms = await page.evaluate(() => INTRO.ready);
  const decodedSeconds = await page.evaluate(() => INTRO.decodedSeconds());
  for (const s of F.steps) expect(Math.abs(decodedSeconds[s.key] - F.narration[s.key].seconds) < 0.1, `[${s.key}] decodes to ${decodedSeconds[s.key]} s, not ${F.narration[s.key].seconds} s`);
  await page.evaluate(() => { INTRO.still(0, 0); INTRO.play(); });
  for (let waited = 0; waited < 240; waited++) { await page.waitForTimeout(1000); if (await page.evaluate(() => INTRO.log.some(e => e.what === "done"))) break; }
  const log = await page.evaluate(() => INTRO.log);
  const done = log.find(e => e.what === "done");
  expect(!!done, "the page did not play to its end");
  const steps = log.filter(e => e.what === "step"), sounds = log.filter(e => e.what === "start" || e.what === "end");
  expect(steps.map(e => e.key).join() === F.steps.map(s => s.key).join(), `the steps played are ${steps.map(e => e.key)}`);
  steps.forEach((e, i) => {
    const start = log.find(x => x.what === "start" && x.key === e.key && x.at >= e.at - 50), end = start && log.find(x => x.what === "end" && x.key === e.key && x.at >= start.at);
    if (!expect(start && end, `[${e.key}] its narration did not start and end`)) return;
    expect(Math.abs(start.at - e.at) < 300, `[${e.key}] its narration starts ${(start.at - e.at).toFixed(0)} ms from its step`);
    expect(!end.cut, `[${e.key}] its narration was cut short`);
    expect(Math.abs((end.at - start.at) / 1000 - F.narration[e.key].seconds) < 0.35, `[${e.key}] its narration sounded ${((end.at - start.at) / 1000).toFixed(2)} s of ${F.narration[e.key].seconds} s`);
    if (steps[i + 1]) expect(end.at <= steps[i + 1].at + 5, `[${e.key}] its narration ends after the next step begins`);
  });
  let open = 0, most = 0;
  for (const s of sounds) { open += s.what === "start" ? 1 : -1; most = Math.max(most, open); }
  expect(most <= 1, `${most} sounds overlap`);
  const first = log.find(x => x.what === "start" && x.key === F.steps[0].key), entries = log.filter(e => e.what === "enter");
  const offs = [];
  for (const image of F.images) {
    const e = entries.find(x => x.image === image);
    if (!expect(e && first, `the ${image}'s entry was not logged`)) continue;
    const off = (e.at - first.at) / 1000 - C[image];
    offs.push(`${image} ${off >= 0 ? "+" : ""}${off.toFixed(3)} s`);
    expect(Math.abs(off) <= 0.2, `the ${image} comes in ${off.toFixed(3)} s from the start of its phrase`);
  }
  const ran = done ? (done.at - log.find(e => e.what === "play").at) / 1000 : NaN;
  console.log(`play: narration decoded in ${ms.toFixed(0)} ms; ${steps.length} steps, each narration whole and uncut, none overlapping; the page runs ${ran.toFixed(1)} s; entries from their phrases: ${offs.join(", ")}`);
  await page.evaluate(() => INTRO.still(3));
  await page.screenshot({ path: path.join(out, "final_after_play_1280x800.png") });

  expect(!errors.length, `page errors: ${errors.join("; ")}`);
  await browser.close();
  if (failures.length) { for (const f of [...new Set(failures)].slice(0, 30)) console.log("FAIL: " + f); process.exit(1); }
  console.log(`PASS ${path.basename(file)}: ${F.steps.length} steps with their captions and images; each image in on its phrase (within 0.2 s); the four corners distinct and the slider in the centre; the narration whole with no overlap; no scrolling at 1280x800, 360x740 and 740x360; "knowledgeably" in italics`);
})();
