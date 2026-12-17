<!--
SPDX-FileCopyrightText: 2026 Jim Plamondon
SPDX-License-Identifier: Apache-2.0
-->
# Lesson Design Notes

*Read this file before creating a new lesson or changing an existing lesson in `Lessons/`.*

Source conversation (2026-10-06 to 2026-11-11), Direct Instruction applied to the MeloPresto Music System:
https://claude.ai/code/session_01PBxN7dY78U57kKj5Fg4bRx

Jim asked to be reminded to review that conversation when lesson creation starts. An agent that is about to create or change a lesson should remind Jim and point to the link above and to this file.

## 1. Direct Instruction principles to apply

Direct Instruction is Siegfried Engelmann's teaching method: scripted, carefully sequenced lessons in which the teacher models each skill explicitly and students practice to mastery.

- **Task analysis:** Teach the smallest component skills in dependency order: interval shape, interval addition, note-class names on the M5-line, scale as a cycle closing at P8, the seven Xx-modes, chords as interval chains, then Dynamic Tonality.
- **Faultless communication:** Choose example sets that allow only one interpretation. Sameness principle: show one interval shape from many starting notes, octaves, and tunings. Difference principle: show an example and a non-example that differ in only one feature, such as M2 and m2 from one starting note.
- **Model, lead, test:** The lesson demonstrates, then the lesson guides the learner, then the learner responds alone.
- **Many responses, fast pacing, a clear signal to respond.**
- **Immediate error correction:** model, lead, test, then a delayed retest of the same item later in the lesson.
- **Mastery before advancement:** about 90% accuracy, and response time counts.
- **Placement tests,** so experienced learners skip lessons already mastered.
- **Parallel tracks with cumulative review:** for example, a shapes track, a names track, an ear track, and a playing track in each lesson.
- **Teach the general case:** one rule that covers every instance.
- **Field-testing through A/B testing of the courseware:** log errors at the level of single items, choose the outcome metric (delayed retention and transfer) before the test starts, use enough learners, and get consent for minors.

## 2. Correction: modes are starting notes, not altered scales

Rule: the diatonic scale is one fixed Circle of Seconds, `[M2, M2, m2, M2, M2, M2, m2]` (`Theory.md`, the section on modes). Each Xx-mode starts that one Circle of Seconds on a different note Xx. No step shrinks, no step grows, and no note moves. Brightness order equals starting-note order on the M5-line: Fa, Do, So, Re, La, Mi, Ti.

Rejected framing (TiMS): lining the seven modes up under one common tonic, then describing each mode change as one step shrinking from M2 to m2, a neighboring step growing from m2 to M2, and one scale degree being lowered by A1. That framing is TiMS thinking, and new lessons must not teach the modes that way.

## 3. The lessons that state the rule

`Lessons/FaTi_Traversal.html` holds two lessons on one button-field, and both state the rule of section 2 (owner decisions of 2026-11-23).

Design goal of both lessons, which gives the traversal its name (owner statement of 2026-11-24): the tonic starts on Fa and goes up to Ti along one M5-line. The seven tonics are one stack of six M5s: Fa₋₂, Do₋₁, So₋₁, Re₀, La₀, Mi₁, Ti₁. A lesson must not fold the tonics into one P8.

- **Seven tonics, one Circle of Seconds** (`FaTi_Diatonic_Traversal`). One arrow-stack of seconds is built once on the White Notes, from the first tonic to one P8 above the last tonic: Fa to So (M2), So to La (M2), La to Ti (M2), Ti to Do (m2), Do to Re (M2), Re to Mi (M2), Mi to Fa (m2), and so on upward. The interval-arrows never change. Each step moves only the tonic indicator (the hollow, vertex-up square that marks the tonic) one M5 up the M5-line: Fa, Do, So, Re, La, Mi, Ti. The seven steps from the tonic are drawn at full strength and the other steps faintly.
- **Six intervals from each tonic** (`FaTi_Interval_Traversal`). At each tonic, six interval-arrows run from the tonic to the other six White Notes. Each step draws the six interval-arrows of the new tonic afresh. No interval-arrow shrinks or grows.

The two scripts that used the rejected framing, `FaTi_Diatonic_Traversal.js` and `FaTi_Interval_Traversal.js`, were removed on 2026-11-23. `Lessons/README.md` describes how the page is built and checked.

