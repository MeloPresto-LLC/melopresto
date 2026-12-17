// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
// Headless browser check of one of the five pages of the Jammer's first lessons (Lessons/jammer_first_lessons/*.html,
// made by build_jammer_lessons.py). Each goal is checked on the page that holds its lesson.
//
//   NODE_PATH=$(npm root -g) node Lessons/jammer_first_lessons/verify_jammer_lessons.js <page.html> [screenshot directory]
//
// The check measures the drawing itself, and tests each goal of the animatics
// in the goal's own terms, not against the page's own scene data alone:
//   * the phone shows what MeloPresto Jammer shows (the app's label dump in
//     fixtures/app-landscape-labels.json): sideways the same note-buttons and
//     the same pitch-names; upright the White Notes alone;
//   * the key change is shown sideways, with SHIFT on screen and a pitch-name
//     on every note-button, and Do0 sounds C4, then G4, then C4 again;
//   * each sung note is the note's own name at the Kernel's frequency, and the
//     interval-arrow from the note before is on screen when the note sounds;
//   * every interval-arrow runs from its starting note-button to the
//     note-button the Kernel's vector reaches, its arrowhead ends inside that
//     note-button, at least 55% of it is drawn, and no ink touches a note name;
//   * all M2 arrows have one angle and one length, and so have all m2 arrows;
//     the moving arrow is one object, moved without turning or scaling, and
//     at each stop it lies exactly on the arrow drawn there;
//   * the page opens on content, plays, makes no request and logs no error,
//     also when it is opened with no address of its own;
//   * on a circle diagram Re is at the top, every note stands at the angle the
//     pitch-widths of the arcs before it give, every arc is named by its
//     interval (never by cents), and each note is lifted exactly from its
//     note-button;
//   * an arrow-stack is one object, moved as it is; at each stop every member
//     runs from note-button to note-button by its own interval, and the stack
//     fits the thirds of the note it starts on; a chord's notes sound together
//     with every interval of the chord on screen;
//   * the tonnetz is drawn on the button-field grown wider than the phone, with
//     Re0 at its centre: its edges join Re[Even] note-buttons one M5, M3 or m3
//     apart; each shown triangle lies on its triad's three note-buttons, shows
//     the Kernel's name inside it, clear of every note-button, and points up
//     for a major triad and down for a minor triad; the triads are filled in
//     in the contract's order, each collection in its own colour, with a legend;
//   * the page refuses each broken scene of the list at the end of this file, among
//     them one M3 arrow in place of two M2 arrows, one M5 arrow in place of an M3
//     and an m3, and tonics that are not each one M5 above the tonic before.
"use strict";
const fs = require("fs");
const path = require("path");
const { chromium } = require("playwright");

const [file, shots] = process.argv.slice(2);
if (!file) { console.error("usage: verify_jammer_lessons.js <page.html> [screenshot directory]"); process.exit(2); }
const HERE = __dirname;
const APP = JSON.parse(fs.readFileSync(path.join(HERE, "fixtures", "app-landscape-labels.json"), "utf8"));
const url = "file://" + path.resolve(file);
const hitsRect = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;
const failures = [];
const fail = message => { failures.push(message); console.error("FAIL: " + message); };
const expect = (ok, message) => { if (!ok) fail(message); };

