// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
// Headless check that the three browser pages still play: the MeloPresto
// Simulator (sdk/web/melo-sim/dist), the Jammer browser example
// (sdk/examples/melopresto-jammer) and the Jammer Shujaa browser example
// (sdk/examples/jammer-shujaa).
//
// The check drives each page through its real input (computer-keyboard keys,
// or a pointer press on every on-screen button) and measures the sound that
// reaches the page's real audio output, through an analyser tapped onto every
// connection to AudioContext.destination. It fails when a page logs an error,
// when an input makes no sound, when an input's note or dominant frequency
// differs from tools/browser_apps_baseline.json, when the note the Simulator
// puts on a computer key differs from that baseline, or when the Simulator
// shows anything but the Kernel's own sentence for an import the Kernel
// refuses, or when the Simulator's "Tonic PitchClass" menu does not show and
// set the PitchClass the tonic sounds at (see tonicMenu below), or when a
// tonic key held down stops sounding or keeps its pitch across a change of
// that menu, in the audio-worklet mode or the script-processor mode (see
// heldTonic below).
//
// Run from the repository root, after rebuilding the web bundles:
//   NODE_PATH=$(npm root -g) node tools/check_browser_apps.js
// Record a new baseline after an intended change to notes or tuning:
//   NODE_PATH=$(npm root -g) node tools/check_browser_apps.js --update
const { chromium } = require('playwright');
const http = require('http'), fs = require('fs'), path = require('path');

const root = path.resolve(__dirname, '..');
const baselinePath = path.join(__dirname, 'browser_apps_baseline.json');
const update = process.argv.includes('--update');
const types = { '.html': 'text/html', '.js': 'text/javascript', '.wasm': 'application/wasm', '.json': 'application/json', '.css': 'text/css', '.svg': 'image/svg+xml' };
const server = http.createServer((req, res) => {
  const file = path.join(root, decodeURIComponent(req.url.split('?')[0]));
  fs.readFile(file, (err, data) => {
    if (err) { res.writeHead(404); res.end(); return; }
    res.writeHead(200, { 'Content-Type': types[path.extname(file)] || 'application/octet-stream' }); res.end(data);
  });
});

// Runs in the page before its own scripts: taps the audio output and records
// the note messages the page posts to its audio worklet.
const tap = () => {
  const connect = AudioNode.prototype.connect;
  window.__taps = [];
  AudioNode.prototype.connect = function (dest, ...rest) {
    if (dest instanceof AudioDestinationNode) {
      const ctx = this.context;
      if (!ctx.__tap) { const an = ctx.createAnalyser(); an.fftSize = 16384; an.smoothingTimeConstant = 0; ctx.__tap = an; window.__taps.push(an); }
      connect.call(this, ctx.__tap);
    }
    return connect.call(this, dest, ...rest);
  };
  window.__notes = [];
  const post = MessagePort.prototype.postMessage;
  MessagePort.prototype.postMessage = function (m, ...rest) {
    try { if (m && m.type && m.note != null) window.__notes.push(m.type + ' ' + m.note); } catch (e) { /* not a note message */ }
    return post.call(this, m, ...rest);
  };
  window.__sound = () => {
    const an = window.__taps[0];
    if (!an) return null;
    const t = new Float32Array(an.fftSize); an.getFloatTimeDomainData(t);
    let peak = 0; for (const v of t) peak = Math.max(peak, Math.abs(v));
    const f = new Float32Array(an.frequencyBinCount); an.getFloatFrequencyData(f);
    let best = 0; for (let i = 1; i < f.length; i++) if (f[i] > f[best]) best = i;
    const bin = an.context.sampleRate / an.fftSize;
    return { peak: +peak.toFixed(4), hz: +(best * bin).toFixed(1), bin: +bin.toFixed(2) };
  };
};

