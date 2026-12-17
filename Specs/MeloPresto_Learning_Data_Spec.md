<!--
SPDX-FileCopyrightText: 2026 Jim Plamondon
SPDX-License-Identifier: Apache-2.0
-->

# MeloPresto Learning Data Specification

**Status:** draft 0.1, 2026-10-21. **Author:** Jim Plamondon / Claude (Anthropic)

This specification states what learning data MeloPresto collects, where that data may travel, and what MeloPresto may conclude from it. Code that collects, stores, uploads, or reports learning data cites the `LDATA` rule it satisfies. A change to the data MeloPresto collects changes this specification first; the privacy policy and the app-store privacy labels are derived from it, never the other way round.

## 1. Purpose and scope

MeloPresto collects learning data for two purposes:

1. **Improve MeloPresto.** Find the lessons, tasks, and interface choices that slow learners down, and fix them.
2. **Measure MeloPresto's rate of learning against TiMS.** Compare how fast MeloPresto learners reach defined milestones with published rates of learning under TiMS instruction (Section 8).

Both purposes are served by measures computed on the learner's own devices. MeloPresto does not need raw audio, identities, or advertising data for either purpose, so it does not collect them.

This specification was written without legal counsel. It follows the strictest common requirements of the laws listed in Section 9, so that most of those laws are either satisfied or never triggered. It is a design contract, not legal advice. Section 10 lists the questions a lawyer should answer when one becomes affordable.

## 2. Terms

- **Raw input:** the learner's microphone audio, and the full event stream from the phone instrument.
- **Derived measure:** a number computed from raw input that cannot be turned back into the raw input. Examples: pitch error in cents, timing error in milliseconds, whether a sung syllable was correct.
- **Learner record:** the derived measures for one learner, held on that learner's own computer.
- **Anonymous total:** a count, median, or other summary computed across many learners that identifies no learner.
- **Milestone:** a defined, notation-neutral learning outcome, such as performing a heard melody within a stated pitch and timing tolerance.
- **Benchmark:** a published measurement of how long TiMS learners take to reach an outcome equivalent to a milestone.
- **Age signal:** the age range of the user that an operating system or app store passes to an app.
- **Launch region:** a country or region where MeloPresto has reviewed its obligations and enabled anonymous-total upload (`LDATA-024`).

## 3. Devices and data paths

MeloPresto runs on two devices. The phone runs MeloPresto Jammer, the instrument. The computer (macOS or Windows) runs the courseware. The learner's voice reaches the courseware through the computer's own microphone, not through the phone.

| Input | Path | Content | Rule |
| --- | --- | --- | --- |
| Instrument playing | Phone to computer, local connection | MeloPresto-defined control data: buttons, timing, pressure, motion values | `LDATA-003` |
| Instrument sound | Synthesized on the phone or the computer | Sound MeloPresto generates, not a person's voice | None needed |
| Solfa singing | Computer microphone to courseware, same computer | A human voice | `LDATA-001`, `LDATA-002`, `LDATA-005` |
| Learning measures | Courseware to the learner record, same computer | Derived measures | `LDATA-010` |
| Anonymous totals | Computer to MeloPresto servers | Summaries only | `LDATA-011` |

## 4. Rules

### 4.1 Raw input stays where it is captured

`LDATA-001` Raw voice audio never leaves the computer that captures it. The courseware measures each sung note in memory and discards the audio once the note is measured. Raw voice audio is not written to disk unless the learner turns on `LDATA-002`.

`LDATA-002` An optional "play back my singing" feature may store recordings on the learner's own computer. It is off by default, is turned on by the learner, stores recordings only locally, deletes them in one action, and never uploads them.

`LDATA-003` The phone-to-computer link carries only MeloPresto-defined control data (consistent with `RT-002`) over a local connection. The courseware does not relay the raw phone event stream to MeloPresto servers.

`LDATA-004` Only derived measures leave the courseware's measurement code. The derived-measure schema contains no audio, no free text, no contact details, no precise location, and no advertising or hardware identifiers.

`LDATA-005` MeloPresto never uses a voice to identify or verify a speaker. It computes and stores no voiceprints, speaker embeddings, or other features whose purpose is to tell one voice from another.

### 4.2 Three tiers of learning data

`LDATA-010` **Tier A, learner record.** Each learner's derived measures are stored on that learner's own computer and used to give that learner feedback and to adapt lessons. Tier A is available to every learner of every age in every region.

