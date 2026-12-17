// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
//
// For the checks of a page that a series page hosts in a frame (Lessons/staff_cross_field/build_staff_and_brain.py):
// `inside(tab, name)` returns the page opened in `tab` itself or, when `tab` holds the hosting page, the frame of that
// name, shown, with its own title and controls back, so that a check presses the hosted page's own buttons and reads
// its own state as on the page alone. With { controls: false } the hosted page stays as the series page shows it
// (without its own title and controls), for checks that measure how it fits the screen. A Frame answers evaluate, click, $, waitForFunction and waitForTimeout as a page
// does; screenshots of the whole screen and listeners stay on the tab.
async function inside(tab, name, { controls = true } = {}) {
  if (!(await tab.evaluate(() => !!window.MELO_HOST))) return tab;
  await tab.evaluate(n => window.MELO_HOST.focus(n), name);
  const frame = tab.frame({ name });
  if (!frame) throw new Error(`the hosting page has no frame named ${name}`);
  await frame.waitForFunction(() => !!document.getElementById("play"));
  if (controls) await frame.evaluate(() => { const hide = document.getElementById("melo-hosted"); if (hide) hide.remove(); dispatchEvent(new Event("resize")); });
  await tab.waitForTimeout(300);
  return frame;
}
module.exports = { inside };
