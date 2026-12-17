<!--
SPDX-FileCopyrightText: 2026 Jim Plamondon
SPDX-License-Identifier: Apache-2.0
-->
# Lessons

Read `LESSON_DESIGN_NOTES.md` before creating or changing a lesson.

The narrated introduction keeps attribution on `Credits.html`, reached by the Credits link on `The_MeloPresto_Music_System.html`. `build_series.py` generates both pages and includes them in `--previews` output. The shared presentation rule in `introduction_narration/series_credits.py` gives credit and notice containers no screen space in any series animatic, including hosted frames; the containers remain available to their playback code. Attribution text and source links are read from the existing lesson sources. Every fresh build applies this rule through `series_controls.apply`; `python Lessons/build_series.py --restamp --previews <directory>` refreshes shared presentation in already-built pages without resynthesizing their audio or rebuilding media. Verify with `NODE_PATH=$(npm root -g) node Lessons/introduction_narration/verify_credits.js <preview-directory> <screenshot-directory>`.

The staff drawings in “The crescent clef”, “One fingering”, “Other tunings” and “After Guido” come from MeloPresto Score exports. Pitch indicators show the sounding pitch without trailing punctuation, such as “C4”; scale-dot labels retain their full note names, such as “Do₀”. Correct engraving in Score and rebuild the exports and lesson pages together; do not alter exported glyph paths in the HTML. The native recorded-painter tests cover this punctuation rule and its spacing. Score defaults to double-column scale-dot labels: Do/Re/Fa/So on the left, Mi/La/Ti on the right, retaining the 9-point base size. Single-column is an explicit user choice; tuning never switches the grouping. Lesson builders use this default. The tonic pitch indicator normally sits opposite its note name. When near-unison dot pairs occupy both sides, the pitch sits immediately outside its own tonic name, away from the dots; Score reserves clearance from the crescent and uses the same layout for pitch click targets.

`FaTi_Traversal.html` is one self-contained page (inline SVG (Scalable Vector Graphics), inline JavaScript, no external requests). The page draws a button-field of 90 note-buttons and runs two lessons on that button-field. Both lessons state one rule: the diatonic scale is one Circle of Seconds, each Xx-mode starts the circle on a different note, and no step changes and no note moves.

**The traversal.** In both lessons the tonic starts on Fa and goes up to Ti along one M5-line: the seven tonics are one stack of six M5s, Fa₋₂, Do₋₁, So₋₁, Re₀, La₀, Mi₁, Ti₁. These seven notes are the Re0-Centered Diatonic Scale as lattice notes (no period added to any of them). On the button-field the seven tonics lie on one straight line, and each move of the tonic indicator is the same M5.

- **Seven tonics, one Circle of Seconds** (`FaTi_Diatonic_Traversal`). The page builds one arrow-stack of 31 interval-arrows once, from Fa₋₂ up to Ti₂: the Circle of Seconds M2, M2, M2, m2, M2, M2, m2, walked through every White Note from the first tonic to one P8 above the last tonic. Each step moves only the tonic indicator (the hollow, vertex-up square that marks the tonic) one M5 up. The seven interval-arrows from the tonic to one P8 above the tonic are drawn at full strength, and the other 24 are drawn faintly. The 31 interval-arrows are the same 31 drawn objects, unmoved, at every step.
- **Six intervals from each tonic** (`FaTi_Interval_Traversal`). At each tonic the page draws six interval-arrows from the tonic to the other six White Notes. Major (M) is the larger size of an interval and minor (m) is the smaller size. Fa-mode has six major intervals; each step along the M5-line has one fewer; Ti-mode has none.

Controls: Previous, Next and Replay buttons, a click on the button-field (next step), the left and right arrow keys, and two lesson tabs. The address `FaTi_Traversal.html#FaTi_Interval_Traversal/4` opens the fourth step of the second lesson. Add `?still` to the address to turn all motion off.

## Files