const HOLD_MS = 500, REST_MS = 500;
async function hold(page, press, release) {
  await page.evaluate(() => window.__notes.splice(0));
  await press(); await page.waitForTimeout(HOLD_MS);
  const result = await page.evaluate(() => ({ notes: window.__notes.splice(0).filter(n => n.startsWith('note_on')), ...(window.__sound() || { peak: 0, hz: 0, bin: 0 }) }));
  await release(); await page.waitForTimeout(REST_MS);
  return result;
}
const holdKey = (page, key) => hold(page, () => page.keyboard.down(key), () => page.keyboard.up(key));

// The Simulator's own key table, evaluated in the page against the page's Kernel.
const simSource = fs.readFileSync(path.join(root, 'sdk/web/melo-sim/src/MeloPresto_Simulator.base.html'), 'utf8');
const keymapSource = simSource.slice(simSource.indexOf('  const KEY_ROWS = ['), simSource.indexOf('  const KEY_NOTE = keyboardNotesFromKernel(W);'));

// Pastes text that is not a MeloPresto Sound into the Simulator's "Import JSON"
// box and reads what the page shows. melo-wasm throws the Kernel's sentence as
// plain text, not as an Error, so a page that reads `.message` shows "undefined".
const refusedImport = async page => {
  const text = 'not a MeloPresto Sound';
  const kernel = await page.evaluate(t => { try { globalThis.MELO_WASM.melo_sound_validate_json(t); return null; } catch (e) { return String(e && e.message ? e.message : e); } }, text);
  if (!kernel) return ['the Kernel accepted ' + JSON.stringify(text) + ' as a MeloPresto Sound'];
  await page.click('#jipImportToggle'); await page.fill('#jipImportArea', text); await page.click('#jipImportBtn');
  const shown = await page.textContent('#jipImportMsg');
  return shown.endsWith(': ' + kernel) ? [] : ['a refused import shows ' + JSON.stringify(shown) + ', but the Kernel said ' + JSON.stringify(kernel)];
};

