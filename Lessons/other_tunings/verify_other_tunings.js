// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
//
// Checks Lessons/other_tunings/Other_Tunings.html in Google Chrome, against captions.txt, the One fingering page's
// music.json, the owner's stage directions (written out below) and the notations' timing files (read here, not from
// the built page):
// - the slider: every tuning has its mark, its name at the left of the track and its label at the right, all at one
//   height, the tuning's width of the M5; each culture-instrument-author set reads as captions.txt gives it, the
//   instrument alone in italics, the author alone a link to captions.txt's address in a new tab; nothing overlaps;
// - each step's caption, and the knob at the tuning the step starts from (shown paused) and ends at (in the play);
// - the media: the Canon's notation and the video, with credits on the series Credits page, fit the picture at 1280 by 800, 360 by 740 and
//   740 by 360 with no scrolling of the page; on a narrow picture the media takes the labels' place;
// - the Canon sounds with its notation lit: sampled while it plays, the notes lit are the notes sounding at the
//   moment drawn (timing.json), drawn within 0.1 s of the sound's own time;
// - each video plays with its notation in step: sampled in each pass of its music (the Slendro video's two halves),
//   the moment drawn is within 0.1 s of the video's current time, and the lit note's onset in that pass lies within
//   0.1 s of a moment at which timing.json has it sounding; outside the music the notation is at rest;
// - at every one of those samples, at 1280 by 800, 360 by 740 and 740 by 360: the notation's head (the part of the
//   system before its first mark of music: clef, M5 label, scale dots and their names, time signature), pinned at the
//   left of the notation box, lies wholly inside the box and is visible, every one of its marks inside the box's clip,
//   whatever the scroll of the music beside it; the head is that of the system shown; every lit note is in view;
// - the narrated play-through (Lessons/crescent_clef_satb/narration_check.js): sound within 1 s of Play, each
//   sentence said in its step and to its end, no two sounds together, no stillness with silence over 1.5 s;
// - Previous, Next and Start again stop every sound and leave the page paused on the step they show.
//
// Usage: NODE_PATH=$(npm root -g) node Lessons/other_tunings/verify_other_tunings.js Lessons/other_tunings/Other_Tunings.html <directory for pictures>
// The notations' working directories are those the builder reads by default (other_tunings_meantone/ and
// other_tunings_slendro/ and other_tunings_timbila/ in the workspace's Temp folder), or MELO_CANON_DIR, MELO_SLENDRO_DIR
// and MELO_TIMBILA_DIR.
const { chromium } = require("playwright");
const fs = require("fs");
const path = require("path");
const { playThrough, report } = require("../crescent_clef_satb/narration_check.js");

const HERE = __dirname;
const [page_file, shots] = process.argv.slice(2);
if (!page_file || !shots) { console.error("usage: verify_other_tunings.js <page.html> <directory for pictures>"); process.exit(2); }
fs.mkdirSync(shots, { recursive: true });
const URL_OF = "file://" + path.resolve(page_file);

// captions.txt, read the same way as the builder reads it.
const words = {};
let key = null;
for (const line of fs.readFileSync(path.join(HERE, "captions.txt"), "utf8").split("\n")) {
  const head = line.trim().match(/^\[([a-z0-9.\-]+)\]$/);
  if (head) { key = head[1]; words[key] = {}; continue; }
  const m = !line.startsWith("#") && line.match(/^([a-z_]+): (.*)$/);
  if (key && m) { if (m[1] === "cite") (words[key].cite = words[key].cite || []).push(m[2].trim()); else words[key][m[1]] = m[2].trim(); }
}
const bars = JSON.parse(fs.readFileSync(path.join(HERE, "..", "crescent_clef_satb", "music.json"), "utf8")).tuning_bars.bars;
const expected = bars.map(b => ({ name: b.name, cents: b.generator_cents, label: (words[`tuning.${b.name}`] || {}).label || null,
  sets: ((words[`tuning.${b.name}`] || {}).cite || []).map(c => { const [culture, instrument, author, url] = c.split("|").map(s => s.trim()); return { culture, instrument, author, url }; }) }));
// The owner's stage directions: each step's tuning at its start and at its end, and the media it plays.
const STAGE = [
  ["tunings.slider", "12-edo", "12-edo", null], ["tunings.meantone", "12-edo", "31-edo", null], ["tunings.standard", "31-edo", "31-edo", "canon"],
  ["tunings.after", "31-edo", "31-edo", null], ["tunings.other", "31-edo", "31-edo", null], ["tunings.slendro", "31-edo", "5-edo", null],
  ["tunings.buganda", "5-edo", "5-edo", "slendro"], ["tunings.seven", "5-edo", "7-edo", "timbila"], ["tunings.all", "7-edo", "7-edo", null],
].map(([key, from, to, media]) => ({ key, from, to, media }));
const CREDITS = { canon: words["label.canon-credit"].label, slendro: words["label.slendro-credit"].label, timbila: (words["label.timbila-credit"] || {}).label };
// The videos: their pages on YouTube (the credit's link), and their notations' working directories.
const VIDEOS = { slendro: { url: "https://www.youtube.com/shorts/u3JdMYRyG-E", dir: process.env.MELO_SLENDRO_DIR || "other_tunings_slendro" },
                 timbila: { url: "https://www.youtube.com/watch?v=oOWaJs8_Aac", dir: process.env.MELO_TIMBILA_DIR || "other_tunings_timbila" } };