| File | Role |
|---|---|
| `FaTi_Traversal.template.html` | Source of the page, with three placeholders. Edit this file, not the output. |
| `FaTi_Traversal.html` | **Generated** (`GEN-001`, `GEN-002`): the template plus the Kernel facts, the contract and the scenes. Tracked as the deliverable. |
| `lesson-contracts.json` | The interval-arrow contract of each lesson. The contract stays outside the scenes, so a change to a scene cannot switch the check off. |
| `build_lessons.py` | Runs the exporter, builds the scenes from the Kernel facts, checks the scenes against the contract, embeds the three JSON (JavaScript Object Notation) blocks, and optionally runs the browser check. |
| `verify_lessons.js` | Headless browser check with Playwright: every step of both lessons, at a desktop size and a phone size. |
| `../tools/lesson_geometry_export/` | The exporter (`cargo run -p lesson-geometry-export`). Every position, outline, note name, interval vector and mode comes from the exporter, and the exporter reaches the Kernel only through `melo-api`. |
| `../tools/tests/test_lesson_contracts.py` | Tests of the build script's contract check, with the broken scenes the check must refuse. |

Rebuild and check, from the repository root:

```sh
python3 Lessons/build_lessons.py
NODE_PATH=$(npm root -g) python3 Lessons/build_lessons.py --verify --shots <directory>
```

## Where each fact comes from

Nothing on the button-field is drawn by hand. The exporter calls the Kernel through `melo-api` (`API-002`).

- **Note-buttons.** `melo_api::whobawi_pane_layout_json(680, 400, 96/25.4, fingertip, false, La, 0)`, with the fingertip width from `melo_api::universal_defaults_json` (18 mm). The reply gives each note-button's lattice note, center and canonical outline. The pane is centered on La₀, so its nine rows (four and a half row-pairs) hold the seven tonics and the P8 above each tonic: Fa₋₂ is in the lowest row and Ti₂ is in the highest row.
- **Note names and octave text.** `melo_api::note_name_display_label`, `melo_api::octave_number` and `melo_api::octave_number_display_text`.
- **Interval vectors.** `melo_api::interval_for_label_json` for the thirteen intervals M2 through m7 and P8.
- **White Notes.** `melo_api::is_diatonic`; the exporter requires the White Notes to be the seven note-classes from Fa to Ti on the M5-line.
- **The tonics.** The exporter starts on Fa₋₂ and adds one M5 six times with `melo_api::note_transpose_json`. The exporter requires the seven notes to be the seven White Notes in M5-line order, and requires the Kernel to name the interval between each tonic and the next as M5.
- **The Circle of Seconds.** `melo_api::scale_diatonic_json` gives the cycle of steps. The exporter starts the cycle on the first tonic and moves one step at a time with `melo_api::note_transpose_json` until the walk reaches one P8 above the last tonic. The exporter requires every note of the walk to be a White Note.
- **The modes.** For each tonic, the exporter takes the rotation of the cycle that starts on the tonic, requires the seven steps of the walk from that tonic to be that rotation, and names each of the six intervals from the tonic with `melo_api::interval_for_vector_json`.

## The interval-arrow contract

The page follows `RULES/MeloPresto_Animatics.md` of the MeloPresto workspace: every interval-arrow represents one interval alone.

- A scene states, for each interval-arrow, only an identifier, an interval, a direction and a starting lattice note. The page derives the end note from the Kernel's interval vector. A scene that states an end note, a multiplier or any other key is refused.
- `lesson-contracts.json` states the traversal once, as an ordered construction of six M5s from Fa₋₂ to Ti₁. The tonic of step 1 is the construction's starting note, and the tonic of each later step is the note one more M5 up. No lesson has a tonic list of its own, so no lesson can place a tonic off the stack of M5s.
- `lesson-contracts.json` also lists the required interval-arrows: for the first lesson an ordered construction of 31 constituent intervals from Fa₋₂ to Ti₂; for the second lesson the six intervals of each tonic.
- The check runs twice: in `build_lessons.py` before the page is written, and in the page before anything is drawn. The check covers the count, the identity and direction of each interval-arrow, continuity through the intermediate notes, the end note, the tonics, and the closure of seven steps one P8 above each tonic. In the first lesson a step may state only a tonic and a mode, so no step can change an interval-arrow.
- A page that fails the check shows a red banner, draws no interval-arrow and logs a console error.
- The visible shaft and arrowhead are inset along the canonical vector to clear the note names. Each inset is fitted to the drawn width of the note name at that end (a name with a negative octave number, such as Fa₋₂, is wider): at most 24% of the length at the start, 27% at the end and 45% in total, so at least 55% of each interval-arrow is drawn. The insets never change the end notes.
- Two or three interval-arrows that leave one tonic along one line (for example M2, M3 and M4 from Fa) keep the same line, because an offset or a curve would give an interval-arrow an endpoint that the Kernel did not derive. The longer interval-arrow is drawn wider and underneath, so each shaft can be followed to its own arrowhead.