// The Simulator's sliders for the arousal, its parts and the Blue Axis. Each
// carries the id of the Kernel parameter it sets (`data-melopresto-jammer-f32`).
// Moving one must set that parameter in the page's synthesizer, and the page
// must show no failure for it. The synthesizer must be running first: before
// it runs the page only keeps a moved value for later, and a refusal by the
// synthesizer could not show. The value is read back from the synthesizer
// itself (`getParamF32`), not from what the page kept. Afterwards the slider,
// the synthesizer's value and what the page keeps for later are as they were.
const expressionSliders = async page => {
  const found = await page.evaluate(() => {
    const panel = window.meloPanel;
    const engine = panel && panel._live && panel._live.engine;
    if (!engine || typeof engine.getParamF32 !== 'function' || typeof engine.setParamF32 !== 'function') return { running: false, moved: [] };
    const kept = panel._live.sharedF32;
    const moved = Array.from(document.querySelectorAll('[data-melopresto-jammer-f32]')).map(input => {
      const id = input.getAttribute('data-melopresto-jammer-f32');
      const row = { id };
      try {
        const sliderBefore = input.value;
        const hadKept = Object.prototype.hasOwnProperty.call(kept, id);
        const keptBefore = kept[id];
        const statusBefore = (document.getElementById('jipLiveStatus') || {}).textContent || '';
        row.before = engine.getParamF32(id);
        const wanted = Number(input.min) + 0.75 * (Number(input.max) - Number(input.min));
        input.value = String(wanted);
        row.asked = Number(input.value);
        row.expected = panel._limitToKernelRange(id, row.asked);
        input.dispatchEvent(new Event('input', { bubbles: true }));
        row.held = engine.getParamF32(id);
        const status = (document.getElementById('jipLiveStatus') || {}).textContent || '';
        row.status = status === statusBefore ? '' : status;
        // Back to how the page was found: the slider and its readout, the synthesizer's value, and what the page keeps for later.
        input.value = sliderBefore;
        panel._updateBridgeF32Readout(input);
        engine.setParamF32(id, row.before);
        if (hadKept) kept[id] = keptBefore; else delete kept[id];
        row.after = engine.getParamF32(id);
        row.keptAfter = Object.prototype.hasOwnProperty.call(kept, id) ? kept[id] : null;
        row.keptBefore = hadKept ? keptBefore : null;
      } catch (error) {
        row.error = String(error && error.message ? error.message : error);
      }
      return row;
    });
    return { running: true, moved };
  });
  const failures = [];
  if (!found.running) return ['the page\'s synthesizer is not running when the sliders are checked, so a slider it refuses could not show'];
  const moved = found.moved;
  if (moved.length < 12) failures.push('the page has ' + moved.length + ' sliders wired to a Kernel parameter; expected the arousal, its ten parts and the Blue Axis');
  for (const slider of moved) {
    if (slider.error) { failures.push('the slider of ' + slider.id + ': ' + slider.error); continue; }
    if (typeof slider.held !== 'number' || Math.abs(slider.held - slider.expected) > 1e-5) failures.push('the slider of ' + slider.id + ' was moved to ' + slider.asked + ' and the synthesizer holds ' + slider.held + ', not ' + slider.expected);
    if (Math.abs(slider.held - slider.before) < 1e-9) failures.push('the slider of ' + slider.id + ' was moved to ' + slider.asked + ' and the synthesizer\'s value did not change from ' + slider.before);
    if (/failed/i.test(slider.status)) failures.push('the slider of ' + slider.id + ': ' + slider.status);
    if (Math.abs(slider.after - slider.before) > 1e-9 || slider.keptAfter !== slider.keptBefore) failures.push('the check did not leave ' + slider.id + ' as it found it: the synthesizer held ' + slider.before + ' and holds ' + slider.after + '; the page kept ' + slider.keptBefore + ' and keeps ' + slider.keptAfter);
  }
  return failures;
};