// The notations' timing files.
const temp = (() => { let d = path.resolve(HERE, "..", ".."); for (;;) { const up = path.dirname(d); if (up === d) return null; d = up; if (fs.existsSync(path.join(d, "Temp")) && fs.existsSync(path.join(d, "GitHub"))) return path.join(d, "Temp"); } })();
const canonTiming = JSON.parse(fs.readFileSync(path.join(process.env.MELO_CANON_DIR || path.join(temp, "other_tunings_meantone"), "timing.json"), "utf8"));
// Canon: a note sounds from its onset to its release.
const canonSounding = t => canonTiming.notes.map((n, k) => (t >= n.on && t < n.off ? k : -1)).filter(k => k >= 0);
// A video's notation, pass by pass (the Slendro video plays its melody twice): in each pass a note sounds from its
// onset to its release ("off"), or else to the next later onset (the last note for its beats), but no further than the
// start of a stop of the music ("stops").
function passesOf(name) {
  const timing = JSON.parse(fs.readFileSync(path.join(path.resolve(temp, VIDEOS[name].dir), "timing.json"), "utf8"));
  const notes = timing.notes, beat = timing.beat_seconds || timing.pulse_seconds || 60 / (timing.tempo_quarters_per_minute || 60);
  const stops = (timing.stops || []).map(s => s.from);
  const names = notes.every(n => n.onsets) ? (Object.keys(timing.melody_spans || {}).length ? Object.keys(timing.melody_spans) : Object.keys(notes[0].onsets)) : ["all"];
  return names.map(pass => {
    const events = notes.map((n, k) => ({ on: pass === "all" ? n.on : n.onsets[pass], k, n })).sort((a, b) => a.on - b.on);
    const times = [...new Set(events.map(e => e.on))].sort((a, b) => a - b);
    events.forEach(e => {
      const later = times.find(u => u > e.on + 1e-6);
      e.off = e.n.off !== undefined ? e.n.off : later !== undefined ? later : e.on + (e.n.beats || 1) * beat;
      e.off = Math.min(e.off, ...stops.filter(s => s > e.on && s < e.off));
      e.system = e.n.system || 0;
    });
    return { name: pass, from: events[0].on, to: Math.max(...events.map(e => e.off)), events };
  });
}

