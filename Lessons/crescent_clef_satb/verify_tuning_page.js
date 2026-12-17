// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
// Loads One_Fingering.html headless and checks it: each bar's tuning, label and scale dots; the moved scale dots
// against MeloPresto Score's own at each tuning; each step as Previous and Next show it; and the page's plain four
// bars drawn at the scale of Score's PNG. Then, in Google Chrome: the narrated play-through from the start, a play
// from a middle step, and Previous and Next while the page plays.
//   NODE_PATH=$(npm root -g) node Lessons/crescent_clef_satb/verify_tuning_page.js <page> <directory for pictures> <pixels per inch of the PNG export>
const { chromium } = require("playwright");
const [file, out, dpi] = process.argv.slice(2);
const failures = [], expect = (ok, message) => { if (!ok) failures.push(message); };
(async () => {
  require("fs").mkdirSync(out, { recursive: true });
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1400, height: 900 }, deviceScaleFactor: 1.5 });
  const problems = []; page.on("pageerror", e => problems.push(String(e))); page.on("console", m => { if (m.type() === "error") problems.push(m.text()); });
  await page.goto("file://" + require("path").resolve(file));
  await page.waitForFunction(() => window.TUNE);
  const facts = await page.evaluate(() => TUNE.facts), starts = await page.evaluate(() => TUNE.starts);
  const measure = () => page.evaluate(() => {
    const svg = document.getElementById("stage"), shown = n => Number(getComputedStyle(n).opacity) > 0.99, num = (n, a) => Number(n.getAttribute(a));
    // A scale dot is the mark whose size is the commonest among the head's marks.
    const size = n => { const b = n.getBBox(); return `${b.width.toFixed(0)}x${b.height.toFixed(0)}`; };
    const all = [...svg.querySelectorAll("#rest-heads path, #moving-head path")], counts = {};
    all.forEach(n => { counts[size(n)] = (counts[size(n)] || 0) + 1; });
    const dotSize = Object.entries(counts).sort((p, q) => q[1] - p[1])[0][0];
    const centre = (n, shift = 0) => { const b = n.getBBox(); return b.y + b.height / 2 + shift; };
    const merged = ys => ys.sort((p, q) => p - q).filter((y, i, list) => i === 0 || y - list[i - 1] > 3);
    return {
      bar: Number(svg.dataset.bar), sliding: svg.dataset.sliding === "1", cents: Number(svg.dataset.cents),
      rest: [...svg.querySelectorAll(".rest-head")].filter(shown).map(g => g.dataset.tuning), moving: shown(document.getElementById("moving-head")),
      labels: [...svg.querySelectorAll(".bar-label")].filter(shown).map(g => g.dataset.tuning), covered: [...svg.querySelectorAll(".cover")].filter(c => Number(getComputedStyle(c).opacity) > 0.5).map(c => Number(c.dataset.bar)),
      knob: num(svg.querySelector(".slider-knob"), "cy"), marks: Object.fromEntries([...svg.querySelectorAll(".slider-mark")].map(l => [l.dataset.tuning, num(l, "y1")])), readout: svg.querySelector(".slider-readout").textContent,
      movedDots: merged([...svg.querySelectorAll(".moving")].filter(g => Number(getComputedStyle(g).opacity) > 0.99).flatMap(g => { const shift = new DOMMatrix(g.getAttribute("transform") ? getComputedStyle(g).transform : "none").m42 || Number((g.getAttribute("transform") || "translate(0, 0)").match(/,\s*(-?[\d.]+)\)/)[1]); return [...g.querySelectorAll("path")].filter(n => size(n) === dotSize).map(n => centre(n, shift)); })),
      scoreDots: Object.fromEntries([...svg.querySelectorAll(".rest-head")].map(g => [g.dataset.tuning, merged([...g.querySelectorAll("path")].filter(n => size(n) === dotSize).map(n => centre(n)))])),
      dotColumns: [...svg.querySelectorAll(".rest-head")].map(g => Math.min(...[...g.querySelectorAll("path")].filter(n => size(n) === dotSize).map(n => { const b = n.getBBox(); return new DOMPoint(b.x + b.width / 2, b.y + b.height / 2).matrixTransform(svg.getCTM().inverse().multiply(n.getCTM())).x; }))),
      caption: document.getElementById("caption").textContent, closing: svg.dataset.closing === "1",
      names: [...svg.querySelectorAll(".ratio-name")].filter(shown).map(n => n.dataset.ratio), heavy: [...svg.querySelectorAll("#limit-lines polyline")].map(l => num(l, "stroke-width")),
    };
  });
  await page.evaluate(() => TUNE.still(-1));
  let m = await measure();
  expect(m.dotColumns.every(x => Math.abs(x - m.dotColumns[0]) < 0.1), "the scale-dot column moves sideways when a tuning's label packing changes");
  expect(m.bar === -1 && m.labels.length === 0 && m.caption.includes("tuning slider") && m.caption.includes("width of the M5") && m.rest.join() === facts.bars[0].name, "the page does not open on the sentence about the tuning slider, in the first bar's tuning");
  for (let k = 0; k < facts.bars.length; k++) {
    const bar = facts.bars[k], where = `bar ${k + 1} (${bar.name})`;
    await page.evaluate(t => TUNE.still(t), starts[k] + 0.4);
    m = await measure();
    expect(m.bar === k && !m.sliding && Math.abs(m.cents - bar.generator_cents) < 1e-6, `${where}: the slider is not at the bar's tuning`);
    expect(m.rest.join() === bar.name && !m.moving, `${where}: the scale dots shown are not MeloPresto Score's for this tuning`);
    expect(JSON.stringify(m.labels) === JSON.stringify(facts.bars.slice(0, k + 1).map(b => b.name)) && JSON.stringify(m.covered) === JSON.stringify(facts.bars.map((_, i) => i).filter(i => i > k)), `${where}: the bars shown plainly, or their M5 labels, are not those reached so far`);
    expect(Math.abs(m.knob - m.marks[bar.name]) < 0.01 && m.readout === `M5 = ${bar.generator_cents.toFixed(1)}¢`, `${where}: the slider's knob or reading is wrong`);
    // The moved scale dots lie where MeloPresto Score draws this tuning's scale dots.
    const score = m.scoreDots[bar.name], worst = Math.max(...score.map(y => Math.min(...m.movedDots.map(v => Math.abs(v - y)))));
    expect(m.movedDots.length === score.length && worst < 3, `${where}: the moved scale dots are ${m.movedDots.map(v => v.toFixed(0))}, MeloPresto Score's are ${score.map(v => v.toFixed(0))}`);
    console.log(`${where}: ${score.length} scale dots; the moved dots lie within ${worst.toFixed(2)} page units of MeloPresto Score's (one cent is ${facts.per_cent.toFixed(3)} units)`);
    await (await page.$("#stage")).screenshot({ path: `${out}/bar_${k + 1}_${bar.name}.png` });
    if (k > 0) {
      await page.evaluate(t => TUNE.still(t), starts[k] - 0.6);
      m = await measure();
      const lo = Math.min(bar.generator_cents, facts.bars[k - 1].generator_cents), hi = Math.max(bar.generator_cents, facts.bars[k - 1].generator_cents);
      expect(m.sliding && m.moving && m.rest.length === 0 && m.cents > lo && m.cents < hi && m.bar === k - 1, `before ${where}: the slider is not sliding between the two tunings with the scale dots moving`);
    }
  }
  // Once the last bar has sounded, the ratio-lines that only its tuning has are drawn heavier and named, under the
  // sentence about the 7-limit and the 11-limit; before that they are plain and unnamed.
  const plain = m.heavy;
  expect(!m.closing && m.names.length === 0, "the added ratio-lines are named before the last bar has sounded");
  await page.evaluate(t => TUNE.still(t), await page.evaluate(() => TUNE.end) + 1.5);
  await page.waitForTimeout(900);
  m = await measure();
  expect(m.closing && m.caption === facts.captions["sus.limits"], "after the last bar the page does not show the sentence about the 7-limit and the 11-limit");
  expect(JSON.stringify([...m.names].sort()) === JSON.stringify(facts.limit_lines.map(l => l.ratio).sort()) && m.names.length >= 2, `after the last bar the named ratio-lines are ${m.names.join(", ") || "none"}`);
  expect(new Set(facts.limit_lines.map(l => l.limit)).size === 2 && m.heavy.every((w, i) => w > plain[i] * 2), "after the last bar the 7-limit and 11-limit ratio-lines are not drawn heavier");
  await (await page.$("#stage")).screenshot({ path: `${out}/after_last_bar.png` });
  console.log(`after the last bar: ${facts.limit_lines.map(l => `${l.ratio} (${l.limit}-limit)`).join(", ")} named and drawn heavier`);
  // On a phone's screen, upright and sideways, the whole page is seen without scrolling.
  for (const [name, width, height] of [["upright", 360, 740], ["sideways", 740, 360]]) {
    const phone = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
    await phone.goto("file://" + require("path").resolve(file));
    await phone.waitForFunction(() => window.TUNE);
    await phone.evaluate(t => TUNE.still(t), starts[2] + 0.4);
    await phone.waitForTimeout(250);
    const seen = await phone.evaluate(() => { const e = document.documentElement, box = document.getElementById("stage").getBoundingClientRect(), k = box.width / document.getElementById("stage").viewBox.baseVal.width;
      return { wide: e.scrollWidth, tall: e.scrollHeight, w: innerWidth, h: innerHeight, picture: [box.width, box.height], staff: (TUNE.facts.do_y - TUNE.facts.staff_top) * k, bottom: document.getElementById("note").getBoundingClientRect().bottom }; });
    expect(seen.wide <= seen.w && seen.tall <= seen.h && seen.bottom <= seen.h, `on a phone held ${name} (${width} by ${height}) the page must be scrolled: it is ${seen.wide} by ${seen.tall}`);
    console.log(`phone held ${name} (${width} by ${height}): the page is ${seen.wide} by ${seen.tall}, no scrolling; the picture is ${seen.picture[0].toFixed(0)} by ${seen.picture[1].toFixed(0)}, the staff ${seen.staff.toFixed(0)} pixels tall`);
    await phone.screenshot({ path: `${out}/phone_${name}.png` });
    await phone.close();
  }
  // The programme: the sentence about the tuning slider; the four bars; the owner's three sentences, the four bars
  // again, and the third and fourth bars once more, struck again at the third bar's tuning.
  const programme = await page.evaluate(() => TUNE.programme.map(s => ({ kind: s.kind, sound: s.sound || null, caption: s.caption, from: s.from })));
  const keys = ["sus.limits", "sus.listen-again", "sus.listen-again", "sus.tension", "sus.polyphonic-bend", "sus.polyphonic-bend"];
  const want = [{ kind: "hold" }, { kind: "play" }, { kind: "hold" }, { kind: "hold" }, { kind: "play", sound: "full" }, { kind: "hold" }, { kind: "hold" }, { kind: "play", sound: "bars34" }];
  expect(programme.length === want.length && want.every((w, i) => programme[i].kind === w.kind && (!w.sound || programme[i].sound === w.sound)), `the programme is ${programme.map(s => s.kind + (s.sound ? ":" + s.sound : "")).join(", ")}`);
  expect(programme[0].caption === facts.captions["sus.tuning"], "the programme does not begin with the sentence about the tuning slider");
  programme.slice(2).forEach((s, i) => expect(s.caption === facts.captions[keys[i]], `programme segment ${i + 3} shows another sentence than [${keys[i]}]`));
  // ---- The steps, as Previous and Next show them ------------------------------------------------------------------
  // One step for each narrated sentence. Each step shows the picture, the slider and the words as they stand when
  // that step begins in a play from the start: before the four bars, the first bar's tuning with every bar covered;
  // at a bar's sentence, that bar in its tuning with the bars before it; after the four bars, the last bar's tuning
  // with its added ratio-lines named.
  const STEP_KEYS = ["sus.tuning", "sus.bar-one", "sus.bar-two", "sus.bar-three", "sus.bar-four", "sus.limits", "sus.listen-again", "sus.tension", "sus.polyphonic-bend"];
  const stepKeys = await page.evaluate(() => TUNE.steps.map(st => st.say));
  expect(JSON.stringify(stepKeys) === JSON.stringify(STEP_KEYS), `the steps are ${stepKeys.join(", ")}`);
  const shownBy = [];
  for (let i = 0; i < STEP_KEYS.length; i++) {
    await page.evaluate(i => TUNE.go(i), i);
    await page.waitForTimeout(700);
    m = await measure();
    const extra = await page.evaluate(() => ({ where: document.getElementById("where").textContent, signature: TUNE.signature(), sounding: TUNE.sounding(), playing: TUNE.state().playing, previous: document.getElementById("previous").disabled, next: document.getElementById("next").disabled }));
    const bar = i === 0 ? -1 : Math.min(i - 1, facts.bars.length - 1), tuning = facts.bars[Math.max(0, bar)], where = `step ${i + 1} ([${STEP_KEYS[i]}])`;
    expect(m.caption === facts.captions[STEP_KEYS[i]], `${where} shows the words “${m.caption}”`);
    expect(extra.where === `Step ${i + 1} of ${STEP_KEYS.length}` && extra.previous === (i === 0) && extra.next === (i === STEP_KEYS.length - 1), `${where}: the counter reads “${extra.where}”, or Previous or Next is wrongly enabled`);
    expect(m.bar === bar && !m.sliding && Math.abs(m.cents - tuning.generator_cents) < 1e-6 && m.rest.join() === tuning.name && Math.abs(m.knob - m.marks[tuning.name]) < 0.01, `${where}: the picture is at bar ${m.bar}, ${m.cents} cents; it should be at bar ${bar}, ${tuning.name}`);
    expect(JSON.stringify(m.labels) === JSON.stringify(facts.bars.slice(0, bar + 1).map(b => b.name)) && JSON.stringify(m.covered) === JSON.stringify(facts.bars.map((_, k) => k).filter(k => k > bar)), `${where}: the bars shown plainly are not those reached so far`);
    expect(m.closing === (i >= 1 + facts.bars.length) && (m.names.length > 0) === (i >= 1 + facts.bars.length), `${where}: the added ratio-lines are ${m.closing ? "" : "not "}named`);
    expect(!extra.playing && extra.sounding.length === 0, `${where}: something sounds, or the page plays, after the step is shown`);
    shownBy.push(extra.signature);
    await (await page.$("#stage")).screenshot({ path: `${out}/step_${i + 1}.png` });
  }
  await page.click("#replay");
  expect((await page.evaluate(() => document.getElementById("where").textContent)) === `Step 1 of ${STEP_KEYS.length}` && (await page.evaluate(() => TUNE.signature())) === shownBy[0], "Start again does not show step 1");
  console.log(`steps: ${STEP_KEYS.length}, each shown with its own words and picture (${STEP_KEYS.map((k, i) => `${i + 1} ${k}`).join(", ")})`);
  await page.evaluate(() => TUNE.show(7, 0.3));
  m = await measure();
  expect(m.bar === facts.replay.from_bar && Math.abs(m.cents - facts.bars[facts.replay.from_bar].generator_cents) < 1e-6 && m.caption === facts.captions["sus.polyphonic-bend"], `the replay does not begin at the third bar's tuning (bar ${m.bar}, ${m.cents} cents)`);
  await page.evaluate(() => TUNE.show(7, 99));
  m = await measure();
  expect(Math.abs(m.cents - facts.bars[facts.bars.length - 1].generator_cents) < 1e-6, "the replay does not end at the last bar's tuning");
  const sounds = await page.evaluate(() => Object.keys(TUNE.sounds).sort());
  expect(JSON.stringify(sounds) === JSON.stringify(["bars34", "full", "narrated"]), `the page carries the sounds ${sounds.join(", ")}`);
  console.log(`after the four bars: ${programme.length - 2} more segments (${keys.join(", ")}), the four bars again, and the third and fourth bars again from ${facts.bars[facts.replay.from_bar].name}`);
  // The highest and the lowest of the four tunings are the slider's ends.
  await page.evaluate(() => TUNE.still(0));
  m = await measure();
  const ys = Object.entries(m.marks).sort((p, q) => p[1] - q[1]).map(p => p[0]), byWidth = [...facts.bars].sort((p, q) => q.generator_cents - p.generator_cents).map(b => b.name);
  expect(JSON.stringify(ys) === JSON.stringify(byWidth), "the slider's marks are not in the order of the width of the M5, the widest at the top");
  // The plain four bars, at the scale of MeloPresto Score's PNG.
  await page.evaluate(([k, view]) => { TUNE.reference(); const svg = document.getElementById("stage"); svg.setAttribute("viewBox", view.join(" ")); svg.style.width = view[2] * k + "px"; svg.style.height = view[3] * k + "px"; svg.style.border = "0"; svg.style.borderRadius = "0"; svg.style.position = "fixed"; svg.style.left = "0"; svg.style.top = "0"; }, [Number(dpi) / 1200 / 1.5, facts.view]);
  await page.waitForTimeout(200);
  await (await page.$("#stage")).screenshot({ path: `${out}/four_bars_page.png` });
  expect(problems.length === 0, "page errors: " + problems.join("; "));
  await browser.close();
  // ---- The narrated play-through, in Google Chrome ----------------------------------------------------------------
  // Play says the sentence about the tuning slider; then the four bars on the narrated timeline, each bar's sentence
  // said while its tuning stands, over the held chord (the one overlap allowed); then each later sentence in a hold
  // of its own; the two replays keep the plain timing and sound, and are not narrated.
  const narratedKeys = ["sus.tuning", "sus.bar-one", "sus.bar-two", "sus.bar-three", "sus.bar-four", "sus.limits", "sus.listen-again", "sus.tension", "sus.polyphonic-bend"];
  const said = Object.keys(facts.spoken || {});
  expect(JSON.stringify(said) === JSON.stringify(narratedKeys), `the page carries the narration of ${said.join(", ") || "nothing"}`);
  if (facts.narrated) {
    const told = facts.narrated, glideRoom = 1.1 + 0.12;
    told.durations.forEach((d, k) => { const musical = k === told.durations.length - 1 ? 2.5 * 2.2 : 2.5, need = (told.said[k] - told.starts[k]) + facts.spoken[narratedKeys[1 + k]] + 0.6 + (k === told.durations.length - 1 ? 0 : glideRoom);
      expect(Math.abs(d - Math.max(musical, need)) < 1e-6, `narrated bar ${k + 1} lasts ${d.toFixed(2)} s, not the longer of ${musical} s and ${need.toFixed(2)} s`); });
    const { playThrough, report } = require("./narration_check.js");
    const result = await playThrough(file, { probe: "TUNE", allowed: [["^chord:narrated$", "^voice:sus\\.bar-"]] });
    failures.push(...result.failures);
    // Each bar's sentence ends before the slider leaves for the next bar's tuning.
    const bars = result.steps.filter(st => st.say && st.say.startsWith("sus.bar-"));
    expect(bars.length === 4, `the narrated play says ${bars.length} bars' sentences`);
    bars.forEach((st, k) => { if (k + 1 < bars.length && st.voice) { const leaves = bars[k + 1].at - (told.said[k + 1] - told.starts[k + 1]) - glideRoom; expect(st.voice[1] <= leaves + 0.1, `[${st.say}] is still said when the slider leaves for the next tuning (${st.voice[1].toFixed(2)} s, the slider leaves at ${leaves.toFixed(2)} s)`); } });
    console.log(report(result, "One fingering"));
    // Each step's first picture in the play, as the page wrote it, is the picture Previous and Next show for it.
    const shown = result.log.filter(e => e.what === "shown");
    expect(JSON.stringify(shown.map(e => e.step)) === JSON.stringify(STEP_KEYS.map((_, i) => i)), `the play shows the steps ${shown.map(e => e.step + 1).join(", ")}`);
    shown.forEach(e => expect(e.signature === shownBy[e.step], `step ${e.step + 1} begins in the play as “${e.signature}”; shown, it is “${shownBy[e.step]}”`));
    console.log("each step's start in the play: " + shown.map(e => `step ${e.step + 1} ${(e.at - result.t0).toFixed(2)} s`).join(", ") + `; the play ends at ${result.total.toFixed(2)} s`);
    // ---- A play from a middle step --------------------------------------------------------------------------------
    // From the third bar's step: that bar's sentence and every sentence after it, the held chord sounding from the
    // third bar's place in its sound (no fresh strike), and the picture never back at an earlier bar.
    const middle = 3, fromBar = middle - 1;
    const rest = await playThrough(file, { probe: "TUNE", allowed: [["^chord:narrated$", "^voice:sus\\.bar-"]], before: `TUNE.go(${middle})` });
    failures.push(...rest.failures.map(f => `from step ${middle + 1}: ${f}`));
    const saidFrom = rest.steps.filter(st => st.say).map(st => st.say);
    expect(JSON.stringify(saidFrom) === JSON.stringify(STEP_KEYS.slice(middle)), `a play from step ${middle + 1} says ${saidFrom.join(", ")}`);
    const firstStep = rest.log.find(e => e.what === "step");
    expect(firstStep && firstStep.index === 1 && Math.abs(firstStep.offset - told.said[fromBar]) < 1e-6, `a play from step ${middle + 1} does not start the narrated chord at the third bar's place (${firstStep && firstStep.offset} s)`);
    const chords = rest.sounds.filter(x => x.name.startsWith("chord:")).map(x => x.name);
    expect(chords[0] === "chord:narrated" && chords.length === 3, `a play from step ${middle + 1} sounds ${chords.join(", ")}`);
    // Within the narrated four bars, that is, until the sentence that follows them (the replay after it starts again at the first bar).
    const limitsAt = (rest.steps.find(st => st.say === "sus.limits") || { at: Infinity }).at;
    const early = rest.samples.filter(x => x.playing && x.at >= rest.t0 && x.at - rest.t0 < limitsAt).map(x => Number(x.sig.split("|")[1])).filter(b => b < fromBar);
    expect(early.length === 0, `a play from step ${middle + 1} draws an earlier bar ${early.length} times within the narrated four bars`);
    const restShown = rest.log.filter(e => e.what === "shown");
    expect(JSON.stringify(restShown.map(e => e.step)) === JSON.stringify(STEP_KEYS.map((_, i) => i).slice(middle)) && restShown.every(e => e.signature === shownBy[e.step]), `a play from step ${middle + 1} shows the steps ${restShown.map(e => e.step + 1).join(", ")}, or another first picture`);
    console.log(report(rest, `One fingering from step ${middle + 1} ([${STEP_KEYS[middle]}])`));
    console.log(`from step ${middle + 1}: the narrated chord starts ${firstStep.offset.toFixed(2)} s into its sound, at the third bar's held level, rising over 0.1 s; the picture never goes back to an earlier bar`);
    // ---- Previous and Next while the page plays, and the page on reading time -----------------------------------
    const chrome = await chromium.launch({ channel: "chrome", args: ["--autoplay-policy=no-user-gesture-required"] });
    const tab = await chrome.newPage({ viewport: { width: 1280, height: 800 } });
    tab.on("pageerror", e => problems.push(String(e)));
    await tab.goto("file://" + require("path").resolve(file));
    await tab.waitForFunction(() => window.TUNE);
    await tab.waitForTimeout(1500);
    const now = () => tab.evaluate(() => ({ ...TUNE.state(), sounding: TUNE.sounding(), where: document.getElementById("where").textContent, play: document.getElementById("play").textContent, signature: TUNE.signature() }));
    await tab.click("#play"); await tab.waitForTimeout(2500);
    let st = await now();
    expect(st.playing && st.sounding.length > 0, "the page does not play and sound after Play");
    await tab.click("#next"); await tab.waitForTimeout(300);
    st = await now();
    expect(!st.playing && st.play === "Play" && st.sounding.length === 0 && st.stage === 1 && st.signature === shownBy[1], `Next while playing: ${JSON.stringify({ playing: st.playing, sounding: st.sounding, stage: st.stage })}; it must stop every sound, stay paused and show step 2`);
    await tab.click("#play"); await tab.waitForTimeout(2000);
    await tab.click("#previous"); await tab.waitForTimeout(300);
    st = await now();
    expect(!st.playing && st.sounding.length === 0 && st.stage === 0 && st.signature === shownBy[0], `Previous while playing: ${JSON.stringify({ playing: st.playing, sounding: st.sounding, stage: st.stage })}; it must stop every sound, stay paused and show step 1`);
    await tab.evaluate(() => TUNE.go(5)); await tab.click("#play"); await tab.waitForTimeout(1500);
    await tab.click("#replay"); await tab.waitForTimeout(300);
    st = await now();
    expect(!st.playing && st.sounding.length === 0 && st.stage === 0 && st.where === "Step 1 of 9", "Start again while playing does not stop every sound and show step 1");
    await chrome.close();
    expect(problems.length === 0, "page errors: " + problems.join("; "));
    console.log(`while playing, Next and Previous stop every sound and stay paused on the step they show; Start again shows step 1`);
    console.log(`narrated timeline: bars of ${told.durations.map(d => d.toFixed(2)).join(", ")} s (${told.end.toFixed(2)} s); the chord under the voice: ${facts.under_voice.chord_lufs.map((c, i) => (facts.under_voice.voice_lufs[i] - c).toFixed(1)).join(", ")} LU under it as played, lowered by ${facts.under_voice.lowered_db} dB under each sentence to ${facts.under_voice.chord_lufs_after.map((c, i) => (facts.under_voice.voice_lufs[i] - c).toFixed(1)).join(", ")} LU under`);
  } else failures.push("the page has no narrated timeline");
  if (failures.length) { for (const failure of [...new Set(failures)].slice(0, 20)) console.log("FAIL: " + failure); process.exit(1); }
  console.log(`PASS: ${facts.bars.length} bars, each in its tuning, with its label and MeloPresto Score's scale dots`);
})();