// The Simulator's "Tonic PitchClass" menu. It must show the twelve-equal
// PitchClass nearest the pitch the tonic sounds at, and choosing a PitchClass must
// set the Kernel's Reference Pitch (the pitch Re0 sounds) so that the tonic
// sounds at that PitchClass. The check plays the computer key that carries the
// tonic in octave 0 (the octave of Re0) and measures the sound.
//
// Tolerance: the analyser has fftSize 16384, so at 48 kHz one bin is 2.93 Hz,
// and the dominant bin can sit up to one bin from the true frequency once
// window leakage is counted; the stored-baseline comparison above allows 1.5
// bins, and so does this check. At the tonic's pitch (about 131 to 175 Hz with
// the starting Harpsichord sound) one twelve-equal step is 7.8 to 10.4 Hz,
// more than twice 1.5 bins (4.4 Hz), so a neighbouring PitchClass cannot pass.
const modeSource = simSource.slice(simSource.indexOf('  const MODE_GENERATOR = '), simSource.indexOf('\n', simSource.indexOf('  const MODE_GENERATOR = ')));
// What both tonic checks read from the page: the computer key that carries the
// tonic in octave 0, the menu's PitchClass, and whether a measured sound is at
// a PitchClass.
const tonicTools = async page => {
  const a4 = await page.evaluate(() => JSON.parse(globalThis.MELO_WASM.universal_defaults_json()).concert_pitch_a4_hz);
  const hzOfKey = key => a4 * Math.pow(2, (key - 69) / 12);
  // The frequency of PitchClass `pc` in the octave nearest `hz`.
  const nearestHz = (pc, hz) => { const key = 69 + 12 * Math.log2(hz / a4); return hzOfKey(pc + 12 * Math.round((key - pc) / 12)); };
  const tonicKey = () => page.evaluate(([keys, modes]) => {
    const W = globalThis.MELO_WASM;
    const lattice = new Function('W', keys + '\nreturn keyboardNotesFromKernel(W);')(W);
    const gen = new Function(modes + '\nreturn MODE_GENERATOR;')()[document.getElementById('mode').value];
    return Object.keys(lattice).find(code => lattice[code].nGen === gen && W.octave_number(lattice[code].nPer, lattice[code].nGen) === 0);
  }, [keymapSource, modeSource]);
  const menu = () => page.evaluate(() => +document.getElementById('tonic').value);
  const choose = async (id, value) => { await page.selectOption('#' + id, String(value)); await page.waitForTimeout(200); };
  const fits = (pc, got) => got && Math.abs(nearestHz(pc, got.hz) - got.hz) <= 1.5 * got.bin;
  // The twelve-equal PitchClass nearest the pitch the page's sound engine gives
  // the tonic right now (the same fact the menu is derived from).
  const enginePc = () => page.evaluate(([modes, a4]) => {
    const W = globalThis.MELO_WASM, engine = globalThis.__JMODAL;
    if (!engine) return null;
    const gen = new Function(modes + '\nreturn MODE_GENERATOR;')()[document.getElementById('mode').value];
    const tonic = JSON.parse(W.note_for_class_octave_json(gen, 0));
    const key = 69 + 12 * Math.log2(engine.noteFrequency(tonic.nPer, tonic.nGen) / a4);
    return ((Math.round(key) % 12) + 12) % 12;
  }, [modeSource, a4]);
  // Waits, for at most `limitMs`, until the menu shows the PitchClass of the tonic
  // the engine sounds. Returns null when it does, else a sentence saying what was seen.
  const waitMenuAgrees = async (limitMs = 5000) => {
    const end = Date.now() + limitMs;
    let seen;
    for (;;) {
      seen = { menu: await menu(), engine: await enginePc() };
      if (seen.engine != null && seen.menu === seen.engine) return null;
      if (Date.now() >= end) return 'the tonic menu shows PitchClass ' + seen.menu + ' but the sound engine sounds the tonic at PitchClass ' + seen.engine + ', still so after ' + limitMs + ' ms';
      await page.waitForTimeout(50);
    }
  };
  return { tonicKey, menu, choose, fits, waitMenuAgrees };
};
const tonicMenu = async page => {
  const failures = [];
  const { tonicKey, menu, choose, fits } = await tonicTools(page);
  const field = () => page.evaluate(() => +document.getElementById('reference').value);
  const kernelReference = () => page.evaluate(() => globalThis.__JMODAL.tuningReferenceTone());
  const setField = async value => { await page.fill('#reference', String(value)); await page.waitForTimeout(200); };
  const sounds = async () => { const key = await tonicKey(); if (!key) { failures.push('no computer key carries the tonic in octave 0'); return null; } await page.evaluate(() => document.activeElement && document.activeElement.blur && document.activeElement.blur()); const got = await holdKey(page, key); return got; };

  // On load the menu shows the tonic's true PitchClass.
  const start = await sounds(); const startPc = await menu(); const startReference = await field();
  if (!fits(startPc, start)) failures.push('on load the tonic sounds at ' + (start && start.hz) + ' Hz, but the tonic menu shows PitchClass ' + startPc);
  // Choosing another PitchClass moves the tonic there and moves the panel's Reference Pitch field.
  const otherPc = (startPc + 4) % 12;
  await choose('tonic', otherPc);
  const moved = await sounds();
  if (!fits(otherPc, moved) || fits(startPc, moved)) failures.push('after choosing PitchClass ' + otherPc + ' the tonic sounds at ' + (moved && moved.hz) + ' Hz (it sounded at ' + (start && start.hz) + ' Hz)');
  if (await menu() !== otherPc) failures.push('after choosing PitchClass ' + otherPc + ' the tonic menu shows ' + await menu());
  const movedField = await field(), movedKernel = await kernelReference();
  if (Math.abs(movedField - startReference) < 1e-6) failures.push('choosing a Tonic PitchClass left the panel\'s Reference Pitch field at ' + movedField);
  if (Math.abs(movedField - movedKernel) > 1e-3) failures.push('the panel\'s Reference Pitch field shows ' + movedField + ' but the Kernel holds ' + movedKernel);
  // Choosing the first PitchClass again restores the starting frequency.
  await choose('tonic', startPc);
  const back = await sounds();
  if (!back || !start || Math.abs(back.hz - start.hz) > 1.5 * back.bin) failures.push('choosing PitchClass ' + startPc + ' again sounds at ' + (back && back.hz) + ' Hz, not the starting ' + (start && start.hz) + ' Hz');
  // The panel's Reference Pitch field moves the menu: two twelve-equal steps up.
  const restored = await field();
  await setField((restored * Math.pow(2, 2 / 12)).toFixed(3));
  if (await menu() !== (startPc + 2) % 12) failures.push('raising the Reference Pitch two twelve-equal steps leaves the tonic menu at ' + await menu());
  await setField(restored);
  if (await menu() !== startPc) failures.push('restoring the Reference Pitch leaves the tonic menu at ' + await menu());
  // A change of tonic syllable keeps the Reference Pitch and shows the new tonic's PitchClass.
  await choose('mode', 'La');
  const la = await sounds(); const laPc = await menu();
  if (!fits(laPc, la)) failures.push('with tonic syllable La the tonic sounds at ' + (la && la.hz) + ' Hz, but the tonic menu shows PitchClass ' + laPc);
  if (Math.abs(await kernelReference() - restored) > 1e-3) failures.push('changing the tonic syllable changed the Reference Pitch to ' + await kernelReference());
  await choose('mode', 'Do');
  // A Reference Pitch the Kernel refuses is shown with the Kernel's sentence, and the menu goes back to what is true.
  await setField(3990);
  const highPc = await menu();
  await choose('tonic', (highPc + 3) % 12);
  const shown = await page.evaluate(() => { const el = document.getElementById('tonicMsg'); return el ? el.textContent : ''; });
  const value = (shown.match(/tuning\.reference_tone (\S+) is outside/) || [])[1];
  const kernel = value && await page.evaluate(v => { const e = new globalThis.MELO_WASM.WasmModalEngine(globalThis.MELO_SOUND_LIBRARY_JSON); try { e.set_tuning_reference_tone(+v); return null; } catch (x) { return String(x && x.message ? x.message : x); } finally { e.free(); } }, value);
  if (!kernel || !shown.endsWith(': ' + kernel)) failures.push('a refused Reference Pitch shows ' + JSON.stringify(shown) + ', not the Kernel\'s sentence');
  if (await menu() !== highPc) failures.push('after a refused Reference Pitch the tonic menu shows ' + await menu() + ', not ' + highPc);
  if (Math.abs(await kernelReference() - 3990) > 1e-3) failures.push('a refused Reference Pitch changed the Kernel\'s Reference Pitch to ' + await kernelReference());
  await setField(restored);
  return failures;
};