`LDATA-011` **Tier B, anonymous totals.** The courseware uploads only summaries that identify no learner. An upload carries no account identifier, no device identifier, and no persistent installation identifier. Server logs do not retain IP addresses beyond what the transport needs to deliver the request. Published or stored totals cover at least 20 learners each; a smaller group is merged or withheld.

`LDATA-012` **Tier C, per-learner cloud record.** A cloud copy of a learner record (for example, to continue on a second computer) is offered only to adults, only by opt-in, and only after the privacy policy describes it. Tier C is not part of the first release.

### 4.3 Age and region

`LDATA-020` At first run the courseware establishes an age range. It uses the operating-system or app-store age signal where one is available; otherwise it asks a neutral age question that does not suggest an answer.

`LDATA-021` For learners under 13, Tier B and Tier C are off and no account is created. Tier A works normally.

`LDATA-022` For learners aged 13 to 17, Tier B and Tier C are off in the first release. Tier A works normally.

`LDATA-023` A learner whose age is unknown is treated as under 18.

`LDATA-024` Tier B is enabled only for adults in launch regions. The first launch regions are the United States, the European Economic Area, the United Kingdom, and Canada. Elsewhere, MeloPresto runs with Tier A only until the region is reviewed.

### 4.4 No third parties in the learning data

`LDATA-030` MeloPresto shows no advertising, sells no personal data, and shares no personal data for advertising. The courseware and MeloPresto Jammer include no third-party analytics, advertising, or attribution software development kits.

`LDATA-031` A hosting provider that receives Tier B uploads acts only on MeloPresto's instructions. European uploads are stored in Europe, or transferred under the EU-U.S. Data Privacy Framework or Standard Contractual Clauses.

### 4.5 Security

`LDATA-040` Tier B endpoints accept uploads and return nothing about any learner. Every endpoint that returns learner data (Tier C, when it exists) requires authentication and returns only the authenticated learner's own data.

`LDATA-041` All uploads use TLS. Stored learning data is encrypted at rest.

### 4.6 Retention and learner control

`LDATA-050` The learner can delete the whole learner record, and any local recordings, in one action from the courseware's settings.

`LDATA-051` Tier B upload batches are deleted within 30 days of being added into anonymous totals. The anonymous totals may be kept indefinitely.

`LDATA-052` When Tier C exists, a learner can export or delete the cloud record, and requests are completed within 30 days.

### 4.7 Telling learners

`LDATA-060` The privacy policy and the app-store privacy labels are written from this specification and change only when it changes.

`LDATA-061` Before the courseware first uses the microphone, it explains in one or two plain sentences that singing is analysed on the learner's computer and that the voice is not recorded or sent anywhere.

### 4.8 Schools

`LDATA-070` In classroom use, the courseware creates no per-student cloud accounts, and Tier B is off unless the school turns it on. MeloPresto provides schools with a one-page data-handling statement drawn from this specification, for review under the U.S. Family Educational Rights and Privacy Act (FERPA) and similar laws.

## 5. Derived-measure catalogue

| Measure | Unit | Tier A | Tier B (as totals only) |
| --- | --- | --- | --- |
| Task and milestone identifiers | identifier | Yes | Yes |
| Pitch error per sung or played note | cents | Yes | Median and spread per task |
| Timing error per note | milliseconds | Yes | Median and spread per task |
| Solfa syllable correct | yes / no | Yes | Share correct per task |
| Practice time per session | minutes | Yes | Median per milestone |
| Cumulative practice time to each milestone | hours | Yes | Median and quartiles per milestone |
| Days since first use, at each milestone | days | Yes | Median per milestone |
| Still active at day 90 and day 365 | yes / no | Yes | Share of each starting cohort |
| Courseware version, operating system family, tuning in use | category | Yes | Counts |

A starting cohort is the set of learners who began in the same calendar month. Each installation reports its own day-90 and day-365 status once, as a single anonymous count increment for its cohort month; no identifier links the two reports.

## 6. Architecture placement

Pitch and syllable measurement analyses audio buffers but performs no audio input or output, so `ARCH-005` permits the analysis itself to live in a platform-neutral crate while microphone capture stays in the platform layer. Where the analysis lives, and whether syllable recognition uses an operating-system recognizer set to on-device mode or a small bundled model, is decided in a separate architecture decision. Either choice must satisfy `LDATA-001` and `LDATA-005`.