// Runs in the page: what the stage shows now.
function measure() {
  const svg = document.getElementById("stage");
  const rect = node => { const r = node.getBoundingClientRect(); return { x: r.left, y: r.top, w: r.width, h: r.height }; };
  const hits = (a, b, gap) => a.x < b.x + b.w + gap && b.x < a.x + a.w + gap && a.y < b.y + b.h + gap && b.y < a.y + a.h + gap;
  const opacity = node => Number(node.getAttribute("opacity") === null ? 1 : node.getAttribute("opacity"));
  const textOf = new Map([...document.querySelectorAll("#names .cell")].map(t => [t.dataset.note, t]));
  const cells = [...document.querySelectorAll("#buttons .cell")].filter(g => opacity(g) > 0).map(g => {
    const names = svg.classList.contains("pitch-names"), t = textOf.get(g.dataset.note);
    const shown = t.querySelector(names ? ".note-name.upper" : ".note-name.single");
    return {
      label: g.dataset.note, white: g.classList.contains("white"), opacity: opacity(g), textOpacity: opacity(t),
      name: rect(shown), pitch: t.querySelector(".pitch-name").textContent, pitchRect: rect(t.querySelector(".pitch-name")),
      nameShown: Number(getComputedStyle(shown).opacity),
    };
  });
  const buttonOf = label => [...document.querySelectorAll("#buttons .cell")].find(g => g.dataset.note === label).querySelector(".button");
  const inside = (label, x, y) => buttonOf(label).isPointInFill(new DOMPoint(x, y));
  const nameRects = new Map(cells.map(c => [c.label, c.name]));
  // Points along a path's outline, on screen.
  const outline = pathNode => {
    const total = pathNode.getTotalLength(), matrix = pathNode.getScreenCTM(), points = [];
    for (let i = 0; i <= 60; i++) { const p = pathNode.getPointAtLength(total * i / 60).matrixTransform(matrix); points.push([p.x, p.y]); }
    return points;
  };
  const within = (p, r, gap) => p[0] > r.x - gap && p[0] < r.x + r.w + gap && p[1] > r.y - gap && p[1] < r.y + r.h + gap;
  const arrows = [...document.querySelectorAll("#arrows .arrow")].filter(g => opacity(g) > 0).map(g => {
    const tip = g.dataset.tip.split(",").map(Number), tail = g.dataset.tail.split(",").map(Number);
    const ink = [...g.querySelectorAll("path")].filter(p => !p.classList.contains("halo"));
    const points = ink.flatMap(outline);
    const name = document.querySelector(`#arrow-names .arrow-name[data-for="${g.dataset.id}"]`);
    return {
      id: g.dataset.id, interval: g.dataset.interval, from: g.dataset.from, to: g.dataset.to, opacity: opacity(g),
      visible: Number(g.dataset.visible), length: Number(g.dataset.length), angle: Number(g.dataset.angle),
      tipInside: inside(g.dataset.to, tip[0], tip[1]), tailInside: inside(g.dataset.from, tail[0], tail[1]),
      touchesName: [g.dataset.from, g.dataset.to].filter(label => nameRects.has(label) && points.some(p => within(p, nameRects.get(label), 0))),
      shaft: rect(ink[0]), head: rect(ink[1]), box: rect(name.querySelector("rect")), text: name.querySelector("text").textContent, nameOpacity: opacity(name),
    };
  });
  // An interval's name must be clear of every note name and of every other interval's name.
  const boxClashes = [];
  arrows.forEach(a => {
    cells.forEach(c => { if (hits(a.box, c.name, 0)) boxClashes.push(`${a.id} name over ${c.label}`); });
    arrows.forEach(b => { if (a.id < b.id && hits(a.box, b.box, 0)) boxClashes.push(`${a.id} name over ${b.id} name`); });
  });
  const tracings = [...document.querySelectorAll("#tracing .tracing")].filter(g => opacity(g) > 0).map(g => {
    const m = new DOMMatrixReadOnly(getComputedStyle(g).transform);
    const ink = [...g.querySelectorAll(":scope > path")].filter(p => !p.classList.contains("glow"));
    const tip = g.dataset.tip.split(",").map(Number);
    if (!window.__tracingNodes) window.__tracingNodes = new Map();
    const before = window.__tracingNodes.get(g.dataset.collection);
    window.__tracingNodes.set(g.dataset.collection, g);
    return {
      collection: g.dataset.collection, stop: Number(g.dataset.stop), interval: g.dataset.interval,
      rigid: Math.abs(m.a - 1) < 1e-9 && Math.abs(m.d - 1) < 1e-9 && Math.abs(m.b) < 1e-9 && Math.abs(m.c) < 1e-9,
      moved: [m.e, m.f], sameNode: before === undefined || before === g, shaft: rect(ink[0]), head: rect(ink[1]),
      tipWorld: [tip[0] + m.e, tip[1] + m.f],
    };
  });
  // Arrow-stacks: where each member starts and ends now, by the Kernel's vectors from the stack's stop.
  const K = window.LESSON.kernel, cellAt = n => K.cells.find(c => c.nPer === n.nPer && c.nGen === n.nGen);
  const stacks = [...document.querySelectorAll("#stacks .stack")].filter(g => opacity(g) > 0).map(g => {
    const m = new DOMMatrixReadOnly(getComputedStyle(g).transform), id = g.dataset.stack, stop = Number(g.dataset.stop);
    const names = document.querySelector(`#stack-names .stack-names[data-stack="${id}"]`), mn = new DOMMatrixReadOnly(getComputedStyle(names).transform);
    if (!window.__stackNodes) window.__stackNodes = new Map();
    const before = window.__stackNodes.get(id);
    window.__stackNodes.set(id, g);
    let note = cellAt(window.LESSON.scenes.animatics[svg.dataset.animatic].stacks[id].route[stop]);
    const first = note.label;
    const members = [...g.querySelectorAll(".member")].map((member, i) => {
      const v = K.intervals[member.dataset.interval], start = note, end = cellAt({ nPer: start.nPer + v.nPer, nGen: start.nGen + v.nGen });
      note = end || start;
      const tip = member.dataset.tip.split(",").map(Number), tail = member.dataset.tail.split(",").map(Number);
      const points = [...member.querySelectorAll("path")].filter(p => !p.classList.contains("halo")).flatMap(outline);
      const name = names.querySelectorAll(".arrow-name")[i];
      return {
        interval: member.dataset.interval, start: start.label, end: end ? end.label : null, endWhite: !!end && end.white, visible: Number(member.dataset.visible),
        endShown: !!end && cells.some(c => c.label === end.label),
        tailInside: inside(start.label, tail[0] + m.e, tail[1] + m.f), tipInside: !!end && inside(end.label, tip[0] + m.e, tip[1] + m.f),
        touchesName: [start, end].filter(c => c && nameRects.has(c.label) && points.some(p => within(p, nameRects.get(c.label), 0))).map(c => c.label),
        text: name.querySelector("text").textContent, box: rect(name.querySelector("rect")),
      };
    });
    return {
      id, stop, first, members, sameNode: before === undefined || before === g, namesShown: opacity(names),
      rigid: Math.abs(m.a - 1) < 1e-9 && Math.abs(m.d - 1) < 1e-9 && Math.abs(m.b) < 1e-9 && Math.abs(m.c) < 1e-9,
      namesMoveWith: Math.abs(m.e - mn.e) < 1e-6 && Math.abs(m.f - mn.f) < 1e-6 && Math.abs(mn.a - 1) < 1e-9 && Math.abs(mn.d - 1) < 1e-9,
      nameClashes: members.flatMap(member => cells.filter(c => hits(member.box, c.name, 0)).map(c => `${member.interval} name over ${c.label}`)),
    };
  });
  // The tonnetz, as drawn: its edges, its shown triangles with their names, and the legend.
  const toScreen = (node, x, y) => { const q = new DOMPoint(x, y).matrixTransform(node.getScreenCTM()); return [q.x, q.y]; };
  const inButton = (label, sx, sy) => { const button = buttonOf(label); return button.isPointInFill(new DOMPoint(sx, sy).matrixTransform(button.getScreenCTM().inverse())); };
  const evenShown = cells.filter(c => c.opacity === 1).map(c => c.label);
  const triadNames = [...document.querySelectorAll("#triad-names .triad-name")];
  const tonnetz = {
    ghost: svg.dataset.ghost === "1", ground: opacity(document.getElementById("wide-ground")), phone: Number(getComputedStyle(document.getElementById("phone-body")).opacity),
    edgesShown: opacity(document.getElementById("edges")),
    edges: [...document.querySelectorAll("#edges .edge")].map(line => ({
      interval: line.dataset.interval, from: line.dataset.from, to: line.dataset.to, stroke: line.getAttribute("stroke"),
      a: toScreen(line, Number(line.getAttribute("x1")), Number(line.getAttribute("y1"))), b: toScreen(line, Number(line.getAttribute("x2")), Number(line.getAttribute("y2"))),
    })),
    triangles: [...document.querySelectorAll("#triangles .triangle")].filter(polygon => opacity(polygon) > 0).map(polygon => {
      const text = triadNames.find(t => t.dataset.nodes === polygon.dataset.nodes), box = rect(text);
      const probes = [0, 0.25, 0.5, 0.75, 1].flatMap(u => [[box.x + u * box.w, box.y], [box.x + u * box.w, box.y + box.h], [box.x, box.y + u * box.h], [box.x + box.w, box.y + u * box.h]]);
      return {
        name: polygon.dataset.name, collection: polygon.dataset.collection, quality: polygon.dataset.quality, nodes: polygon.dataset.nodes.split(" "), fill: polygon.getAttribute("fill"),
        points: [...polygon.points].map(pt => toScreen(polygon, pt.x, pt.y)), text: text.textContent, textShown: opacity(text), box,
        touches: evenShown.filter(label => probes.some(p => inButton(label, p[0], p[1]))), lit: polygon.classList.contains("lit"),
      };
    }),
    namesShown: triadNames.filter(t => opacity(t) > 0).length,
    legend: {
      shown: opacity(document.getElementById("legend")), box: rect(document.getElementById("legend")),
      edges: [...document.querySelectorAll("#legend .legend-edge")].map(g => ({ interval: g.querySelector("text").textContent, stroke: g.querySelector("line").getAttribute("stroke") })),
      tintOrder: [...document.querySelectorAll("#legend .legend-tint")].map(g => ({ name: g.dataset.collection, x: rect(g).x })).sort((a, b) => a.x - b.x).map(t => t.name),
      triangleOrder: [...new Set([...document.querySelectorAll("polygon.triangle")].map(p => p.dataset.collection))].map(name => { const xs = [...document.querySelectorAll(`polygon.triangle[data-collection="${name}"]`)].map(p => { const r = p.getBoundingClientRect(); return r.x + r.width / 2; }); return { name, x: xs.reduce((a, b) => a + b, 0) / xs.length }; }).sort((a, b) => a.x - b.x).map(t => t.name),
      tints: [...document.querySelectorAll("#legend .legend-tint")].filter(g => opacity(g) > 0).map(g => ({ name: g.querySelector("text").textContent, fill: g.querySelector("rect").getAttribute("fill") })),
    },
  };
  const state = window.LESSON.state();
  const indicator = document.getElementById("tonic-indicator"), indicatorRect = rect(indicator);
  const marks = [...document.querySelectorAll("#marks .mark")].filter(g => opacity(g) > 0).map(g => ({ id: g.dataset.id, note: g.dataset.note, text: g.querySelector("text").textContent, ring: rect(g.querySelector(".ring")), box: rect(g.querySelector("rect")) }));
  const centreOf = label => { const r = rect(buttonOf(label)); return [r.x + r.w / 2, r.y + r.h / 2]; };
  const shift = document.getElementById("shift-word"), screenRect = rect(document.querySelector(".phone-screen"));
  // The circle diagram: its notes and its arcs, as drawn on screen.
  const centre = node => { const r = rect(node); return [r.x + r.w / 2, r.y + r.h / 2]; };
  const ringGroup = document.getElementById("rings");
  // Is a point of an arc (given where the arc is drawn) inside the outline of a note of the circle?
  const inNote = (name, at) => {
    const [x, y] = at.split(",").map(Number), button = [...document.querySelectorAll("#ring-notes .ring-note")].find(n => n.dataset.name === name).querySelector(".button");
    const onScreen = new DOMPoint(x, y).matrixTransform(document.getElementById("arcs").getScreenCTM());
    return button.isPointInFill(onScreen.matrixTransform(button.getScreenCTM().inverse()));
  };
  const ring = svg.dataset.ring ? {
    id: svg.dataset.ring, place: svg.dataset.place, view: svg.dataset.view, shown: opacity(ringGroup),
    centre: (() => { const p = new DOMPoint(0, 0).matrixTransform(ringGroup.getScreenCTM()); return [p.x, p.y]; })(),
    notes: [...document.querySelectorAll("#ring-notes .ring-note")].map(g => {
      const m = g.querySelector(".button").getScreenCTM();
      return { name: g.dataset.name, at: centre(g.querySelector(".button")), opacity: opacity(g), upright: Math.abs(m.b) < 1e-9 && Math.abs(m.c) < 1e-9, text: g.querySelector("text").textContent, nameRect: rect(g.querySelector("text")), box: rect(g.querySelector(".button")) };
    }),
    arcs: [...document.querySelectorAll("#arcs .arc")].filter(g => opacity(g) > 0).map(g => {
      const points = [...g.querySelectorAll(":scope > path")].flatMap(outline);
      return {
        id: g.dataset.id, ring: g.dataset.ring, interval: g.dataset.interval, from: g.dataset.from, to: g.dataset.to, visible: Number(g.dataset.visible), opacity: opacity(g),
        text: g.querySelector("text").textContent, box: rect(g.querySelector("rect")), points, shaft: rect(g.querySelector(".shaft")),
        tipInside: inNote(g.dataset.to, g.dataset.tip), tailInside: inNote(g.dataset.from, g.dataset.tail),
        span: Number(g.dataset.end) - Number(g.dataset.start),
      };
    }),
    tonic: (() => { const g = document.getElementById("ring-indicator"); return opacity(g) > 0 ? { note: g.dataset.note, at: centre(g) } : null; })(),
    homes: Object.fromEntries(Object.entries((window.LESSON.scenes.animatics[svg.dataset.animatic].ring || { home: {} }).home).map(([name, n]) => {
      const cell = window.LESSON.kernel.cells.find(c => c.nPer === n.nPer && c.nGen === n.nGen);
      return [name, rect(buttonOf(cell.label))];
    })),
  } : null;
  return {
    orientation: svg.dataset.orientation, key: Number(svg.dataset.key), names: svg.dataset.names, shiftHeld: svg.classList.contains("shift-held"),
    shiftShown: Number(getComputedStyle(shift).opacity), shiftRect: rect(shift), screenRect,
    say: document.getElementById("say").textContent, detail: document.getElementById("detail").textContent,
    cells, arrows, boxClashes, tracings, trace: state.trace, stage: rect(svg), marks, stacks, ring, tonnetz, field: svg.dataset.field === "1",
    tonic: opacity(indicator) > 0 ? { note: indicator.dataset.note, at: [indicatorRect.x + indicatorRect.w / 2, indicatorRect.y + indicatorRect.h / 2], button: centreOf(indicator.dataset.note) } : null,
    centres: Object.fromEntries(cells.map(c => [c.label, centreOf(c.label)])),
    scroll: document.documentElement.scrollWidth - document.documentElement.clientWidth,
  };
}

async function open(browser, options, query, scenes) {
  const context = await browser.newContext(options);
  const page = await context.newPage();
  const problems = [];
  page.on("console", message => { if (message.type() === "error") problems.push("console: " + message.text()); });
  page.on("pageerror", error => problems.push("page error: " + error));
  page.on("request", request => { if (!request.url().startsWith("file:") && !request.url().startsWith("data:")) problems.push("request: " + request.url()); });
  if (scenes) await page.addInitScript(broken => { window.__LESSON_TEST_SCENES__ = broken; }, scenes);
  await page.goto(url + (query || ""));
  return { context, page, problems };
}