// A tonic key held down keeps sounding across a change of the "Tonic PitchClass"
// menu: the measured frequency moves to the new PitchClass and the note does not
// stop. The page reads the tonic's frequency from the Kernel's sound-production
// component (ModalEngine) to show and set the menu, and that reading must
// release nothing. `mode` names the audio path the page must be using:
// "audio-worklet" (the page as loaded) or "script-processor" (the page's
// fallback, on a copy of the page whose AudioContext has no audioWorklet).
//
// The note is judged against the same key held for the same time with no menu
// change: a released Harpsichord note fades within the 500 ms after the change,
// so its peak falls far below half of the held note's peak.
const heldTonic = async (page, mode) => {
  const failures = [];
  const worklet = await page.evaluate(() => !!(globalThis.__JMODAL && globalThis.__JMODAL._audioNode));
  if (worklet !== (mode === 'audio-worklet')) return [mode + ' check: the page is in ' + (worklet ? 'audio-worklet' : 'script-processor') + ' mode'];
  const { tonicKey, menu, choose, fits, waitMenuAgrees } = await tonicTools(page);
  const key = await tonicKey();
  if (!key) return [mode + ' check: no computer key carries the tonic in octave 0'];
  const disagree = await waitMenuAgrees();
  if (disagree) return [mode + ': before the held-tonic step, ' + disagree];
  const startPc = await menu(), otherPc = (startPc + 4) % 12;
  const held = async change => {
    await page.evaluate(() => { const a = document.activeElement; if (a && a.blur) a.blur(); window.__notes.splice(0); });
    await page.keyboard.down(key); await page.waitForTimeout(HOLD_MS);
    const before = await page.evaluate(() => window.__sound());
    if (change) await choose('tonic', otherPc); else await page.waitForTimeout(200);
    await page.waitForTimeout(HOLD_MS);
    const after = await page.evaluate(() => window.__sound());
    const notes = await page.evaluate(() => window.__notes.splice(0));
    await page.keyboard.up(key); await page.waitForTimeout(REST_MS);
    return { before, after, notes };
  };
  const still = await held(false);
  const moved = await held(true);
  if (!fits(startPc, moved.before)) failures.push(mode + ': the held tonic sounds at ' + (moved.before && moved.before.hz) + ' Hz before the change, not at PitchClass ' + startPc);
  if (!fits(otherPc, moved.after)) failures.push(mode + ': after choosing PitchClass ' + otherPc + ' while the tonic is held, it sounds at ' + (moved.after && moved.after.hz) + ' Hz');
  if (!(moved.after && still.after && moved.after.peak >= 0.5 * still.after.peak)) failures.push(mode + ': the held tonic stopped when the Tonic PitchClass changed (peak ' + (moved.after && moved.after.peak) + ', held without a change ' + (still.after && still.after.peak) + ')');
  if (moved.notes.some(n => n.startsWith('note_off'))) failures.push(mode + ': changing the Tonic PitchClass while the tonic is held sent ' + JSON.stringify(moved.notes));
  console.log('simulator: ' + mode + ' held tonic: ' + JSON.stringify({ still: still.after, before: moved.before, after: moved.after, notes: moved.notes }));
  await choose('tonic', startPc);
  return failures;
};
// The same check on a copy of the Simulator that falls back to its
// script-processor mode.
const heldTonicScriptProcessor = async page => {
  const copy = await page.context().browser().newPage({ viewport: page.viewportSize() });
  const failures = [];
  copy.on('console', m => { if (m.type() === 'error') failures.push('script-processor copy: console error: ' + m.text()); });
  copy.on('pageerror', e => failures.push('script-processor copy: page error: ' + e.message));
  await copy.addInitScript(tap);
  await copy.addInitScript(() => Object.defineProperty(BaseAudioContext.prototype, 'audioWorklet', { get() { return undefined; } }));
  try {
    await copy.goto(page.url()); await copy.waitForTimeout(1500);
    await copy.mouse.click(300, 300); await copy.waitForTimeout(800);
    failures.push(...await heldTonic(copy, 'script-processor'));
  } catch (e) { failures.push('script-processor copy: ' + e.message); }
  await copy.close();
  return failures;
};