## 7. Verification (proposed)

| Rule | Check | Kind |
| --- | --- | --- |
| `LDATA-001`, `LDATA-004` | The upload payload schema admits only the fields in Section 5; a test rejects any payload carrying audio, free text, or identifiers | Auto (test) |
| `LDATA-002` | The playback feature defaults to off; a test confirms no recording file exists after a lesson with the feature off | Auto (test) |
| `LDATA-005` | Review confirms no speaker-identification model or feature extractor is linked | Manual |
| `LDATA-011` | A test confirms totals for groups of fewer than 20 learners are withheld | Auto (test) |
| `LDATA-020` to `LDATA-024` | A table-driven test covers each age range and region against the tier switches | Auto (test) |
| `LDATA-030` | A dependency scan rejects known analytics, advertising, and attribution packages in courseware and Jammer manifests | Auto (scan) |
| `LDATA-040` | An endpoint test confirms Tier B endpoints return no learner data | Auto (test) |
| `LDATA-060`, `LDATA-061` | Review compares the privacy policy, store labels, and microphone notice with this specification | Manual |

## 8. Comparing MeloPresto with TiMS

MeloPresto measures its own learners (Section 5) and compares them with published TiMS benchmarks. It runs no comparison trial of its own; a trial is optional future work.

`LDATA-080` Each milestone is notation-neutral and instrument-neutral, consistent with MeloPresto being a replacement for TiMS rather than a pathway into it (`MeloPresto.md`). Each milestone is paired with a published benchmark, and the reason the two are equivalent is written down before MeloPresto measures the milestone.

`LDATA-081` Results count every learner who started a milestone, including learners who stopped, and report medians. Every milestone is reported, including any where MeloPresto is not faster.

`LDATA-082` Retention at day 90 and day 365 (Section 5) is reported against published school-ensemble retention studies.

`LDATA-083` The benchmark papers, the equivalence reasons, the analyses, and their dates are kept as the substantiation file in the private repository (`PRIV-002`). Public claims about MeloPresto's speed of learning rest on that file.

`LDATA-084` MeloPresto makes no claim, in the product or in its marketing, that it improves intelligence, cognition, memory, school performance, or health. "Smarter at music" refers to musical understanding.

## 9. Laws this specification is designed around (informational)

The following were identified by web search and from general knowledge, without access to statute texts, in October 2026. They explain the rules above; they are not a complete or verified legal analysis.

| Jurisdiction | Law | Rules that respond to it |
| --- | --- | --- |
| United States | FTC Act, Section 5 (deception; claim substantiation) | `LDATA-060`, `LDATA-080` to `LDATA-084` |
| United States | Children's Online Privacy Protection Act (COPPA), under 13 | `LDATA-021`, `LDATA-023` |
| United States | Family Educational Rights and Privacy Act (FERPA) | `LDATA-070` |
| U.S. states | Biometric laws in Illinois, Texas, and Washington | `LDATA-001`, `LDATA-005` |
| U.S. states | Teen privacy and design-code laws (for example New York, Connecticut, Maryland, Colorado) | `LDATA-022`, `LDATA-030` |
| U.S. states | App-store and operating-system age-signal laws (Texas, Utah, Louisiana, Alabama; California from 2027) | `LDATA-020` |
| European Economic Area, United Kingdom | GDPR and UK GDPR; UK Age Appropriate Design Code | `LDATA-011`, `LDATA-022`, `LDATA-031`, `LDATA-050` |
| Canada | PIPEDA; Quebec Law 25 | `LDATA-024`, `LDATA-050` |
| India | Digital Personal Data Protection Act 2023 (under-18 rules) | `LDATA-024` (Tier A only) |
| China | Personal Information Protection Law | `LDATA-024` (Tier A only) |

## 10. Open questions

1. Is Tier B, as specified, anonymous data outside the GDPR (Recital 26) in practice, or does it need a stated lawful basis anyway? The specification assumes a stated basis of legitimate interests as a fallback.
2. Which benchmark sources and milestones come first? A benchmark-collection task is pending.
3. Which on-device syllable recognizer meets `LDATA-001` on both macOS and Windows?
4. What minimum group size does each published total need? Twenty is a placeholder.
5. When should Tier B open to learners aged 13 to 17, and under which state laws?