async function everyBeat(browser, options, tag) {
  const { context, page, problems } = await open(browser, options, "?still");
  const lesson = await page.evaluate(() => ({ scenes: window.LESSON.scenes, contracts: window.LESSON.contracts, kernel: window.LESSON.kernel, ok: window.LESSON.check.ok, errors: window.LESSON.check.errors }));
  expect(lesson.ok, `${tag}: the page refused its own scenes: ${lesson.errors.join("; ")}`);
  const kernel = lesson.kernel, cellOf = new Map(kernel.cells.map(c => [c.label, c]));
  const reach = (label, interval) => {
    const c = cellOf.get(label), v = kernel.intervals[interval];
    const end = kernel.cells.find(o => o.nPer === c.nPer + v.nPer && o.nGen === c.nGen + v.nGen);
    return end && end.label;
  };
  const whiteLabels = new Set(kernel.cells.filter(c => c.white).map(c => c.label));
  const seenOrientations = {}, fansSeen = {}, ringsSeen = {}, homesSeen = {}, stacksSeen = {}, triadsSeen = {};
  for (const id of lesson.scenes.order) {
    const animatic = lesson.scenes.animatics[id];
    seenOrientations[id] = [];
    for (let i = 0; i < animatic.beats.length; i++) {
      await page.evaluate(([a, b]) => window.LESSON.still(a, b), [id, i]);
      const m = await page.evaluate(measure), where = `${tag} ${id} beat ${i + 1}`;
      if (seenOrientations[id][seenOrientations[id].length - 1] !== m.orientation) seenOrientations[id].push(m.orientation);
      expect(m.say.length > 0, `${where}: no caption`);
      expect(m.scroll <= 0, `${where}: the page scrolls sideways`);
      expect(!/semitone|whole tone|tritone|12-tet|\btet\b|stays fixed|["']/i.test(m.say + " " + m.detail), `${where}: a caption holds a refused word or a straight quote`);
      // The phone shows what the app shows.
      const labels = new Set(m.cells.map(c => c.label));
      if (m.orientation === "portrait") {
        expect(m.cells.every(c => c.white), `${where}: upright, a note-button outside the White Notes is shown`);
        expect(m.cells.length === kernel.phone.portrait.buttons && [...labels].every(l => whiteLabels.has(l)), `${where}: upright, ${m.cells.length} note-buttons shown`);
      } else if (m.orientation === "landscape") {
        expect(labels.size === Object.keys(APP.at_start).length && Object.keys(APP.at_start).every(l => labels.has(l)), `${where}: sideways, the note-buttons differ from the app's`);
        expect(m.cells.some(c => !c.white), `${where}: sideways, no note-button outside the White Notes is shown`);
      } else {
        // The button-field grown wider than the phone, with Re0 still at its centre, and the tonnetz on it.
        const wide = kernel.cells.filter(c => c.wide), t = m.tonnetz, near = (p, q) => Math.hypot(p[0] - q[0], p[1] - q[1]) < 0.8;
        expect(m.orientation === "wide" && labels.size === wide.length && wide.every(c => labels.has(c.label)), `${where}: the wider button-field shows ${labels.size} note-buttons, the Kernel gives ${wide.length}`);
        expect(t.ground === 1 && t.phone === 0, `${where}: the phone is still drawn around the wider button-field`);
        expect(Math.abs(m.centres["Re₀"][0] - (m.stage.x + m.stage.w / 2)) < 1, `${where}: Re₀ is not at the centre of the wider button-field`);
        expect(t.legend.shown === 0 || (t.legend.box.y + t.legend.box.h <= m.stage.y + m.stage.h && Math.max(...m.cells.map(c => m.centres[c.label][1])) < t.legend.box.y), `${where}: the legend is not under the button-field, inside the stage`);
        if (t.ghost) m.cells.forEach(c => expect(cellOf.get(c.label).even ? c.opacity === 1 : c.opacity > 0 && c.opacity <= 0.2, `${where}: ${c.label} is ${cellOf.get(c.label).even ? "faded, though it is in Re[Even]" : "not faded, though it is in Re[Odd]"}`));
        if (t.edgesShown) {
          expect(t.ghost && t.edges.length === kernel.tonnetz.edges.length, `${where}: ${t.edges.length} edges drawn, the Kernel gives ${kernel.tonnetz.edges.length}`);
          t.edges.forEach(e => expect(cellOf.get(e.from).even && cellOf.get(e.to).even && reach(e.from, e.interval) === e.to && near(e.a, m.centres[e.from]) && near(e.b, m.centres[e.to]), `${where}: the edge from ${e.from} to ${e.to} is not one ${e.interval} between two Re[Even] note-buttons`));
          const colours = new Map();
          t.edges.forEach(e => colours.set(e.interval, (colours.get(e.interval) || new Set()).add(e.stroke)));
          expect(colours.size === 3 && [...colours.values()].every(set => set.size === 1) && new Set([...colours.values()].map(set => [...set][0])).size === 3, `${where}: each kind of edge does not have one colour of its own`);
          expect(t.legend.shown === 1 && t.legend.edges.length === 3 && t.legend.edges.every(e => colours.get(e.interval) && colours.get(e.interval).has(e.stroke)), `${where}: the legend does not show the colour of each kind of edge`);
        } else expect(t.triangles.length === 0, `${where}: triads are shown without the edges of the tonnetz`);
        const inTriangle = (p, [a, b, c]) => { const side = (u, v, w) => (u[0] - w[0]) * (v[1] - w[1]) - (v[0] - w[0]) * (u[1] - w[1]); const d = [side(p, a, b), side(p, b, c), side(p, c, a)]; return !(d.some(x => x < 0) && d.some(x => x > 0)); };
        const tint = new Map();
        t.triangles.forEach(tri => {
          const known = kernel.tonnetz.triangles.find(k => k.nodes.join(" ") === tri.nodes.join(" "));
          expect(known && known.name === tri.name && known.collection === tri.collection && tri.points.every((p, i) => near(p, m.centres[tri.nodes[i]])), `${where}: the triangle named ${tri.name} is not on the note-buttons of that triad`);
          expect(tri.text === tri.name && tri.textShown === 1, `${where}: the triangle of ${tri.name} does not show its name`);
          const corners = [[tri.box.x, tri.box.y], [tri.box.x + tri.box.w, tri.box.y], [tri.box.x, tri.box.y + tri.box.h], [tri.box.x + tri.box.w, tri.box.y + tri.box.h]];
          expect(corners.every(p => inTriangle(p, tri.points)), `${where}: the name ${tri.name} does not fit inside its triangle`);
          expect(tri.touches.length === 0, `${where}: the name ${tri.name} touches the note-button ${tri.touches.join(", ")}`);
          // A major triad's triangle points up, a minor triad's down.
          const ys = tri.points.map(p => p[1]), apex = ys.find(y => ys.filter(o => Math.abs(o - y) < 0.5).length === 1), base = ys.find(y => Math.abs(y - apex) > 0.5);
          expect((tri.quality === "major") === (apex < base) && (tri.quality === "major") === (reach(tri.nodes[0], "M3") === tri.nodes[1]) && reach(tri.nodes[0], "M5") === tri.nodes[2], `${where}: the triangle of ${tri.name} does not point ${tri.quality === "major" ? "up" : "down"}`);
          tint.set(tri.collection, (tint.get(tri.collection) || new Set()).add(tri.fill));
          (triadsSeen[id] = triadsSeen[id] || new Set()).add(tri.name);
        });
        t.triangles.forEach((a, i) => t.triangles.forEach((b, j) => { if (i < j) expect(!hitsRect(a.box, b.box), `${where}: the names ${a.name} and ${b.name} lie over each other`); }));
        for (const name of new Set(t.triangles.map(tri => tri.name))) expect(t.triangles.filter(tri => tri.name === name).length === kernel.tonnetz.triangles.filter(k => k.name === name).length, `${where}: ${name} is not shown on every triangle of that triad`);
        expect(t.namesShown === t.triangles.length, `${where}: a triad's name is shown without its triangle`);
        expect([...tint.values()].every(set => set.size === 1) && new Set([...tint.values()].map(set => [...set][0])).size === tint.size, `${where}: each collection's triangles do not have one colour of their own`);
        expect(t.legend.tints.length === tint.size && t.legend.tints.every(l => tint.has(l.name) && tint.get(l.name).has(l.fill)), `${where}: the legend does not show the colour of each collection whose triads are shown`);
        if (t.legend.tints.length === 3) expect(JSON.stringify(t.legend.tintOrder) === JSON.stringify(t.legend.triangleOrder), `${where}: the legend reads ${t.legend.tintOrder.join(", ")} from left to right, but the tonnetz shows ${t.legend.triangleOrder.join(", ")}`);
      }
      // The key change: sideways, with SHIFT on screen and a pitch-name on every note-button.
      if (m.shiftHeld) {
        expect(m.orientation === "landscape", `${where}: SHIFT is shown with the phone upright`);
        expect(m.shiftShown === 1, `${where}: the word SHIFT is not shown`);
        expect(m.shiftRect.x >= m.screenRect.x && m.shiftRect.y >= m.screenRect.y && m.shiftRect.x < m.screenRect.x + m.screenRect.w / 4 && m.shiftRect.y < m.screenRect.y + m.screenRect.h / 4, `${where}: the word SHIFT is not at the top-left corner of the screen`);
      } else expect(m.shiftShown === 0, `${where}: the word SHIFT is shown without SHIFT held`);
      if (m.names !== "") {
        expect(m.shiftHeld, `${where}: pitch-names are shown without SHIFT held`);
        const key = kernel.keys[Number(m.names)];
        m.cells.forEach(c => {
          expect(c.pitch === (key.pitch_names[c.label] || ""), `${where}: ${c.label} shows ${c.pitch}, the Kernel gives ${key.pitch_names[c.label]}`);
          expect(c.pitch.length > 0 && c.nameShown === 1, `${where}: ${c.label} shows no pitch-name under its note name`);
          expect(c.pitchRect.y >= c.name.y + c.name.h * 0.6, `${where}: the pitch-name of ${c.label} is not under its note name`);
          if (m.names === "0") expect(c.pitch === APP.at_start[c.label], `${where}: ${c.label} shows ${c.pitch}, the app shows ${APP.at_start[c.label]}`);
        });
      } else m.cells.forEach(c => expect(c.pitch === "", `${where}: ${c.label} shows a pitch-name outside the key change`));
      // Interval-arrows.
      m.arrows.forEach(a => {
        const scene = animatic.arrows.find(x => x.id === a.id);
        expect(scene && reach(a.from, a.interval) === a.to && cellOf.get(a.from).nPer === scene.from.nPer && cellOf.get(a.from).nGen === scene.from.nGen, `${where}: ${a.id} does not run from its starting note to the note the Kernel's ${a.interval} reaches`);
        expect(a.text === a.interval && a.nameOpacity > 0, `${where}: ${a.id} does not show its interval's name`);
        expect(a.tipInside, `${where}: the arrowhead of ${a.id} does not end inside ${a.to}`);
        expect(a.visible >= 0.55, `${where}: only ${Math.round(a.visible * 100)}% of ${a.id} is drawn`);
        expect(a.touchesName.length === 0, `${where}: ink of ${a.id} touches the note name ${a.touchesName.join(", ")}`);
      });
      expect(m.boxClashes.length === 0, `${where}: ${m.boxClashes.join("; ")}`);
      // One interval, one shape: every arrow of an interval has one angle and one length.
      for (const interval of new Set(m.arrows.map(a => a.interval))) {
        const group = m.arrows.filter(a => a.interval === interval);
        expect(group.every(a => Math.abs(a.length - group[0].length) < 1e-3 && Math.abs(a.angle - group[0].angle) < 1e-4), `${where}: the ${interval} arrows differ in angle or length`);
      }
      // The moving arrow: one object, moved as it is, exactly onto the arrow at each stop.
      m.tracings.forEach(t => {
        const collection = animatic.collections[t.collection], stop = collection.route[t.stop];
        const stopLabel = kernel.cells.find(c => c.nPer === stop.nPer && c.nGen === stop.nGen).label, endLabel = reach(stopLabel, t.interval);
        expect(t.rigid, `${where}: the moving ${t.interval} arrow is turned or scaled`);
        expect(t.sameNode, `${where}: the moving ${t.interval} arrow was drawn again, not moved`);
        const under = m.arrows.find(a => a.from === stopLabel && a.to === endLabel);
        if (under) {
          const close = (p, q) => Math.abs(p.x - q.x) < 0.6 && Math.abs(p.y - q.y) < 0.6 && Math.abs(p.w - q.w) < 0.6 && Math.abs(p.h - q.h) < 0.6;
          expect(under.interval === t.interval && close(under.shaft, t.shaft) && close(under.head, t.head), `${where}: the moving ${t.interval} arrow does not lie exactly on ${under.id}`);
        } else expect(endLabel !== undefined, `${where}: the moving arrow points at no note-button`);
      });
      if (m.tracings.length) {
        const tips = await page.evaluate(list => list.map(t => {
          const button = [...document.querySelectorAll("#buttons .cell")].find(g => g.dataset.note === t.end).querySelector(".button");
          return button.isPointInFill(new DOMPoint(t.tip[0], t.tip[1]));
        }), m.tracings.map(t => {
          const stop = animatic.collections[t.collection].route[t.stop];
          const stopLabel = kernel.cells.find(c => c.nPer === stop.nPer && c.nGen === stop.nGen).label;
          return { tip: t.tipWorld, end: reach(stopLabel, t.interval) };
        }));
        expect(tips.every(Boolean), `${where}: the moving arrow's head does not end inside the note-button the Kernel's vector reaches`);
      }
      // A note-button's name is shown with the note-button.
      // (On the tonnetz, once triad names are shown, the names of the faded Re[Odd] note-buttons are not drawn: they would lie under the triad names.)
      const unlabelled = m.tonnetz.triangles.length > 0;
      m.cells.forEach(c => expect(unlabelled && !cellOf.get(c.label).even ? c.textOpacity === 0 : c.textOpacity === c.opacity, `${where}: the name of ${c.label} is not shown as its note-button is`));
      // The tonic indicator stands on its note-button.
      if (animatic.beats[i].key === "names.five-of-five")
        expect(m.tonic?.note === "Do₋₁", `${where}: Five of Five requires its tonic on Do₋₁, found ${m.tonic?.note}`);
      if (m.tonic) expect(Math.hypot(m.tonic.at[0] - m.tonic.button[0], m.tonic.at[1] - m.tonic.button[1]) < 0.8, `${where}: the tonic indicator does not stand on ${m.tonic.note}`);
      // A fan: six interval-arrows from one tonic to six other White Notes, the tonic marked.
      const fanArrows = m.arrows.filter(a => a.id.startsWith("fan-"));
      const tonics = [...new Set(fanArrows.map(a => a.from))];
      tonics.forEach(tonic => {
        const fan = fanArrows.filter(a => a.from === tonic);
        expect(fan.length === 6 && new Set(fan.map(a => a.to)).size === 6 && fan.every(a => cellOf.get(a.to).white), `${where}: the fan from ${tonic} is not six arrows to six White Notes`);
        expect(JSON.stringify(fan.map(a => a.interval[1]).sort()) === JSON.stringify(["2", "3", "4", "5", "6", "7"]), `${where}: the fan from ${tonic} does not point to the degrees 2 to 7`);
      });
      if (tonics.length === 1 && m.tonic) {
        expect(m.tonic.note === tonics[0], `${where}: the tonic indicator is on ${m.tonic.note}, the fan starts on ${tonics[0]}`);
        const list = (fansSeen[id] = fansSeen[id] || []);
        if (!list.length || list[list.length - 1].tonic !== tonics[0]) list.push({ tonic: tonics[0], at: m.tonic.at, majors: fanArrows.filter(a => a.interval[0] === "M").length, centres: m.centres });
      }
      // The Perfect Unison is a mark on one note-button; the Perfect Octave is an arrow straight up to the same syllable.
      m.marks.forEach(mark => expect(mark.text === "P1" && Math.abs(mark.ring.x + mark.ring.w / 2 - m.centres[mark.note][0]) < 0.8 && Math.abs(mark.ring.y + mark.ring.h / 2 - m.centres[mark.note][1]) < 0.8, `${where}: the mark ${mark.id} is not a P1 ring on ${mark.note}`));
      m.arrows.filter(a => a.interval === "P8").forEach(a => expect(cellOf.get(a.from).name === cellOf.get(a.to).name && cellOf.get(a.to).octave === cellOf.get(a.from).octave + 1 && Math.abs(Math.abs(a.angle) - Math.PI / 2) < 1e-3, `${where}: ${a.id} is not an arrow straight up to the same syllable one octave higher`));
      // An arrow-stack: one object, moved as it is; at each stop every member runs from note-button to
      // note-button by its own interval, and the stack lies on the thirds of the note it starts on.
      m.stacks.forEach(stack => {
        const wanted = lesson.contracts.animatics[id].stacks.find(w => w.id === stack.id), circle = kernel.circles.thirds;
        const at = circle.notes.findIndex(n => n.name === cellOf.get(stack.first).name), own = stack.members.map((_, k) => circle.steps[(at + k) % 7]);
        // Where the contract applies the chord shape to another note, the stack need not fit that note's own thirds, and may reach notes outside the White Notes.
        const applied = !!(wanted && wanted.applied && wanted.applied.stops.includes(stack.stop));
        expect(stack.rigid && stack.namesMoveWith && stack.namesShown === 1, `${where}: the arrow-stack ${stack.id} is turned or scaled, or its names do not move with it`);
        expect(stack.sameNode, `${where}: the arrow-stack ${stack.id} was drawn again, not moved`);
        expect(wanted && stack.first === kernel.cells.find(c => c.name === wanted.route[stack.stop][0] && c.octave === wanted.route[stack.stop][1]).label, `${where}: the arrow-stack ${stack.id} does not start on the note of its stop`);
        expect(wanted && JSON.stringify(stack.members.map(member => member.interval)) === JSON.stringify(wanted.thirds), `${where}: the arrow-stack ${stack.id} is not ${wanted && wanted.thirds.join(" then ")}`);
        expect((JSON.stringify(stack.members.map(member => member.interval)) === JSON.stringify(own)) !== applied, `${where}: the arrow-stack ${stack.id} ${applied ? "is not applied to another note on" : "does not fit on"} ${stack.first}, whose thirds are ${own.join(" then ")}`);
        if (applied) expect(JSON.stringify(stack.members.filter(member => !member.endWhite).map(member => cellOf.get(member.end).name)) === JSON.stringify(wanted.applied.borrows), `${where}: ${wanted.applied.name} does not borrow ${wanted.applied.borrows.join(", ")}`);
        stack.members.forEach(member => {
          expect(member.tailInside && member.tipInside && member.endShown && (applied || member.endWhite), `${where}: the ${member.interval} of the arrow-stack ${stack.id} does not run from ${member.start} to the note-button the Kernel's vector reaches`);
          expect(member.text === member.interval, `${where}: a member of the arrow-stack ${stack.id} does not show its interval's name`);
          expect(member.visible >= 0.55, `${where}: only ${Math.round(member.visible * 100)}% of a member of the arrow-stack ${stack.id} is drawn`);
          expect(member.touchesName.length === 0, `${where}: ink of the arrow-stack ${stack.id} touches the note name ${member.touchesName.join(", ")}`);
        });
        expect(stack.nameClashes.length === 0, `${where}: ${stack.nameClashes.join("; ")}`);
        const seen = (stacksSeen[id] = stacksSeen[id] || {});
        (seen[stack.id] = seen[stack.id] || new Set()).add(stack.stop);
      });
      // The circle diagram.
      if (m.ring && m.ring.place === "ring") {
        const r = m.ring, circle = kernel.circles[r.id], TAU = 2 * Math.PI, byName = new Map(r.notes.map(n => [n.name, n]));
        expect(r.shown === 1 && r.notes.length === 7 && r.notes.every(n => n.opacity === 1 && n.text === n.name), `${where}: the Circle of ${r.id} does not show its seven notes, each with its name`);
        expect(r.notes.every(n => n.upright), `${where}: a note of the circle is turned; the outline is always upright`);
        // Re is at the top, and every note stands at the angle that the pitch-widths of the arcs before it give.
        const radius = n => Math.hypot(n.at[0] - r.centre[0], n.at[1] - r.centre[1]);
        const top = r.notes.reduce((a, b) => (a.at[1] < b.at[1] ? a : b));
        expect(top.name === "Re" && Math.abs(top.at[0] - r.centre[0]) < 0.8, `${where}: ${top.name} is at the top of the circle, not Re`);
        let width = 0;
        circle.steps.forEach((interval, i) => {
          const note = byName.get(circle.notes[i].name), wanted = width / (circle.periods * kernel.cents.P8) * TAU;
          const found = (Math.atan2(note.at[0] - r.centre[0], -(note.at[1] - r.centre[1])) + TAU) % TAU;
          expect(Math.abs(found - wanted) < 0.006 || Math.abs(found - wanted - TAU) < 0.006, `${where}: ${note.name} stands at ${(found * 360 / TAU).toFixed(1)} degrees, its arcs' pitch-widths give ${(wanted * 360 / TAU).toFixed(1)}`);
          expect(Math.abs(radius(note) - radius(top)) < 0.8, `${where}: ${note.name} is not on the circle`);
          width += kernel.cents[interval];
        });
        r.arcs.forEach(a => {
          const i = Number(a.id.split("-")[1]) - 1;
          expect(a.ring === r.id && a.interval === circle.steps[i] && a.from === circle.notes[i].name && a.to === circle.notes[(i + 1) % 7].name, `${where}: the arc ${a.id} is not the ${circle.steps[i]} from ${circle.notes[i].name}`);
          // An arc is named by its interval, never by a width in cents.
          expect(a.text === a.interval, `${where}: the arc ${a.id} shows ${a.text}, not its interval's name`);
          expect(Math.abs(a.span - kernel.cents[a.interval] / (circle.periods * kernel.cents.P8) * TAU) < 1e-4, `${where}: the length of the arc ${a.id} is not its interval's share of the circle`);
          expect(a.tipInside && a.tailInside, `${where}: the arc ${a.id} does not run from ${a.from} to ${a.to}`);
          expect(a.visible >= 0.55, `${where}: only ${Math.round(a.visible * 100)}% of the arc ${a.id} is drawn`);
          const inRect = (p, q) => p[0] > q.x && p[0] < q.x + q.w && p[1] > q.y && p[1] < q.y + q.h;
          r.notes.forEach(n => {
            expect(!a.points.some(p => inRect(p, n.nameRect)), `${where}: ink of the arc ${a.id} touches the name ${n.name}`);
            const hit = a.box.x < n.nameRect.x + n.nameRect.w && n.nameRect.x < a.box.x + a.box.w && a.box.y < n.nameRect.y + n.nameRect.h && n.nameRect.y < a.box.y + a.box.h;
            expect(!hit, `${where}: the name of the arc ${a.id} lies over the name ${n.name}`);
          });
        });
        if (r.tonic) { const note = byName.get(r.tonic.note); expect(note && Math.hypot(r.tonic.at[0] - note.at[0], r.tonic.at[1] - note.at[1]) < 0.8, `${where}: the tonic indicator does not stand on ${r.tonic.note} of the circle`); }
        expect(/cents/i.test(m.say + " " + m.detail) === false, `${where}: a caption beside a circle states a width in cents`);
        (ringsSeen[id] = ringsSeen[id] || new Set()).add(r.id);
      }
      // Before the notes are lifted off the button-field, each lies exactly on its note-button.
      if (m.ring && m.ring.place === "field") {
        m.ring.notes.forEach(n => { const h = m.ring.homes[n.name]; expect(h && Math.abs(n.box.x - h.x) < 0.8 && Math.abs(n.box.y - h.y) < 0.8 && Math.abs(n.box.w - h.w) < 0.8 && Math.abs(n.box.h - h.h) < 0.8, `${where}: ${n.name} of the circle does not lie exactly on its note-button`); });
        (homesSeen[id] = homesSeen[id] || new Set()).add(m.ring.id);
      }
      if (shots && tag === "desktop") await (await page.$("#stage")).screenshot({ path: path.join(shots, `${id}-${String(i + 1).padStart(2, "0")}.png`) });
    }
  }
  if (shots) await page.screenshot({ path: path.join(shots, `page-${tag}.png`), fullPage: true });
  // Goals stated on the whole animatic.
  const walk = "diatonic_do_mode";
  for (const id of lesson.scenes.order) {
    const required = lesson.contracts.animatics[id], said = lesson.scenes.animatics[id].beats.map(b => b.say).join(" ");
    expect(JSON.stringify(seenOrientations[id]) === JSON.stringify(required.orientations), `${tag} ${id}: the phone is held ${seenOrientations[id]}, the contract says ${required.orientations}`);
    [].concat(required.names || []).forEach(name => expect(said.includes(name), `${tag} ${id}: no caption names ${name}`));
    // Goal: each circle of the contract is shown, and its notes are lifted from the note-buttons.
    (required.circles || []).forEach(circle => expect(ringsSeen[id] && ringsSeen[id].has(circle.id), `${tag} ${id}: the Circle of ${circle.id} is never shown`));
    (required.stacks || []).forEach(stack => expect(stacksSeen[id] && stacksSeen[id][stack.id] && new Set(stack.route.map((_, n) => n).filter(n => stacksSeen[id][stack.id].has(n)).map(n => stack.route[n].join(""))).size === new Set(stack.route.map(pair => pair.join(""))).size, `${tag} ${id}: the arrow-stack ${stack.id} is not shown on every note of its route`));
    if (required.tonnetz) { const all = required.tonnetz.collections.flatMap(c => c.order); expect(triadsSeen[id] && all.every(name => triadsSeen[id].has(name)), `${tag} ${id}: not every triad of the three collections is shown on the tonnetz`); }
    if (required.ring) expect(homesSeen[id] && homesSeen[id].size > 0, `${tag} ${id}: the notes of the circle are never shown on their note-buttons`);
    if (required.traversal) {
      // Goal of the traversal: from Fa, each tonic is one M5 above the tonic before, and the tonic
      // indicator moves by one and the same vector on screen at every step.
      const seen = fansSeen[id] || [];
      expect(seen.length === required.traversal.count && seen[0].tonic === cellOf.get(kernel.traversal[0].tonic.label).label, `${tag} ${id}: ${seen.length} tonics shown along the traversal, ${required.traversal.count} required from ${required.traversal.from.join("")}`);
      const moves = seen.slice(1).map((step, i) => [step.at[0] - seen[i].at[0], step.at[1] - seen[i].at[1]]);
      expect(moves.every(v => Math.hypot(v[0] - moves[0][0], v[1] - moves[0][1]) < 0.8), `${tag} ${id}: the tonic indicator does not move by one vector at every step`);
      seen.slice(1).forEach((step, i) => expect(reach(seen[i].tonic, required.traversal.interval) === step.tonic, `${tag} ${id}: ${step.tonic} is not one ${required.traversal.interval} above ${seen[i].tonic}`));
      // The on-screen move is the move from a note-button to the note-button one M5 above it.
      if (moves.length) { const a = seen[0].centres[seen[0].tonic], b = seen[0].centres[seen[1].tonic]; expect(Math.hypot(moves[0][0] - (b[0] - a[0]), moves[0][1] - (b[1] - a[1])) < 0.8, `${tag} ${id}: the tonic indicator's move is not the M5 between two note-buttons`); }
      expect(JSON.stringify(seen.map(step => step.majors)) === JSON.stringify([6, 5, 4, 3, 2, 1, 0]), `${tag} ${id}: the major intervals along the traversal number ${seen.map(step => step.majors)}`);
    }
  }
  const names = lesson.scenes.animatics[walk] ? lesson.scenes.animatics[walk].beats.map(b => b.say).join(" ") : null;
  if (names !== null) expect(names.includes("Diatonic Do-mode") && names.includes(kernel.do_mode.steps.join(", ")), `${tag}: the second animatic does not name Diatonic Do-mode and its interval-cycle`);
  expect(problems.length === 0, `${tag}: ${problems.join("; ")}`);
  await context.close();
  return lesson;
}

// Every note a contract asks an animatic to sing, in order (the same plan the build checks).
function expectedSung(required, kernel) {
  const plan = required.sung_plan || [{ kind: "sung" }, { kind: "modes" }, { kind: "ring_walks" }].filter(p => p.kind in required);
  if (!plan.length) return null;
  const named = pair => kernel.cells.find(c => c.name === pair[0] && c.octave === pair[1]);
  const step = (cell, interval) => kernel.cells.find(c => c.nPer === cell.nPer + kernel.intervals[interval].nPer && c.nGen === cell.nGen + kernel.intervals[interval].nGen);
  const modeOf = name => kernel.modes.find(m => m.tonic.label.startsWith(name)).mode;
  const note = (cell, more) => Object.assign({ cell, pitch: null, ring: null, after: null, needs: [], stack: null, with: null, mode: null, named: null }, more);
  const out = [];
  const chord = (root, intervals, more) => {
    const cells = [named(root)];
    intervals.forEach(interval => cells.push(step(cells[cells.length - 1], interval)));
    const needs = cells.slice(1).map((cell, i) => [cells[i], cell]);
    cells.forEach((cell, i) => out.push(note(cell, Object.assign({ needs, with: i, mode: modeOf(root[0]), named: null }, more))));
  };
  for (const part of plan) {
    if (part.kind === "sung") required.sung.forEach(([name, octave, pitch]) => out.push(note(named([name, octave]), { pitch, after: "beat" })));
    else if (part.kind === "modes" || part.kind === "ring_walks") for (const walk of required[part.kind]) {
      let cell = named(walk.tonic);
      out.push(note(cell, { ring: walk.ring || null, mode: walk.ring ? walk.mode || null : null }));
      for (const interval of walk.steps) { const after = cell; cell = step(cell, interval); out.push(note(cell, { ring: walk.ring || null, after })); }
    } else if (part.kind === "ring_triads") for (const triad of required.ring_triads) {
      let cell = named(triad.root);
      out.push(note(cell, { ring: "thirds", mode: modeOf(triad.root[0]) }));
      for (const interval of triad.thirds) { const after = cell; cell = step(cell, interval); out.push(note(cell, { ring: "thirds", after })); }
      chord(triad.root, triad.thirds, { ring: "thirds" });
    } else if (part.kind === "triads") required.triads.forEach(triad => chord(triad.root, triad.thirds, {}));
    else if (part.kind === "triad") { const triad = required.triads.find(t => t.root.join() === part.root.join()); chord(triad.root, triad.thirds, {}); }
    else if (part.kind === "chords") required.chords.forEach(named => chord(named.root, named.thirds, { mode: null, named: named.name }));
    else if (part.kind === "ring_chord") { const c = kernel.circles.thirds, i = c.notes.findIndex(n => n.name === part.root[0]); chord(part.root, Array.from({ length: part.count }, (_, k) => c.steps[(i + k) % 7]), { ring: "thirds", mode: null }); }
    else if (part.kind === "stack") {
      const stack = required.stacks.find(w => w.id === part.id);
      // A chord shape that the contract applies to another note is named by its chord name, not by a mode.
      part.stops.forEach(stop => chord(stack.route[stop], stack.thirds, Object.assign({ stack: [stack.id, stop] }, stack.applied ? { mode: null, named: stack.applied.stops.includes(stop) ? stack.applied.name : stack.id } : {})));
    }
  }
  return out;
}

// The page in motion, with its timers run fast: what is sung, and what is on screen when it is sung.
async function inMotion(browser, lesson) {
  const { context, page, problems } = await open(browser, { viewport: { width: 1280, height: 900 } }, "?speed=40");
  const kernel = lesson.kernel;
  // The page opens on content, before anything is pressed.
  const opening = await page.evaluate(measure);
  expect(opening.cells.length > 0 && opening.say.length > 0 && opening.stage.h > 200, "the page does not open on content");
  if (shots) await page.screenshot({ path: path.join(shots, "opening.png") });
  await page.click("#play");
  // Every sound is decoded before the first beat plays; the page decodes them one after another, so wait for the last.
  await page.waitForFunction(() => window.LESSON.sound.buffers.size >= Object.keys(VOICE).length + Object.keys(NARRATION).length, null, { timeout: 60000 }).catch(() => {});
  const counts = await page.evaluate(() => ({ buffers: window.LESSON.sound.buffers.size, voices: Object.keys(VOICE).length + Object.keys(NARRATION).length }));
  expect(counts.buffers > 0, "no sound was decoded after Play");
  expect(counts.buffers === counts.voices, `only ${counts.buffers} of ${counts.voices} sounds were decoded`);
  // Play to the end: Play runs every beat of both animatics in order.
  const total = lesson.scenes.order.reduce((n, id) => n + lesson.scenes.animatics[id].beats.length, 0);
  await page.waitForFunction(last => !window.LESSON.at.playing && window.LESSON.at.animatic === last.id && window.LESSON.at.beat === last.beat, { id: lesson.scenes.order[lesson.scenes.order.length - 1], beat: lesson.scenes.animatics[lesson.scenes.order[lesson.scenes.order.length - 1]].beats.length - 1 }, { timeout: 120000 }).catch(() => fail(`Play did not reach the last of the ${total} beats`));
  const heard = await page.evaluate(() => window.LESSON.sound.heard);
  const pitchOf = h => kernel.keys[h.key].pitch_names[h.note];
  heard.forEach(h => expect(h.hz !== null && Math.abs(h.hz / kernel.keys[h.key].hertz[h.note] - 1) < 1e-9, `${h.note} is sung at ${h.hz} Hz, the Kernel gives ${kernel.keys[h.key].hertz[h.note]}`));
  const cellOf = new Map(kernel.cells.map(c => [c.label, c])), named = pair => kernel.cells.find(c => c.name === pair[0] && c.octave === pair[1]);
  const step = (cell, interval) => kernel.cells.find(c => c.nPer === cell.nPer + kernel.intervals[interval].nPer && c.nGen === cell.nGen + kernel.intervals[interval].nGen);
  for (const id of lesson.scenes.order) {
    const animatic = lesson.scenes.animatics[id], required = lesson.contracts.animatics[id];
    const beats = animatic.beats.map(b => b.id), sung = heard.filter(h => beats.includes(h.beat));
    // Goal: the notes of the contract's plan are sung, in order: each at its pitch where the contract states one, on
    // the circle or the button-field as the contract says; what shows the interval from the note before is on screen,
    // undimmed, when a note of a walk sounds; every interval of a chord is on screen and its notes sound together.
    const wanted = expectedSung(required, kernel);
    if (wanted) {
      expect(JSON.stringify(sung.map(h => h.note)) === JSON.stringify(wanted.map(w => w.cell.label)), `${id} sings ${sung.map(h => h.note + " " + pitchOf(h)).join(", ")}`);
      if (sung.length === wanted.length) sung.forEach((h, i) => {
        const w = wanted[i], now = cellOf.get(h.note), shownBeat = animatic.beats.find(b => b.id === h.beat);
        if (w.pitch !== null) expect(pitchOf(h) === w.pitch, `${id}: ${h.note} sounds ${pitchOf(h)}, the contract says ${w.pitch}`);
        expect(h.ring === w.ring, `${id}: ${h.note} is sung ${h.ring ? "on the Circle of " + h.ring : "on the button-field"}`);
        const arrowShown = (a, b) => animatic.arrows.some(x => h.arrows.includes(x.id) && x.from.nPer === a.nPer && x.from.nGen === a.nGen && step(a, x.interval) === b);
        const arcShown = (a, b) => {
          const circle = kernel.circles[w.ring], index = circle.notes.findIndex(n => n.name === a.name);
          return circle.notes[(index + 1) % 7].name === b.name && h.arcs.includes(`${w.ring}-${index + 1}`) && step(a, circle.steps[index]) === b;
        };
        let before = w.after;
        if (before === "beat") before = required.constructions.length && i > 0 && sung[i - 1].beat === h.beat ? cellOf.get(sung[i - 1].note) : null;
        if (before) expect(w.ring ? arcShown(before, now) : arrowShown(before, now), `${id}: no ${w.ring ? "arc" : "interval-arrow"} from ${before.label} is on screen, undimmed, when ${h.note} is sung`);
        const onStack = w.stack !== null && h.stack !== null && h.stack.id === w.stack[0] && h.stack.stop === w.stack[1];
        if (w.stack !== null) expect(onStack, `${id}: ${h.note} does not sound with the arrow-stack ${w.stack[0]} at stop ${w.stack[1]}`);
        w.needs.forEach(([a, b]) => expect(onStack || (w.ring ? arcShown(a, b) : arrowShown(a, b)), `${id}: the ${w.ring ? "arc" : "interval-arrow"} from ${a.label} is not on screen when the chord with ${h.note} sounds`));
        if (w.with !== null) expect(sung[i - w.with].beat === h.beat && sung[i - w.with].at === h.at, `${id}: the notes of the chord with ${h.note} do not sound together`);
        if (w.mode) expect(((shownBeat.say || "") + " " + (shownBeat.caption || "")).includes(w.mode), `${id}: ${w.mode} is not named while ${h.note} is sung`);
        // A chord is named in the caption shown while it sounds, or, where the lesson builds up to the name, within the two captions after it.
        if (w.named) { const index = animatic.beats.indexOf(shownBeat); expect(animatic.beats.slice(index, index + 3).some(b => (b.say || "").includes(w.named)), `${id}: the chord ${w.named} is not named when ${h.note} is sung, nor in the two captions after`); }
      });
    }
    // Each mode is named when it starts and, but for the last, when it ends: the caption before its walk and the caption
    // after. The last walk ends the walks with its own sentence, said after its notes are sung.
    (required.modes || []).forEach((mode, n) => {
      const last = n === required.modes.length - 1;
      const index = animatic.beats.findIndex(b => (b.silent ? b.caption || "" : b.say).startsWith(named(mode.tonic).label + " "));
      const walk = animatic.beats[index];
      expect(index > 0 && animatic.beats[index - 1].say.includes(mode.mode) && (last ? !walk.silent && walk.sayAt >= walk.actions.filter(a => a.do === "press").length * 900 : animatic.beats[index + 1].say.includes(`That was ${mode.mode}`)),
        `${id}: ${mode.mode} is not named before ${last ? "its walk, or its walk does not end with its own sentence after the notes" : "and after its walk"}`);
    });
  }
  // Goal: the triads of the tonnetz are filled in in the contract's order: the White Notes from Do5, then the
  // Parallel Minor Notes from Do:La5, then the Parallel Major Notes.
  const shownOrder = await page.evaluate(() => window.LESSON.at.triadsShown);
  for (const id of lesson.scenes.order) {
    const wanted = lesson.contracts.animatics[id].tonnetz;
    if (wanted) expect(JSON.stringify(shownOrder) === JSON.stringify(wanted.collections.flatMap(c => c.order)), `${id}: the triads are shown in the order ${shownOrder.join(", ")}`);
  }
  // The second walk of Do-mode is shown without a new explanation: its beat has no narration.
  const doWalks = lesson.scenes.animatics.diatonic_do_mode ? lesson.scenes.animatics.diatonic_do_mode.beats.filter(b => b.actions.some(a => a.do === "press" && a.sing)) : null;
  if (doWalks) expect(doWalks.length === 2 && doWalks[1].silent && doWalks[1].say === "", "the second walk is explained again");
  expect(problems.length === 0, problems.join("; "));
  await context.close();
}

// At real speed, three goals of the owner's notes of 2026-11-28.
//   (m) Each interval-arrow of Diatonic Do-mode's walk from Do0 flashes, one after another, within 0.2 s of the moment
//       the narration begins to name its interval (as narrate_beats.py --cues measured it in the recording).
//   (n) The Seven Modes opens on the two-octave interval stack of Do-mode from Do-1, drawn as the Do-mode lesson's last
//       beat draws it, with the tonic indicator on Do-1; the indicator glides to Re-1, and the stack is dimmed before
//       Re-mode is played.
//   (p) While a mode is played, each of its intervals undims as it sounds and stays undimmed; then the tonic indicator
//       slides quickly to the next mode's tonic and the whole stack dims again.
async function cuesAndGlides(browser, lesson) {
  const { context, page, problems } = await open(browser, { viewport: { width: 1280, height: 900 } }, "#diatonic_do_mode/1");
  const kernel = lesson.kernel, cellOf = new Map(kernel.cells.map(c => [c.label, c]));
  const step = (cell, interval) => kernel.cells.find(c => c.nPer === cell.nPer + kernel.intervals[interval].nPer && c.nGen === cell.nGen + kernel.intervals[interval].nGen);
  const walk = lesson.scenes.animatics.diatonic_do_mode, modes = lesson.scenes.animatics.the_seven_modes;
  // (m)
  const cuedIndex = walk.beats.findIndex(b => b.cues);
  expect(cuedIndex >= 0, "no beat of Diatonic Do-mode flashes its interval-arrows as they are named");
  if (cuedIndex >= 0) {
    const cued = walk.beats[cuedIndex], cues = await page.evaluate(id => NARRATION[id] && NARRATION[id].cues, cued.id);
    expect(cues && cues.starts_s.length === cued.cues.arrows.length, `${cued.id}: the recording has no measured time for each interval it names`);
    const running = page.evaluate(([a, i]) => window.LESSON.move(a, i), ["diatonic_do_mode", cuedIndex]);
    if (shots) { await page.waitForFunction(() => window.LESSON.sound.flashed.length >= 3, null, { timeout: 30000 }).catch(() => {}); await page.waitForTimeout(150); await (await page.$("#stage")).screenshot({ path: path.join(shots, "m-arrow-flash.png") }); }
    await running;
    const flashed = await page.evaluate(id => window.LESSON.sound.flashed.filter(f => f.beat === id), cued.id);
    expect(JSON.stringify(flashed.map(f => f.arrow)) === JSON.stringify(cued.cues.arrows), `${cued.id}: the arrows flash in the order ${flashed.map(f => f.arrow)}`);
    let from = cellOf.get(kernel.cells.find(c => c.name === "Do" && c.octave === 0).label);
    cued.cues.arrows.forEach((arrowId, i) => {
      const arrow = walk.arrows.find(a => a.id === arrowId), f = flashed[i];
      expect(arrow && arrow.interval === cued.cues.intervals[i] && arrow.from.nPer === from.nPer && arrow.from.nGen === from.nGen, `${cued.id}: the ${i + 1}th flashed arrow is not the ${cued.cues.intervals[i]} from ${from.label}`);
      if (arrow) from = step(from, arrow.interval);
      if (f && cues) {
        expect(f.shown, `${cued.id}: ${arrowId} flashes while it is not on screen`);
        expect(Math.abs(f.at - cues.starts_s[i]) <= 0.2, `${cued.id}: ${arrowId} flashes at ${f.at.toFixed(3)} s, its interval is named at ${cues.starts_s[i]} s`);
      }
    });
    console.log(`(m) flashes at ${flashed.map(f => f.at.toFixed(2)).join(", ")} s; names said at ${cues ? cues.starts_s.join(", ") : "?"} s`);
  }
  // (n) The stack is the Do-mode lesson's last picture: the same interval-arrows, drawn at the same places.
  const drawnAt = async (id, i) => { await page.evaluate(([a, b]) => window.LESSON.still(a, b), [id, i]); return (await page.evaluate(measure)).arrows.map(a => [a.id, a.interval, a.from, a.to, a.length, a.angle].join(" ")).sort(); };
  const doStack = await drawnAt("diatonic_do_mode", walk.beats.length - 1);
  // The page samples the tonic indicator, as drawn, and the interval-arrows' state, every 30 ms while a beat plays.
  const sampled = async index => page.evaluate(async i => {
    const samples = [], g = document.getElementById("tonic-indicator"), started = performance.now();
    const timer = setInterval(() => {
      const m = new DOMMatrixReadOnly(getComputedStyle(g).transform), s = window.LESSON.state();
      samples.push({ t: (performance.now() - started) / 1000, x: m.e, y: m.f, note: g.dataset.note, shown: [...s.arrows], dim: [...s.dim] });
    }, 30);
    await window.LESSON.move("the_seven_modes", i);
    clearInterval(timer);
    return samples;
  }, index);
  const chain = modes.arrows.filter(a => /^(first|second)-/.test(a.id)).map(a => a.id);
  const centre = label => [cellOf.get(label).cx, cellOf.get(label).cy];
  const glides = (samples, a, b, within) => {
    const [ax, ay] = centre(a), [bx, by] = centre(b), len = Math.hypot(bx - ax, by - ay);
    const between = samples.filter(s => { const u = ((s.x - ax) * (bx - ax) + (s.y - ay) * (by - ay)) / (len * len), off = Math.abs((s.x - ax) * (by - ay) - (s.y - ay) * (bx - ax)) / len; return u > 0.05 && u < 0.95 && off < 1; });
    const end = samples[samples.length - 1];
    return between.length >= 3 && Math.hypot(end.x - bx, end.y - by) < 0.8 && (within === undefined || between[between.length - 1].t - between[0].t <= within);
  };
  const tonicOf = (beatIndex) => modes.beats[beatIndex].actions.filter(a => a.do === "tonic").map(a => a.note);
  await page.evaluate(() => window.LESSON.still("the_seven_modes", 0));
  // The end state of beat 1 has the indicator on Re; the screenshot waits for the beat to put it on Do, then for the glide.
  const onNote = name => page.waitForFunction(n => (document.getElementById("tonic-indicator").dataset.note || "").startsWith(n), name, { timeout: 30000 });
  const firstGlide = onNote("Do").then(() => onNote("Re")).then(async () => { await page.waitForTimeout(300); if (shots) await (await page.$("#stage")).screenshot({ path: path.join(shots, "n-tonic-glide.png") }); }).catch(() => {});
  const one = await sampled(0);
  await firstGlide;
  const [doLow, reLow] = tonicOf(0);
  const opening = one[0];
  expect(opening && opening.note === doLow && chain.every(id => opening.shown.includes(id) && !opening.dim.includes(id)), `the_seven_modes beat 1 does not open on the whole stack, undimmed, with the tonic indicator on ${doLow}`);
  expect(glides(one, doLow, reLow), `the_seven_modes beat 1: the tonic indicator does not glide from ${doLow} to ${reLow}`);
  expect(chain.every(id => one[one.length - 1].dim.includes(id)), "the_seven_modes beat 1: the stack is not dimmed before Re-mode is played");
  await page.evaluate(() => window.LESSON.still("the_seven_modes", 0));
  const modesStack = (await page.evaluate(measure)).arrows.filter(a => chain.includes(a.id)).map(a => [a.id, a.interval, a.from, a.to, a.length, a.angle].join(" ")).sort();
  expect(JSON.stringify(modesStack) === JSON.stringify(doStack), "the_seven_modes beat 1: the stack is not drawn as the last beat of Diatonic Do-mode draws it");
  // (p) Every walk, and the move to the next mode after it.
  const required = lesson.contracts.animatics.the_seven_modes.modes;
  let beatIndex = 1;
  for (let n = 0; n < required.length; n++, beatIndex += 2) {
    const heardBefore = await page.evaluate(() => window.LESSON.sound.heard.length);
    if (shots && n === 0) page.waitForFunction(k => window.LESSON.sound.heard.length >= k, heardBefore + 5, { timeout: 30000 }).then(() => page.waitForTimeout(200)).then(async () => (await page.$("#stage")).screenshot({ path: path.join(shots, "p-undimmed-while-played.png") })).catch(() => {});
    const played = await sampled(beatIndex);
    const heard = (await page.evaluate(() => window.LESSON.sound.heard)).slice(heardBefore);
    const walked = modes.beats[beatIndex].actions.filter(a => a.do === "undim").flatMap(a => a.arrows);
    expect(chain.every(id => played[0].shown.includes(id) && played[0].dim.includes(id)), `the_seven_modes beat ${beatIndex + 1}: the whole stack is not shown dimmed when ${required[n].mode} begins`);
    heard.forEach((h, k) => expect(JSON.stringify(chain.filter(id => h.arrows.includes(id)).sort()) === JSON.stringify(walked.slice(0, k).sort()), `the_seven_modes beat ${beatIndex + 1}: when note ${k + 1} of ${required[n].mode} sounds, the undimmed intervals are not the ${k} played so far`));
    const end = played[played.length - 1];
    expect(walked.length === 7 && walked.every(id => !end.dim.includes(id)) && chain.filter(id => !walked.includes(id)).every(id => end.dim.includes(id)), `the_seven_modes beat ${beatIndex + 1}: ${required[n].mode}'s seven intervals do not stay undimmed to the end of the walk`);
    if (n + 1 < required.length) {
      const next = await sampled(beatIndex + 1), [to] = tonicOf(beatIndex + 1);
      expect(glides(next, end.note, to, 0.6), `the_seven_modes beat ${beatIndex + 2}: the tonic indicator does not slide quickly from ${end.note} to ${to}`);
      expect(chain.every(id => next[next.length - 1].dim.includes(id)), `the_seven_modes beat ${beatIndex + 2}: the stack does not dim again for ${required[n + 1].mode}`);
    }
  }
  expect(problems.length === 0, problems.join("; "));
  await context.close();
}

// The page at its real speed: Play moves, sound starts, Pause stops.
async function realSpeed(browser, lesson) {
  // A beat that sings notes, of the page's own lessons.
  const id = lesson.scenes.order.find(i => lesson.scenes.animatics[i].beats.some(b => b.actions.some(a => a.do === "press" && a.sing)));
  if (!id) return;
  const sings = lesson.scenes.animatics[id].beats.findIndex(b => b.actions.some(a => a.do === "press" && a.sing));
  const { context, page, problems } = await open(browser, { viewport: { width: 1280, height: 900 } }, `#${id}/${sings + 1}`);
  // Within its beat's own time, the first notes the beat sings (two, or its one) are sung.
  const want = Math.min(2, lesson.scenes.animatics[id].beats[sings].actions.filter(a => a.do === "press" && a.sing).length);
  await page.click("#play");
  const began = Date.now();
  await page.waitForFunction(n => window.LESSON.sound.heard.length >= n, want, { timeout: 30000 }).catch(() => {});
  const waited = (Date.now() - began) / 1000;
  const during = await page.evaluate(() => ({ playing: window.LESSON.at.playing, heard: window.LESSON.sound.heard.length, pressed: document.querySelectorAll(".cell.pressed").length, sounding: window.LESSON.sound.playing.length, state: window.LESSON.sound.context && window.LESSON.sound.context.state }));
  expect(during.playing && during.heard >= want, `at real speed, after ${waited.toFixed(1)} seconds ${during.heard} of ${want} notes were sung`);
  expect(during.state === "running", `the sound output is ${during.state}`);
  if (shots) await page.screenshot({ path: path.join(shots, "playing.png") });
  await page.click("#play");
  const after = await page.evaluate(() => ({ playing: window.LESSON.at.playing, label: document.getElementById("play").textContent }));
  expect(!after.playing && after.label === "Play", "Pause did not stop the animatic");
  expect(problems.length === 0, problems.join("; "));
  await context.close();
}

// Narration: every spoken beat has its recording, the recording plays with the beat, and the beat lasts at least as long.
async function narration(browser, lesson) {
  const first = lesson.scenes.order[0];
  const { context, page, problems } = await open(browser, { viewport: { width: 1280, height: 900 } }, `#${first}/${Math.min(2, lesson.scenes.animatics[first].beats.length)}`);
  const spoken = lesson.scenes.order.flatMap(id => lesson.scenes.animatics[id].beats).filter(b => !b.silent);
  const held = await page.evaluate(() => Object.fromEntries(Object.entries(NARRATION).map(([id, n]) => [id, n.seconds])));
  const missing = spoken.filter(b => !(b.id in held)).map(b => b.id);
  expect(missing.length === 0, `no narration recording for ${missing.length} of ${spoken.length} spoken beats: ${missing.slice(0, 4).join(", ")}`);
  if (!missing.length) {
    const short = await page.evaluate(() => window.LESSON.scenes.order.flatMap(id => window.LESSON.scenes.animatics[id].beats).filter(b => !b.silent && window.LESSON.length(b) < NARRATION[b.id].seconds * 1000).map(b => b.id));
    expect(short.length === 0, `beats shorter than their narration: ${short.join(", ")}`);
    await page.click("#play");
    await page.waitForFunction(() => window.LESSON.sound.playing.length > 0, null, { timeout: 15000 }).catch(() => fail("the narration of a beat does not play with the beat"));
    const total = Object.values(held).reduce((a, b) => a + b, 0);
    console.log(`narration: ${spoken.length} recordings, ${total.toFixed(0)} seconds`);
  }
  expect(problems.length === 0, problems.join("; "));
  await context.close();
}

// The page opened with no address of its own (a preview that hands the browser the page's text, not its file).
async function withoutAnAddress(browser) {
  const context = await browser.newContext({ viewport: { width: 1000, height: 900 } });
  const page = await context.newPage();
  const problems = [];
  page.on("console", message => { if (message.type() === "error") problems.push("console: " + message.text()); });
  page.on("pageerror", error => problems.push("page error: " + error));
  // The page's text is handed to the browser directly: the document's address is about:blank.
  await page.setContent(fs.readFileSync(path.resolve(file), "utf8"));
  const shown = await page.evaluate(() => ({ ok: window.LESSON.check.ok, cells: document.querySelectorAll("#buttons .cell").length, banner: !document.getElementById("banner").hidden }));
  expect(shown.ok && shown.cells > 0 && !shown.banner, "opened with no address of its own, the page shows no animatic");
  await page.click("#next");
  await page.waitForTimeout(300);
  expect(await page.evaluate(() => window.LESSON.at.beat) === 1, "opened with no address of its own, Next does not move to the next beat");
  expect(problems.length === 0, "opened with no address of its own: " + problems.join("; "));
  await context.close();
}

// Broken scenes, each of which the page must refuse.
function brokenScenes(scenes) {
  const copy = () => JSON.parse(JSON.stringify(scenes));
  const walk = s => s.animatics.diatonic_do_mode;
  const cases = [];
  // Each broken scene breaks one lesson, and is tried on the page that holds that lesson.
  let lessonOf = null;
  const on = id => { lessonOf = scenes.animatics[id] ? id : null; return !!lessonOf; };
  const add = (name, change) => { if (!lessonOf) return; const s = copy(); change(s); cases.push({ name, scenes: s }); };
  on("diatonic_do_mode");
  add("one M3 arrow in place of two M2 arrows", s => { const a = walk(s).arrows; a[0].interval = "M3"; a.splice(1, 1); });
  add("eight arrows of which the first is an M3", s => { walk(s).arrows[0].interval = "M3"; });
  add("an authored endpoint", s => { walk(s).arrows[2].to = { nPer: 1, nGen: -3 }; });
  add("a multiplier", s => { walk(s).arrows[0].multiplier = 2; });
  add("a break in the chain", s => { walk(s).arrows[3].from = walk(s).arrows[5].from; });
  add("an arrow that belongs to no construction", s => { walk(s).arrows.push({ id: "extra", interval: "M3", direction: 1, from: walk(s).arrows[0].from }); });
  add("a moving arrow with a scale", s => { walk(s).collections["M2-shape"].scale = 1.2; });
  add("a moving arrow of another interval", s => { walk(s).collections["M2-shape"].member.interval = "M3"; });
  add("a moving arrow with a changed route", s => { walk(s).collections["m2-shape"].route[1] = walk(s).collections["M2-shape"].route[1]; });
  add("a beat that shows an unknown arrow", s => { walk(s).beats[2].actions.push({ do: "arrows", show: ["first-9"] }); });
  on("the_seven_modes");
  const modes = s => s.animatics.the_seven_modes;
  add("tonics folded into one octave: a tonic that is not one M5 above the tonic before", s => { modes(s).arrows.filter(a => a.id.startsWith("fan-Do-1-")).forEach(a => { a.from = { nPer: a.from.nPer + 1, nGen: a.from.nGen }; }); });
  add("a fan arrow of another interval", s => { modes(s).arrows.find(a => a.id === "fan-Fa-2-M4").interval = "m4"; });
  add("a Perfect Octave drawn as two arrows' worth: an M2 named octave", s => { modes(s).arrows.find(a => a.id === "octave").interval = "M2"; });
  on("two_circles");
  const circles = s => s.animatics.two_circles;
  add("a beat that shows an unknown arc", s => { circles(s).beats[1].actions.push({ do: "arcs", show: ["seconds-8"] }); });
  add("a beat that shows an unknown circle", s => { circles(s).beats[1].actions.push({ do: "ring", show: "fourths" }); });
  add("a note of the circle lifted from another note-button", s => { circles(s).ring.home.Do = circles(s).ring.home.Re; });
  add("an arc stated by the scene", s => { circles(s).ring.arcs = [{ from: "Re", to: "Fa", interval: "M2" }]; });
  on("the_triads");
  const triads = s => s.animatics.the_triads;
  add("a triad drawn as one M5 arrow in place of an M3 and an m3", s => { const a = triads(s).arrows; a[0].interval = "M5"; a.splice(1, 1); });
  add("a triad with its thirds in the other order", s => { const a = triads(s).arrows; a[0].interval = "m3"; a[1].interval = "M3"; });
  add("an arrow-stack of one combined arrow", s => { const m = triads(s).stacks["major-triad"].members; m[0].interval = "M5"; m.splice(1, 1); });
  add("an arrow-stack with a scale", s => { triads(s).stacks["minor-triad"].scale = 1.1; });
  add("an arrow-stack moved to a note it does not fit", s => { triads(s).stacks["major-triad"].route[1] = triads(s).stacks["minor-triad"].route[0]; });
  add("an arrow-stack whose members do not join", s => { const m = triads(s).stacks["minor-triad"].members; m[1].from = m[0].from; });
  on("chord_names");
  const names = s => s.animatics.chord_names, arrowOf = (s, id) => names(s).arrows.find(a => a.id === id);
  add("Do5 drawn as one M5 arrow, with no M3 and no m3", s => { names(s).arrows = names(s).arrows.filter(a => !/^chord-Do5-[12]$/.test(a.id)); });
  add("the span of Do5 drawn as an M3", s => { arrowOf(s, "chord-Do5-span").interval = "M3"; });
  add("Do7 with a minor seventh", s => { arrowOf(s, "chord-Do7-3").interval = "m3"; });
  add("a chord shape applied to Re that is given Re's own thirds", s => { const m = names(s).stacks.So7.members; m[0].interval = "m3"; m[1].interval = "M3"; });
  add("Re:So7 started on another note", s => { names(s).stacks.So7.route[1] = names(s).stacks.So7.route[0]; });
  on("the_tonnetz");
  add("a triad on the tonnetz that the Kernel does not name", s => { s.animatics.the_tonnetz.beats[5].actions.push({ do: "triads", show: ["Do:Mi5"] }); });
  return cases;
}

(async () => {
  if (shots) fs.mkdirSync(shots, { recursive: true });
  const browser = await chromium.launch({ args: ["--autoplay-policy=no-user-gesture-required"] });
  const lesson = await everyBeat(browser, { viewport: { width: 1280, height: 900 }, colorScheme: "light" }, "desktop");
  await everyBeat(browser, { viewport: { width: 390, height: 844 }, colorScheme: "dark", deviceScaleFactor: 2 }, "phone");
  await inMotion(browser, lesson);
  await realSpeed(browser, lesson);
  if (lesson.scenes.animatics.diatonic_do_mode && lesson.scenes.animatics.the_seven_modes) await cuesAndGlides(browser, lesson);
  await withoutAnAddress(browser);
  await narration(browser, lesson);
  for (const broken of brokenScenes(lesson.scenes)) {
    const { context, page } = await open(browser, { viewport: { width: 1280, height: 900 } }, "?still", broken.scenes);
    const result = await page.evaluate(() => ({ ok: window.LESSON.check.ok, banner: !document.getElementById("banner").hidden, arrows: document.querySelectorAll("#arrows .arrow").length }));
    expect(!result.ok && result.banner && result.arrows === 0, `the page accepted a broken scene: ${broken.name}`);
    await context.close();
  }
  await browser.close();
  const beats = lesson.scenes.order.reduce((n, id) => n + lesson.scenes.animatics[id].beats.length, 0);
  if (failures.length) { console.error(`\n${failures.length} failures`); process.exit(1); }
  console.log(`PASS: ${beats} beats at two screen sizes, the animatics in motion, at real speed and with no address, the narration, the flashes, glides and dimming of the owner's notes of 2026-11-28, ${brokenScenes(lesson.scenes).length} broken scenes refused`);
})().catch(error => { console.error(error); process.exit(1); });