const failures = [];
const expect = (ok, message) => { if (!ok) failures.push(message); };
const passes = [];
const launch = () => chromium.launch({ channel: "chrome", args: ["--autoplay-policy=no-user-gesture-required"] });
async function open(browser, viewport) {
  const page = await browser.newPage({ viewport });
  const errors = [];
  page.on("pageerror", e => errors.push(e.message));
  page.on("request", r => { if (!/^(file|data|blob):/.test(r.url())) errors.push(`request to another site: ${r.url()}`); });
  await page.goto(URL_OF);
  await page.waitForFunction(() => window.TUNINGS && window.TUNINGS.ready(), null, { timeout: 30000 });
  await page.evaluate(`window.__pin = ${PIN.toString()}`);
  await page.waitForTimeout(300);
  return { page, errors };
}
// The notation's pinned head, measured in the page: the head copy wholly inside the notation box and the picture, and
// visible; every mark of the head (the bracket, crescent clef, M5 label, scale dots and their names, part names, time
// signature) inside the box's clip; every lit note inside the visible part of the music. MeloPresto Score exports the
// clef, the scale dots and their names in its StaffLines class, beside the lines themselves; a line that runs on past
// the head into the music (wider than the head) is not a mark of the head.
const PIN = () => {
  const name = TUNINGS.state().shown;
  if (!name) return null;
  const box = document.querySelector(`.score[data-media="${name}"]`), head = box.querySelector(".head-copy"), body = box.querySelector(".score-body");
  // A mark's box on the screen; for a mark that the export clips (clip-path), the part inside its clip.
  const visibleBox = e => {
    const r = e.getBoundingClientRect(), ref = (e.getAttribute("clip-path") || "").match(/url\(#([^)]+)\)/);
    if (!ref) return r;
    const shape = e.ownerSVGElement.getElementById(ref[1]).firstElementChild, b = shape.getBBox(), m = e.getScreenCTM();
    const xs = [b.x, b.x + b.width].flatMap(x => [b.y, b.y + b.height].map(y => new DOMPoint(x, y).matrixTransform(m)));
    const left = Math.max(r.left, Math.min(...xs.map(q => q.x))), right = Math.min(r.right, Math.max(...xs.map(q => q.x)));
    const top = Math.max(r.top, Math.min(...xs.map(q => q.y))), bottom = Math.min(r.bottom, Math.max(...xs.map(q => q.y)));
    return { left, right, top, bottom, width: Math.max(0, right - left), height: Math.max(0, bottom - top) };
  };
  const R = e => e.getBoundingClientRect(), B = R(box), H = R(head), V = R(body), stage = R(document.getElementById("stage"));
  const shown = e => { for (let n = e; n && n !== document.body; n = n.parentElement) { const s = getComputedStyle(n); if (s.display === "none" || s.visibility === "hidden" || Number(s.opacity) < 0.99) return false; } return true; };
  const within = (a, b) => a.left >= b.left - 0.5 && a.right <= b.right + 0.5 && a.top >= b.top - 0.5 && a.bottom <= b.bottom + 0.5;
  const clip = { left: Math.max(B.left, stage.left), right: Math.min(B.right, stage.right), top: Math.max(B.top, stage.top), bottom: Math.min(B.bottom, stage.bottom) };
  const marks = [...head.querySelectorAll("path, polyline, polygon, line, text, ellipse, circle")]
    .filter(e => !e.closest("defs, clipPath")).map(visibleBox)
    .filter(m => m.width + m.height > 0 && m.left < H.right - 0.5 && m.bottom > H.top + 0.5 && m.top < H.bottom - 0.5 && !(m.right > H.right + 0.5 && m.width > H.width));
  const out = marks.filter(m => !within(m, clip) || !within(m, H));
  const lit = [...body.querySelectorAll(".head.lit")].map(R);
  const litOut = lit.filter(m => !(m.left >= V.left - 0.5 && m.right <= V.right + 0.5 && m.top >= clip.top - 0.5 && m.bottom <= clip.bottom + 0.5));
  const litFirst = litOut[0] ? { lit: [Math.round(litOut[0].left), Math.round(litOut[0].top), Math.round(litOut[0].right), Math.round(litOut[0].bottom)], view: [Math.round(V.left), Math.round(clip.top), Math.round(V.right), Math.round(clip.bottom)] } : null;
  return { litFirst, headIn: within(H, clip), visible: shown(head) && shown(body), marks: marks.length, out: out.length, firstOut: out[0] ? [Math.round(out[0].left), Math.round(out[0].top), Math.round(out[0].right), Math.round(out[0].bottom)] : null,
    lit: lit.length, litOut: litOut.length, scrolled: Math.round(body.scrollLeft), system: Number(box.dataset.system) };
};
function expectPinned(where, s, stats) {
  if (!s.pin) { failures.push(`${where}: no notation is shown`); return; }
  const p = s.pin;
  expect(p.headIn && p.visible, `${where}: the notation's head is ${p.visible ? "not wholly inside the notation box" : "hidden"}`);
  expect(p.marks >= 8 && p.out === 0, `${where}: ${p.out} of the head's ${p.marks} marks lie outside the visible box (the first at ${p.firstOut})`);
  expect(p.litOut === 0, `${where}: ${p.litOut} lit notes lie outside the visible music (${JSON.stringify(p.litFirst)})`);
  stats.samples++; stats.marks = Math.max(stats.marks, p.marks); if (p.scrolled > 0) stats.scrolled++; if (p.lit > 0) stats.lit++;
}
const inside = (b, s) => b.x >= s.x - 0.5 && b.y >= s.y - 0.5 && b.x + b.w <= s.x + s.w + 0.5 && b.y + b.h <= s.y + s.h + 0.5;
const overlap = (a, b) => a.x < b.x + b.w - 0.5 && b.x < a.x + a.w - 0.5 && a.y < b.y + b.h - 0.5 && b.y < a.y + a.h - 0.5;

// ---- The slider at rest, and the media's layout --------------------------------------------------------------------
async function layout(browser, viewport) {
  const { page, errors } = await open(browser, viewport);
  const tag = `${viewport.width}x${viewport.height}`;
  const m = await page.evaluate(() => {
    const box = e => { const r = e.getBoundingClientRect(); return { x: r.x, y: r.y, w: r.width, h: r.height, cy: r.y + r.height / 2 }; };
    const stage = box(document.getElementById("stage")), track = box(document.getElementById("track"));
    const rows = [...document.querySelectorAll(".mark")].map(mark => {
      const name = mark.dataset.tuning;
      const left = document.querySelector(`.name[data-tuning="${name}"]`), right = document.querySelector(`.music[data-tuning="${name}"]`);
      const sets = [...right.querySelectorAll(".set[data-set]")].map(s => ({
        text: s.textContent, italic: [...s.querySelectorAll("*")].filter(e => getComputedStyle(e).fontStyle === "italic").map(e => e.textContent),
        links: [...s.querySelectorAll("a")].map(a => ({ text: a.textContent, href: a.getAttribute("href"), target: a.getAttribute("target"), rel: a.getAttribute("rel") })),
        normal: getComputedStyle(s).fontStyle,
      }));
      const plain = [...right.querySelectorAll(".set:not([data-set])")].map(s => s.textContent);
      return { name, mark: box(mark), left: box(left), leftText: left.textContent, right: box(right), sets, plain };
    });
    const doc = document.scrollingElement;
    return { stage, track, rows, scroll: { w: doc.scrollWidth, h: doc.scrollHeight, iw: innerWidth, ih: innerHeight },
      bottom: Math.max(...[...document.querySelectorAll("main *")].filter(e => e.offsetParent).map(e => e.getBoundingClientRect().bottom)) };
  });
  expect(m.scroll.w <= m.scroll.iw + 1 && m.scroll.h <= m.scroll.ih + 1, `${tag}: the page scrolls (${m.scroll.w} by ${m.scroll.h})`);
  expect(m.bottom <= viewport.height + 1, `${tag}: the page runs ${Math.round(m.bottom - viewport.height)} px below the screen`);
  expect(m.rows.length === expected.length, `${tag}: ${m.rows.length} tunings on the slider, ${expected.length} in music.json`);
  const lowest = Math.min(...expected.map(e => e.cents)), highest = Math.max(...expected.map(e => e.cents));
  for (const e of expected) {
    const r = m.rows.find(x => x.name === e.name);
    if (!r) { failures.push(`${tag}: ${e.name} has no mark`); continue; }
    const top = m.rows.find(x => x.name === expected.find(z => z.cents === highest).name).mark.cy, low = m.rows.find(x => x.name === expected.find(z => z.cents === lowest).name).mark.cy;
    const want = low - (e.cents - lowest) / (highest - lowest) * (low - top);
    expect(Math.abs(r.mark.cy - want) < 1.5, `${tag}: ${e.name}'s mark is at ${r.mark.cy.toFixed(1)}, not ${want.toFixed(1)}`);
    expect(Math.abs(r.left.cy - r.mark.cy) < 1.5 && Math.abs(r.right.cy - r.mark.cy) < 1.5, `${tag}: ${e.name}'s name or label is not at its mark's height`);
    expect(r.leftText === e.name && r.left.x + r.left.w < m.track.x, `${tag}: ${e.name}'s name is not "${e.name}" at the left of the track`);
    expect(r.right.x > m.track.x + m.track.w, `${tag}: ${e.name}'s label is not at the right of the track`);
    for (const b of [r.left, r.right]) expect(inside(b, m.stage), `${tag}: ${e.name}'s name or label runs outside the picture`);
    expect(JSON.stringify(r.plain) === JSON.stringify(e.label ? [e.label] : []), `${tag}: ${e.name}'s label reads ${JSON.stringify(r.plain)}, not ${JSON.stringify(e.label)}`);
    expect(r.sets.length === e.sets.length, `${tag}: ${e.name} shows ${r.sets.length} sets, captions.txt gives ${e.sets.length}`);
    e.sets.forEach((s, i) => {
      const shown = r.sets[i];
      if (!shown) return;
      const text = `${s.culture} ${s.instrument} ${s.author}${i < e.sets.length - 1 ? ";" : ""}`;
      expect(shown.text === text, `${tag}: ${e.name} set ${i + 1} reads "${shown.text}", not "${text}"`);
      expect(JSON.stringify(shown.italic) === JSON.stringify([s.instrument]) && shown.normal === "normal", `${tag}: ${e.name} set ${i + 1}: the italics are ${JSON.stringify(shown.italic)}, not the instrument alone`);
      expect(shown.links.length === 1 && shown.links[0].text === s.author && shown.links[0].href === s.url && shown.links[0].target === "_blank" && /noopener/.test(shown.links[0].rel || ""),
        `${tag}: ${e.name} set ${i + 1}: the link is ${JSON.stringify(shown.links)}, not the author ${s.author} to ${s.url} in a new tab`);
    });
  }
  for (const side of ["left", "right"]) for (let i = 0; i < m.rows.length; i++) for (let j = i + 1; j < m.rows.length; j++)
    expect(!overlap(m.rows[i][side], m.rows[j][side]), `${tag}: the ${side === "left" ? "names" : "labels"} of ${m.rows[i].name} and ${m.rows[j].name} overlap`);
  await page.screenshot({ path: path.join(shots, `other_tunings_${tag}.png`) });

  // Each step with media, frozen in the middle of its music.
  const steps = await page.evaluate(() => TUNINGS.steps.map(s => s.media));
  for (const [i, media] of steps.entries()) {
    if (!media) continue;
    const t = media === "canon" ? 12 : (() => { const p = passesOf(media)[0]; return p.from + Math.min(5, (p.to - p.from) / 2); })();
    await page.evaluate(([i, t]) => TUNINGS.still(i, t), [i, t]);
    await page.waitForTimeout(450);
    const q = await page.evaluate(() => {
      const box = e => { const r = e.getBoundingClientRect(); return { x: r.x, y: r.y, w: r.width, h: r.height }; };
      const visible = e => { const s = getComputedStyle(e), r = e.getBoundingClientRect(); return s.display !== "none" && s.visibility !== "hidden" && Number(s.opacity) > 0 && r.width > 0 && r.height > 0; };
      const media = TUNINGS.state().shown, score = document.querySelector(`.score[data-media="${media}"]`), video = TUNINGS.video();
      const ph = score.querySelector(".playhead").getBoundingClientRect(), credit = document.getElementById("credit");
      const doc = document.scrollingElement;
      return { media, stage: box(document.getElementById("stage")), score: box(score), scoreSvg: box(score.querySelector("svg")), playhead: { x: ph.x, visible: score.querySelector(".playhead").getAttribute("visibility") === "visible" },
        lit: TUNINGS.drawn().lit.length, video: video ? { ...box(video), visible: visible(video), ratio: video.videoWidth / video.videoHeight } : null,
        credit: { ...box(credit), display: getComputedStyle(credit).display, text: credit.textContent, links: [...credit.querySelectorAll("a")].map(a => a.getAttribute("href")) },
        names: [...document.querySelectorAll(".name")].map(box), track: box(document.getElementById("track")),
        labels: [...document.querySelectorAll(".music")].map(e => ({ ...box(e), visible: visible(e) })),
        scroll: { w: doc.scrollWidth, h: doc.scrollHeight, iw: innerWidth, ih: innerHeight }, compact: document.getElementById("stage").classList.contains("compact") };
    });
    const where = `${tag}, step ${i + 1} (${media} at ${t} s)`;
    expect(q.media === media, `${where}: the media shown is ${q.media}`);
    expect(q.scroll.w <= q.scroll.iw + 1 && q.scroll.h <= q.scroll.ih + 1, `${where}: the page scrolls`);
    expect(inside(q.score, q.stage) && q.score.h >= 60 && q.score.w >= 100, `${where}: the notation's box is ${Math.round(q.score.w)} by ${Math.round(q.score.h)} at ${Math.round(q.score.x)},${Math.round(q.score.y)}, not inside the picture`);
    expect(q.scoreSvg.h >= 50, `${where}: the notation is drawn only ${Math.round(q.scoreSvg.h)} px high`);
    expect(q.playhead.visible && q.playhead.x >= q.score.x && q.playhead.x <= q.score.x + q.score.w, `${where}: the playhead is not in view in the notation's box`);
    expect(q.lit >= 1, `${where}: no note is lit`);
    expect(q.credit.text === CREDITS[media] && q.credit.display === "none", `${where}: the credit reads "${q.credit.text}" or occupies space instead of remaining on the central Credits page`);
    if (VIDEOS[media]) expect(JSON.stringify(q.credit.links) === JSON.stringify([VIDEOS[media].url]), `${where}: the credit links to ${q.credit.links}`);
    if (q.video) {
      expect(q.video.visible && inside(q.video, q.stage) && !overlap(q.video, q.score), `${where}: the video is hidden, outside the picture, or over its notation`);
      expect(Math.abs(q.video.w / q.video.h - q.video.ratio) < 0.02, `${where}: the video's box (${Math.round(q.video.w)} by ${Math.round(q.video.h)}) is not the video's shape`);
      expect(q.video.h >= 150, `${where}: the video is only ${Math.round(q.video.h)} px high`);
    }
    for (const n of q.names.concat([q.track])) expect(!overlap(n, q.score) && (!q.video || !overlap(n, q.video)), `${where}: the media lies over the slider's names or track`);
    for (const l of q.labels) if (l.visible) expect(!overlap(l, q.score) && (!q.video || !overlap(l, q.video)), `${where}: the media lies over the slider's labels`);
    expect(q.compact === (q.stage.w < 760) && (q.compact ? q.labels.every(l => !l.visible) : q.labels.every(l => l.visible)), `${where}: the labels are ${q.compact ? "kept" : "hidden"} on a ${q.compact ? "narrow" : "wide"} picture`);
    await page.screenshot({ path: path.join(shots, `other_tunings_${tag}_${media}.png`) });
  }
  expect(errors.length === 0, `${tag}: ${errors.join("; ")}`);
  await page.close();
}

// ---- Each step shown: its caption and its knob ------------------------------------------------------------------
async function stepsShown(browser) {
  const { page, errors } = await open(browser, { width: 1280, height: 800 });
  const steps = await page.evaluate(() => TUNINGS.steps.map(s => s.key));
  expect(JSON.stringify(steps) === JSON.stringify(STAGE.map(s => s.key)), `the page's steps are ${steps}`);
  for (const [i, s] of STAGE.entries()) {
    await page.evaluate(i => TUNINGS.show(i), i);
    await page.waitForTimeout(150);
    const q = await page.evaluate(() => ({ caption: document.getElementById("caption").textContent, where: document.getElementById("where").textContent, tuning: document.getElementById("slider").dataset.tuning,
      off: TUNINGS.knobOff(), here: [...document.querySelectorAll(".mark.here")].map(e => e.dataset.tuning), media: TUNINGS.state().shown, readout: document.getElementById("readout").textContent }));
    expect(q.caption === words[s.key].caption, `step ${i + 1}: the caption reads "${q.caption}"`);
    expect(q.where === `Step ${i + 1} of ${STAGE.length}`, `step ${i + 1}: the counter reads "${q.where}"`);
    expect(q.tuning === s.from && q.off < 1.5 && JSON.stringify(q.here) === JSON.stringify([s.from]), `step ${i + 1} shown: the knob is at ${q.tuning} (${q.off.toFixed(1)} px off its mark), highlighted ${q.here}, not ${s.from}`);
    expect(q.readout === `M5 = ${bars.find(b => b.name === s.from).generator_cents.toFixed(1)}¢`, `step ${i + 1}: the readout is "${q.readout}"`);
    expect(q.media === null, `step ${i + 1} shown: media (${q.media}) shows before the sentence`);
  }
  const note = await page.textContent("#note");
  expect(note.startsWith(words["label.narration-note"].label), `the note under the picture reads "${note}"`);
  expect(errors.length === 0, errors.join("; "));
  await page.close();
  passes.push(`each of the ${STAGE.length} steps shows captions.txt's caption, and the knob, its mark and the readout at the tuning the step starts from`);
}

// ---- The Canon's sound and its lit notes ---------------------------------------------------------------------
async function canon(browser, viewport) {
  const { page, errors } = await open(browser, viewport);
  const tag = `${viewport.width}x${viewport.height}`, stats = { samples: 0, marks: 0, scrolled: 0, lit: 0 };
  const i = STAGE.findIndex(s => s.media === "canon");
  await page.evaluate(i => TUNINGS.playMedia(i, 0), i);
  const samples = [];
  await page.waitForTimeout(500);   // the media fades in over 0.4 s
  for (let k = 0; k < 90; k++) {
    await page.waitForTimeout(137);
    samples.push(await page.evaluate(() => ({ now: TUNINGS.canon.currentTime, paused: TUNINGS.canon.paused, drawn: TUNINGS.drawn(), sounding: TUNINGS.sounding(), pin: window.__pin() })));
  }
  await page.evaluate(() => TUNINGS.stop());
  let checked = 0, lit = 0;
  for (const s of samples) {
    if (s.paused || s.drawn.media !== "canon") { failures.push(`the Canon is not playing at ${s.now.toFixed(2)} s`); break; }
    expect(Math.abs(s.drawn.t - s.now) < 0.1, `the Canon's notation is drawn for ${s.drawn.t.toFixed(2)} s while its sound is at ${s.now.toFixed(2)} s`);
    const want = canonSounding(s.drawn.t);
    expect(JSON.stringify(want) === JSON.stringify(s.drawn.lit), `at ${s.drawn.t.toFixed(2)} s of the Canon the notes lit are ${s.drawn.lit}, timing.json has ${want} sounding`);
    expect(JSON.stringify(s.sounding) === JSON.stringify(["canon"]), `at ${s.now.toFixed(2)} s of the Canon the sounds are ${s.sounding}`);
    expectPinned(`${tag}, the Canon at ${s.now.toFixed(2)} s`, s, stats);
    checked++; if (s.drawn.lit.length) lit++;
  }
  expect(lit >= checked * 0.6, `the Canon's notes are lit in only ${lit} of ${checked} samples`);
  await page.screenshot({ path: path.join(shots, `other_tunings_canon_playing_${tag}.png`) });
  expect(errors.length === 0, errors.join("; "));
  await page.close();
  return `${tag}: the Canon sounds with its notation lit: ${checked} samples over ${samples[samples.length - 1].now.toFixed(1)} s, each drawn within 0.1 s of the sound and lighting exactly the notes timing.json has sounding (${lit} with notes lit); at every sample the head (${stats.marks} marks) is pinned whole inside the notation box and every lit note is in view (${stats.scrolled} samples with the music scrolled)`;
}

// ---- Each video and its notation in step ------------------------------------------------------------------------
async function video(browser, name, viewport) {
  const { page, errors } = await open(browser, viewport);
  const tag = `${viewport.width}x${viewport.height}`, stats = { samples: 0, marks: 0, scrolled: 0, lit: 0 };
  const i = STAGE.findIndex(s => s.media === name), passes = passesOf(name);
  const seconds = await page.evaluate(name => TUNINGS.facts.media[name].seconds, name);
  // Sampled from 2.5 s before each pass begins, across each change of system, and over the video's last seconds.
  const changes = passes.flatMap(p => p.events.filter((e, i) => i > 0 && e.system !== p.events[i - 1].system).map(e => e.on));
  const windows = passes.map(p => [Math.max(0, p.from - 2.5), 9]).concat(changes.map(c => [Math.max(0, c - 4.5), 9]), [[Math.max(0, seconds - 6), 6]]);
  const found = [];
  for (const [w, [from, length]] of windows.entries()) {
    if (w === 1) await page.screenshot({ path: path.join(shots, `other_tunings_${name}_playing_${tag}.png`) });
    await page.evaluate(([i, from]) => TUNINGS.playMedia(i, from), [i, from]);
    await page.waitForTimeout(500);
    const until = Date.now() + length * 1000;
    while (Date.now() < until) {
      await page.waitForTimeout(23 + Math.floor(Math.random() * 60));
      found.push(await page.evaluate(() => { const v = TUNINGS.video(); return v ? { now: v.currentTime, paused: v.paused, ended: v.ended, muted: v.muted, drawn: TUNINGS.drawn(), sounding: TUNINGS.sounding(), pin: window.__pin() } : null; }));
    }
  }
  await page.evaluate(() => TUNINGS.stop());
  let rest = 0, inStep = 0;
  const onsetsSeen = new Set(), systemsSeen = new Set();
  for (const s of found) {
    if (!s || s.ended) continue;
    if (s.paused || s.drawn.media !== name) { failures.push(`${name}: the video is not playing at ${s.now.toFixed(2)} s`); continue; }
    expect(!s.muted && JSON.stringify(s.sounding) === JSON.stringify([`video:${name}`]), `${name}: at ${s.now.toFixed(2)} s of the video the sounds are ${s.sounding}`);
    expectPinned(`${tag}, ${name} at ${s.now.toFixed(2)} s`, s, stats);
    if (s.pin && s.pin.system !== s.drawn.system) failures.push(`${tag}, ${name} at ${s.now.toFixed(2)} s: the pinned head shows system ${s.pin.system}, the music system ${s.drawn.system}`);
    expect(Math.abs(s.drawn.t - s.now) < 0.1, `${name}: the notation is drawn for ${s.drawn.t.toFixed(2)} s while the video is at ${s.now.toFixed(2)} s`);
    // The pass of the moment drawn (itself within 0.1 s of the video's time).
    const at = s.drawn.t, pass = passes.find(h => at >= h.from && at < h.to) || passes.find(h => at >= h.from - 0.1 && at < h.to + 0.1);
    if (!pass) { expect(s.drawn.lit.length === 0 && s.drawn.x === null, `${name}: at ${s.now.toFixed(2)} s, outside the music, the notation is not at rest`); rest++; continue; }
    // A lit note's onset in this pass lies within 0.1 s of a moment at which it sounds.
    for (const k of s.drawn.lit) {
      const e = pass.events.find(x => x.k === k);
      expect(e && e.on <= s.now + 0.1 && e.off > s.now - 0.1, `${name}: at ${s.now.toFixed(2)} s of the ${pass.name} pass the lit note ${k} sounds ${e ? `${e.on.toFixed(2)}–${e.off.toFixed(2)} s` : "never"}`);
      if (e && Math.abs(e.on - s.now) <= 0.1) onsetsSeen.add(`${pass.name}:${k}`);
      // The notation shows the system the lit note stands on.
      if (e) { expect(s.drawn.system === e.system, `${name}: at ${s.now.toFixed(2)} s the lit note ${k} stands on system ${e.system}, the notation shows system ${s.drawn.system}`); systemsSeen.add(e.system); }
    }
    const want = pass.events.filter(e => s.now >= e.on + 0.1 && s.now < e.off - 0.1).map(e => e.k);
    for (const k of want) expect(s.drawn.lit.includes(k), `${name}: at ${s.now.toFixed(2)} s of the ${pass.name} pass note ${k} sounds but is not lit`);
    inStep++;
  }
  const before = passes[0].from > 2;
  expect((!before || rest >= 5) && inStep >= 100, `${name}: the video was sampled ${rest} times at rest and ${inStep} times in the music`);
  expect(onsetsSeen.size >= 10, `${name}: only ${onsetsSeen.size} notes were caught within 0.1 s of their onsets`);
  const systems = new Set(passes.flatMap(p => p.events.map(e => e.system)));
  expect(systemsSeen.size === systems.size, `${name}: the notes were lit on ${systemsSeen.size} of the notation's ${systems.size} systems`);
  const passesSeen = new Set([...onsetsSeen].map(x => x.split(":")[0]));
  expect(passesSeen.size === passes.length, `${name}: the notes were caught at their onsets only in ${[...passesSeen]} of ${passes.map(p => p.name)}`);
  expect(errors.length === 0, errors.join("; "));
  await page.close();
  return `${tag}: the ${name} video plays with its sound and its notation in step: ${inStep} samples in the music (${passes.map(p => p.name).join(" and ")}), each drawn within 0.1 s of the video's time and lighting notes that timing.json has sounding within 0.1 s, on the system (of ${systems.size}) each note stands on; ${onsetsSeen.size} notes lit within 0.1 s of their onsets; ${rest} samples outside the music with the notation at rest; at every sample the head of the system shown (${stats.marks} marks) is pinned whole inside the notation box and every lit note is in view (${stats.scrolled} samples with the music scrolled)`;
}

// ---- The controls stop every sound --------------------------------------------------------------------------
async function controlsStopSound(browser) {
  const { page, errors } = await open(browser, { width: 1280, height: 800 });
  const press = async (button, start, expectStep) => {
    await start();
    await page.waitForTimeout(1500);
    const before = await page.evaluate(() => TUNINGS.sounding());
    await page.click(button);
    await page.waitForTimeout(300);
    const after = await page.evaluate(() => ({ sounding: TUNINGS.sounding(), state: TUNINGS.state(), play: document.getElementById("play").textContent, where: document.getElementById("where").textContent }));
    expect(before.length > 0, `before ${button} was pressed nothing sounded`);
    expect(after.sounding.length === 0 && !after.state.playing && after.play === "Play" && after.where === `Step ${expectStep} of ${STAGE.length}` && after.state.shown === null,
      `${button} pressed while ${before} sounded: ${JSON.stringify(after)}`);
    return before;
  };
  const canonAt = STAGE.findIndex(s => s.media === "canon"), videoAt = STAGE.findIndex(s => s.media === "slendro");
  const a = await press("#next", () => page.evaluate(i => TUNINGS.playMedia(i, 3), canonAt), canonAt + 2);
  const b = await press("#previous", () => page.evaluate(i => TUNINGS.playMedia(i, 20), videoAt), videoAt);
  const c = await press("#replay", async () => { await page.evaluate(() => TUNINGS.show(3)); await page.click("#play"); }, 1);
  expect(errors.length === 0, errors.join("; "));
  await page.close();
  passes.push(`Next (over ${a}), Previous (over ${b}) and Start again (over ${c}) stop every sound and leave the page paused on the step they show`);
}

(async () => {
  const browser = await launch();
  for (const viewport of [{ width: 1280, height: 800 }, { width: 360, height: 740 }, { width: 740, height: 360 }]) await layout(browser, viewport);
  passes.push(`${expected.length} tunings on the One fingering page's slider, each name left of the track and label right of it at its width of the M5; ${expected.reduce((n, e) => n + e.sets.length, 0)} culture-instrument-author sets with the instrument in italics and the author linked; nothing overlaps; the page and each step's media fit 1280x800, 360x740 and 740x360 with no scrolling`);
  await stepsShown(browser);
  const builtVideos = await (async () => { const { page } = await open(browser, { width: 800, height: 600 }); const m = await page.evaluate(() => Object.entries(TUNINGS.facts.media).filter(([, x]) => x.kind === "video").map(([n]) => n)); await page.close(); return m; })();
  for (const viewport of [{ width: 1280, height: 800 }, { width: 360, height: 740 }, { width: 740, height: 360 }]) {
    passes.push(await canon(browser, viewport));
    for (const name of builtVideos) passes.push(await video(browser, name, viewport));
  }
  await controlsStopSound(browser);
  await browser.close();
  // The narrated play-through, from Play to the end.
  const result = await playThrough(page_file, { probe: "TUNINGS", viewport: { width: 1280, height: 800 } });
  failures.push(...result.failures);
  const left = result.log.filter(e => e.what === "left");
  STAGE.forEach((s, i) => {
    const l = left.find(e => e.index === i);
    expect(l && l.tuning === s.to && l.knob_off < 1.5, `in the play, step ${i + 1} ends with the knob at ${l ? `${l.tuning} (${l.knob_off.toFixed(1)} px off)` : "?"}, not ${s.to}`);
  });
  const media = result.log.filter(e => e.what === "media").map(e => e.name);
  const built = await (async () => { const b = await launch(); const p = await b.newPage(); await p.goto(URL_OF); const m = await p.evaluate(() => Object.keys(TUNINGS.facts.media)); await b.close(); return m; })();
  const planned = STAGE.map(s => s.media).filter(m => m && built.includes(m));
  expect(JSON.stringify(media) === JSON.stringify(planned), `the play shows the media ${media}, not ${planned}`);
  for (const name of planned) {
    const sound = result.sounds.find(s => s.name === (name === "canon" ? "canon" : `video:${name}`));
    expect(sound && sound.complete, `the ${name} does not sound to its end in the play`);
  }
  console.log(report(result, "Other tunings"));
  if (failures.length) { console.log("FAIL\n  " + failures.join("\n  ")); process.exit(1); }
  for (const p of passes) console.log("PASS: " + p);
  console.log(`PASS: the narrated play-through (${result.total.toFixed(1)} s): the sound starts ${result.firstSound.toFixed(2)} s after Play; every sentence said in its step and to its end; ${planned.join(" and ")} sound${planned.length === 1 ? "s" : ""} to ${planned.length === 1 ? "its" : "their"} end after ${planned.length === 1 ? "its" : "their"} step's sentence; no two sounds together; the longest stillness with silence ${result.longestStill.seconds.toFixed(2)} s; each step ends with the knob at the owner's tuning`);
})();