// The tonic menu must agree with the tonic the page sounds at on a slow machine.
// The page's WebAssembly can finish compiling before the panel's script has run;
// a menu set once from the engine's start-up state then stays wrong. Chromium's CPU
// (central processing unit) throttling at rate 12, which made that order happen
// in every trial, stands in for a slow machine without loading this one. The
// check waits only for the page to finish starting (the panel and the engine
// exist), never for the menu to agree, then plays the tonic at full speed.
const THROTTLE = 12;
const slowStartTonicMenu = async (page, mode) => {
  const copy = await page.context().browser().newPage({ viewport: page.viewportSize() });
  const failures = [];
  copy.on('console', m => { if (m.type() === 'error') failures.push(mode + ' slow start: console error: ' + m.text()); });
  copy.on('pageerror', e => failures.push(mode + ' slow start: page error: ' + e.message));
  await copy.addInitScript(tap);
  if (mode === 'script-processor') await copy.addInitScript(() => Object.defineProperty(BaseAudioContext.prototype, 'audioWorklet', { get() { return undefined; } }));
  try {
    const cdp = await copy.context().newCDPSession(copy);
    await cdp.send('Emulation.setCPUThrottlingRate', { rate: THROTTLE });
    await copy.goto(page.url());
    await copy.waitForFunction(() => window.meloPanel && globalThis.__JMODAL, null, { timeout: 30000 });
    await copy.waitForTimeout(1500);
    await copy.mouse.click(300, 300);
    await copy.waitForTimeout(1500);
    await cdp.send('Emulation.setCPUThrottlingRate', { rate: 1 });
    const { tonicKey, menu, fits } = await tonicTools(copy);
    const key = await tonicKey();
    if (!key) failures.push(mode + ' slow start: no computer key carries the tonic in octave 0');
    else {
      await copy.evaluate(() => document.activeElement && document.activeElement.blur && document.activeElement.blur());
      // The first key starts the page's audio; wait (bounded) until it is in the mode under test.
      await copy.keyboard.down(key);
      await copy.waitForFunction(m => (m === 'audio-worklet') === !!(globalThis.__JMODAL && globalThis.__JMODAL._audioNode), mode, { timeout: 30000 });
      await copy.keyboard.up(key); await copy.waitForTimeout(REST_MS);
      const pc = await menu();
      const got = await holdKey(copy, key);
      if (!fits(pc, got)) failures.push(mode + ' slow start (CPU throttling ' + THROTTLE + '): the tonic sounds at ' + (got && got.hz) + ' Hz, but the tonic menu shows PitchClass ' + pc);
    }
  } catch (e) { failures.push(mode + ' slow start: ' + e.message); }
  await copy.close();
  return failures;
};