## What the browser check proves

`verify_lessons.js` loads the page at 1280 by 900 (light) and at 390 by 844 (dark) and visits all 28 steps. At each step the check measures the drawing itself:

- the interval-arrows on screen are the required ones, each from its starting note to the note the Kernel's vector reaches, each with its interval name;
- every arrowhead ends inside its target note-button, and at least 55% of every interval-arrow is drawn;
- no ink of an interval-arrow touches the note name at its start or at its end;
- every interval name is clear of the other interval names, of the note names and of all ink;
- interval-arrows on one line from one note have different widths, the longer one wider and underneath;
- the tonic indicator stands on the step's tonic;
- the tonics are Fa, Do, So, Re, La, Mi, Ti, and from each step to the next the tonic indicator moves by one and the same vector on screen, the M5 between two note-buttons, upward: the seven tonics lie on one straight line;
- in the first lesson the 31 interval-arrows are the same 31 objects with the same outlines at every step, the seven from the tonic at full strength and the other 24 faint;
- with motion on, the page opens on content (all 31 interval-arrows drawn) and seven interval-arrows are at full strength after the build;
- no console error, no request that leaves the page, no sideways scroll.

The check then gives the page 13 broken scenes and requires the page to refuse each one: one M3 arrow in place of two M2 arrows; a first arrow that is an M3; an authored endpoint; a multiplier; a break in the chain; a step that changes an arrow; a tonic one P8 below the stack of M5s; tonics that go up an M5 and down an M4 by turns; an arrow-stack that stops below the last tonic's P8; a fan arrow with another interval; a fan arrow that does not start on the tonic; a fan with five arrows; a fan whose tonic is one P8 below the stack of M5s.

## Colors

White Notes are Bone (`#F6EFE2`), the other notes are Rosewood (`#4A2220`), and the background is Brass (`#C9A44C`). A major interval is blue (`#0a6fc2`) and a minor interval is orange (`#c8540a`). Every interval also shows its name, so color is never the only sign.

## The narrated introduction series

`series.json` lists the fifteen narrated pages of the introduction to the MeloPresto Music System, in order, each with its folder, title and running time. Nothing else states the order. `build_series.py` builds the index page `The_MeloPresto_Music_System.html` from it, with relative links that work when the page is opened from disk; `build_series.py --previews <folder>` also copies every built page into one folder beside an index page that links to the copies.

Every page has the same controls: Play and Pause, Previous, "Step X of Y", Next, Start again and Proceed. Every page always plays its sound. Each page's builder adds Proceed through `introduction_narration/series_controls.py`: Proceed is disabled until the viewer is at the last step and that step's narration and media have ended, whether the viewer got there by Play or by Next; it then opens the next page of the series at its first step, and on the last page it opens the index page. A page opened by Proceed (its address carries `?proceed=1`) plays from step 1 by itself; a page opened any other way waits for Play. If the browser refuses the page sound until a click on it, a large Continue button covers the page, and one click on it starts Play. `build_series.py --previews` gives every copy the current Proceed script (`series_controls.restamp`).

`introduction_narration/verify_playback_controls.js <page>...` checks the controls of each page, and that a page opened by Proceed plays by itself while a page opened by its address does not; `--chain <first page>` steps through the whole series with Next and Proceed in a Google Chrome window without the autoplay flag until the index page opens, checking that each page reached by Proceed is heard, and then that every page shows Continue and starts on one click when sound is refused until a click. If a hosted sentence is separately refused, the check presses its visible Play narration retry and still requires playback. The page "The staff laid across the button-field, and the geometry the brain uses" hosts two pages in turn (`staff_cross_field/build_staff_and_brain.py`); their own checks run on it through `introduction_narration/hosted.js`.
