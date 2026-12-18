<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# Chord naming: measured bass-degree revision

These measurements use the same current corpus rows before and after the bass-degree change. They supersede the older compression report for current vocabulary counts; earlier research results remain in Git history. Sounding members, exact bass classes, and supplied analytical facts are unchanged.

| Measure | Before | After |
| --- | ---: | ---: |
| named tokens | 281,550 | 281,550 |
| distinct full names | 2,444 | 2,440 |
| total name characters | 1,471,383 | 1,383,110 |
| mean name characters | 5.226010 | 4.912484 |

## Current compression measures

| Stratum | Works | Named tokens | Identities | Full names | Vocabulary ratio |
| --- | ---: | ---: | ---: | ---: | ---: |
| common practice published | 1,283 | 240,030 | 1,407 | 2,386 | 4.2637 |
| jazz inferred shape tier | 150 | 4,117 | 96 | 96 | 1.0312 |
| popular published mode inferred | 200 | 37,403 | 123 | 182 | 1.6504 |
| primary published pooled | 1,483 | 277,433 | 1,438 | 2,425 | 4.2288 |

Jazz remains the inferred-shape tier and is excluded from the primary published pool. The JSON companion contains the seeded 10,000-work-bootstrap intervals and rarefaction measurements. The older paired mode-sensitivity study was not rerun for this notation change; its prior result remains historical evidence.

## Reproduction

Generate `compression-metrics.json` with `tools.tims_to_melo.compression_metrics`, using the current canonical authority and original timed Rock analyses. Generate this report and the notation statistics with `tools/report_chord_bass_metrics.py --before <frozen-chord-tokens> --after <new-chord-tokens> --compression <metrics-json> --report <report-md> --statistics <stats-json>`. Execution receipts retain the exact inputs and commands. No restricted token data is included in this aggregate report.