const pages = {
  simulator: ['/sdk/web/melo-sim/dist/MeloPresto_Simulator.html', async page => {
    await page.mouse.click(300, 300); await page.waitForTimeout(800);
    const lattice = await page.evaluate(src => new Function('W', src + '\nreturn keyboardNotesFromKernel(W);')(globalThis.MELO_WASM), keymapSource);
    const inputs = {};
    for (const key of Object.keys(lattice).sort()) inputs[key] = { lattice: lattice[key], ...(await holdKey(page, key)) };
    return inputs;
  }, async page => [...await expressionSliders(page), ...await refusedImport(page), ...await tonicMenu(page), ...await heldTonic(page, 'audio-worklet'), ...await heldTonicScriptProcessor(page), ...await slowStartTonicMenu(page, 'audio-worklet'), ...await slowStartTonicMenu(page, 'script-processor')]],
  'jammer-example': ['/sdk/examples/melopresto-jammer/index.html', async page => {
    await page.waitForFunction(() => window.__wickiButtonFieldHarness && window.__wickiButtonFieldHarness.wasmReady, null, { timeout: 20000 });
    if (await page.locator('.cell').count()) throw new Error('Jammer draws a background cell grid');
    const buttons = await page.evaluate(() => Array.from(document.querySelectorAll('#buttons path.button')).map(b => {
      const r = b.getBoundingClientRect(); const l = document.querySelector('#labels text[data-key="' + b.dataset.key + '"]');
      return { name: (l ? l.textContent : '') + ' ' + b.dataset.key, x: r.left + r.width / 2, y: r.top + r.height / 2 };
    }));
    const inputs = {};
    for (const b of buttons) inputs[b.name] = await hold(page, async () => { await page.mouse.move(b.x, b.y); await page.mouse.down(); }, () => page.mouse.up());
    return inputs;
  }],
  'shujaa-example': ['/sdk/examples/jammer-shujaa/index.html', async page => {
    await page.waitForFunction(() => window.__shujaaHarness && window.__shujaaHarness.wasmReady, null, { timeout: 20000 });
    if (await page.locator('.cell').count()) throw new Error('Jammer Shujaa draws a background cell grid');
    await page.mouse.click(200, 200); await page.waitForTimeout(800);
    const inputs = {};
    for (const key of ['KeyT', 'KeyY', 'KeyG', 'KeyH']) inputs[key] = await holdKey(page, key);
    return inputs;
  }],
};

(async () => {
  await new Promise(r => server.listen(0, r));
  const base = 'http://127.0.0.1:' + server.address().port;
  const browser = await chromium.launch({ args: ['--autoplay-policy=no-user-gesture-required'] });
  const baseline = !update && fs.existsSync(baselinePath) ? JSON.parse(fs.readFileSync(baselinePath, 'utf8')) : null;
  const recorded = {}; const failures = [];
  for (const [name, [url, drive, check]] of Object.entries(pages)) {
    const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
    await page.addInitScript(tap);
    page.on('console', m => { if (m.type() === 'error') failures.push(name + ': console error: ' + m.text()); });
    page.on('pageerror', e => failures.push(name + ': page error: ' + e.message));
    let inputs = {};
    try { await page.goto(base + url); await page.waitForTimeout(1500); inputs = await drive(page); if (check) for (const f of await check(page)) failures.push(name + ': ' + f); } catch (e) { failures.push(name + ': ' + e.message); }
    await page.close();
    if (!Object.keys(inputs).length) failures.push(name + ': no inputs were driven');
    recorded[name] = {};
    for (const [input, got] of Object.entries(inputs)) {
      recorded[name][input] = { ...(got.lattice ? { lattice: got.lattice } : {}), notes: got.notes, hz: got.hz };
      if (!(got.peak > 0.001)) failures.push(name + ': ' + input + ' makes no sound (peak ' + got.peak + ')');
      const want = baseline && baseline[name] && baseline[name][input];
      if (baseline && !want) { failures.push(name + ': ' + input + ' is not in the baseline'); continue; }
      if (!want) continue;
      if (JSON.stringify(want.notes) !== JSON.stringify(got.notes)) failures.push(name + ': ' + input + ' sent ' + JSON.stringify(got.notes) + ', baseline ' + JSON.stringify(want.notes));
      if (Math.abs(want.hz - got.hz) > 1.5 * got.bin) failures.push(name + ': ' + input + ' sounds at ' + got.hz + ' Hz, baseline ' + want.hz + ' Hz');
      if (want.lattice && JSON.stringify(want.lattice) !== JSON.stringify(got.lattice)) failures.push(name + ': ' + input + ' is ' + JSON.stringify(got.lattice) + ', baseline ' + JSON.stringify(want.lattice));
    }
    for (const input of Object.keys((baseline && baseline[name]) || {})) if (!(input in inputs)) failures.push(name + ': baseline input ' + input + ' is missing from the page');
    console.log(name + ': ' + Object.keys(inputs).length + ' inputs driven');
  }
  await browser.close(); server.close();
  if (update || !baseline) { fs.writeFileSync(baselinePath, JSON.stringify(recorded, null, 1) + '\n'); console.log('baseline written: ' + baselinePath); }
  for (const f of failures) console.log('FAIL ' + f);
  console.log(failures.length ? 'browser apps: ' + failures.length + ' failure(s)' : 'browser apps: all inputs sound and match the baseline');
  process.exit(failures.length ? 1 : 0);
})();
