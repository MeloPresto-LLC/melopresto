<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: Apache-2.0 -->

# The Chord Disposition Pipeline: Getting the Order of the Naming Rules Right

**Date:** 2026-08-07. **Workstream:** `TiMS_to_JiMS`. **project instruction:** build the chord disposition tool. The tool is launched by, and runs inside, an artificial intelligence that can supply judgement on particular sub-tasks, so the tool's job is not to make musical judgements. Its job is to get the logical flow of control right, so that the naming rules fire in the correct and proper order, each gathering the evidence it needs and storing what it learns where later rules can use it.

## What this is, and what it is not

A disposition is the outcome the project assigns to one unnamed chord: a name, a refusal with its reason, a park behind a pending project decision, or a halt pending a judgement the tool cannot make for itself. Until now those outcomes were reached by hand, one comprehensive pass at a time, and the reasoning order lived in prose reports rather than in code. Twice that cost the project real work. On 2026-08-06 a comparison that should have been made over note classes was made over pitch classes instead, and five chords were refused that in fact had a determinate surface. Separately, sixteen chords sat unnamed because engraving inspections and literature findings had been gathered into report files that the conversion pipeline cannot see, while the pipeline can see only adjudication records.

The tool is `tools/tims_to_jims/dispose.py`. It is an explicit, ordered pipeline of named stages over one chord at a time. Each stage is a small pure function that receives the chord's accumulated evidence record and returns it enriched, plus a disposition when that stage can settle the chord. The order is the deliverable: it is stated in the module's own documentation, it is the literal order of the `PIPELINE` tuple in the code, and it is under test in `tools/tests/test_tims_to_jims_dispose.py`.

The tool is not a second naming authority. It never builds a JiMS chord name itself. Where a name is needed it calls the existing converter — `tools/tims_to_jims/dcml.py` for the chord as interpreted, `recentered_interpretation` and `documented_nonfunctional_result` in `tools/tims_to_jims/convert_dcml.py` for the re-centred and documented-unknown routes — through named seams on its context object. What the tool owns is the order in which those authorities are consulted, the evidence each of them needs, and the honest statement of what happened.

## The stage order, and the ruling that justifies each stage

### 1. `gather_staff_facts`

What the score sounds inside the chord's annotated span and just beside it, the data-chain audit's verdict on the chord, and whether the sounding set yields a determinate vertical at all.

The ruling behind it is the staff-first principle of the residue walk of 2026-08-06 (`residue-walk.md`): a name is a claim about notes, so nothing downstream may proceed on an undetermined surface. The verdict vocabulary — verified exact, enharmonic divergence, member outside span, expansion contradicts score — is the data-chain audit's (`data-chain-audit.md`), and this stage carries it forward rather than recomputing it.

### 2. `compare_expansion_to_staff`

Compare the label's machine expansion — the note classes a Roman-numeral label mechanically expands to — against those staff facts. This is where a corrupt expansion is caught, before it can poison everything after it.

The ruling behind it is the re-examination of 2026-08-06 (`residue-walk.md`, section "The re-examination of 2026-08-06"; `data-chain-audit.md`, ninth resolution wave). A note class is a position on the stack of fifths, so it has exactly two chromatic-semitone neighbours — a chromatic semitone is the augmented unison, written A1 — at seven chain positions above and below it, and no others. Two classes seven positions apart are chromatic-semitone neighbours; two classes five positions apart are diatonic-semitone neighbours, that is a minor second apart; two classes twelve positions apart are the same pitch class respelled. A pitch-class test cannot tell these three relations apart, and that conflation is precisely what produced the five wrong refusals. The comparison is implemented once, here, in `note_class_counterpart`, and every later stage uses its result rather than repeating the comparison.

### 3. `detect_unencoded_evidence`

Detect the state in which evidence exists in the project's files but no adjudication record carries it, and surface it as an actionable finding rather than as a silence.

The ruling behind it is the project instruction of 2026-08-07. Engraving inspections and literature findings live in report files under the working directory and in the committed reports, while the conversion pipeline sees only the identifier-first adjudication records in `research/tims_to_jims/adjudications.json`. Sixteen chords sat unnamed for that reason alone. The stage scans a supplied set of report directories for lines that name the chord's piece and its printed measure number, checks whether any adjudication record of a literature or engraving source kind already stands at the chord's own location, and distinguishes three states: the evidence is already encoded; the evidence was never gathered, so the chord's silence is unexamined rather than verified; or the evidence was gathered and never encoded, which is a finding and not an absence.

### 4. `apply_surface_repairs`

Establish the chord's membership, recording which authority supplied each member.

The precedence is the one the corpus already uses. An adopted `score_surface` adjudication comes first and replaces the label arithmetic outright. Failing that, the surface is rebuilt member by member from the staff: keep the member's own spelling where it sounds in the annotated span; substitute the unique spelling of its pitch class where it sounds enharmonically; keep its own spelling, or the unique respelling of its own pitch class, where it sounds only within one quarterbeat beside the span, which is the alignment admission of project decision 2a of 2026-08-05; and substitute the unique chromatic-semitone neighbour class where its own class is absent from the span, which is the Medtner substitution of project decision 1a of the same day.

One repair was added on 2026-08-07 by the Schulhoff pass (`schulhoff-pass.md`), and it is a small one. Two of a label's expanded members can land on one note class, which happens when the label spells one sounding note twice — two classes twelve stack-of-fifths positions apart are one pitch class respelled — while the staff writes that pitch once. A surface is a set of note classes and cannot hold the class twice. Where every member that landed on the shared class got there by a pitch-preserving repair, the two labelled members are one sounding note, nothing sounding is asserted absent and nothing unwritten is asserted present, so the surface is the set of distinct classes; where any of them got there by the chromatic-semitone neighbour substitution, which replaces a member with a different pitch, the surface is refused rather than silently merging two different pitches. Both halves are locked by tests, and the rule fires on exactly one chord in the corpus.

One boundary between those last two repairs is worth stating explicitly, because getting it wrong invents notes. The alignment admission admits a member's own class from beside the span; the Medtner substitution replaces a member's class with a different class sounding in the span. The two never compose on a single member: the neighbour substitution reads the annotated span and nothing else. Without that restriction the pipeline named six Grieg chords that the residue walk had refused, on a surface no rule in this project authorises. The restriction is locked by a test.

### 5. `attempt_functional_naming`

Try the functional namings in order: the chord as it stands, then re-centred on an established tonicization, then a re-notated reading.

The ruling behind the ordering of the three routes is the order `convert_dcml.convert` already applies them in. The ruling behind the stage's position in the pipeline is canonical rule 17 itself, which makes the documented-unknown name a last resort that never competes with an available functional name. A functional name, where available, always outranks the documented-unknown name, and that is tested directly: a chord which satisfies both the functional route and every rule-17 gate must receive the functional name, and the documented-unknown stage must not even run.

### 6. `attempt_documented_unknown_name`

Only when no functional name is available, test the documented-unknown `?@` name against its own gates.

The gates are rule 17's own. The surface must be determinate. The bass must be known and must be one of the established members, because the note list is headed by the sounding bass. Every member must lie inside the 35-class chord-naming note field from Fu at chain position minus seventeen to Tw at plus seventeen, adopted by project ruling of 2026-08-05. And the looking must be recorded at the chord's own location: at least one published expert stating a reason for not applying a functional name, or documented expert silence after a diligent recorded search. Per the project ruling of 2026-08-07, a diligent recorded search that found silence warrants the name exactly as published testimony does, because the primary meaning of the name is the analyst's own documented inability to assign a function.

### 7. `emit_honest_disposition`

If nothing has settled the chord, emit a disposition that names the failing condition.

The ruling behind it is the project instruction of 2026-08-07: never a bare refusal. The seven conditions are `surface_undetermined`, `evidence_never_gathered`, `evidence_gathered_but_unencoded`, `no_functional_name_and_no_recorded_search`, `off_field_member`, `unknown_bass`, and `pending_owner_design_decision`. Earlier stages record blocking conditions as they meet them, and this stage reports the most informative one, with the detail that produced it, so a later session inherits the finding instead of re-deriving it.

## One precedence the pipeline adds: a standing owner park outranks a machine-derived name

project ruling 13b of 2026-08-06 established that adjudication outranks inference: an owner-adopted documented-nonfunctional adjudication overrides a machine-derived functional name. The disposition pipeline applies the same principle to a park. Where a recorded `owner_decision` adjudication at the chord's location says in so many words that the chord is parked, referred to the owner, or pending an project decision, the naming stages record the name they would have given and defer rather than settling the chord behind the project's back. The candidate name travels on the evidence record under `naming.would_name`, so the owner can see it when the pending decision is taken. This produced one live finding in the dry run, reported below.

## The artificial-intelligence seam

Some sub-tasks need judgement the tool cannot supply: reading an engraving, judging whether a published passage actually speaks to this chord, deciding whether two readings genuinely conflict. The pipeline does not fake them and does not guess them. A stage that needs judgement emits a structured judgement request, and the pipeline then either consults a supplied answer file or halts that chord with the request attached.

A judgement request is a JSON object with six load-bearing parts: a `request_id`, which is a stable digest of the chord's location, the stage, and the question, so that an answer given once is reused on every later run; the `question` itself, in plain English; the `question_kind`, drawn from a small fixed set; the `artefact` to consult, named specifically, down to the file and line where a report mentions the chord; the `implications`, which say what each possible answer would mean for the disposition; and `evidence_so_far`, a copy of everything the earlier stages established about this chord, so that whoever answers is not working blind.

Here is a real request from the dry run described below, abridged only in the excerpt text.

```json
{
  "request_id": "jr:073dcddaac47a5e0",
  "source_location": "ABC/harmonies/n07op59-1_01.harmonies.tsv:mc=163;mn=163;onset=1/2",
  "stage": "detect_unencoded_evidence",
  "question_kind": "passage_speaks_to_chord",
  "question": "Report files mention this chord's piece and measure, but no adjudication record at this location carries what they found. Read the named artefacts: do they actually state a finding about THIS chord — an engraving reading of its notes, or a published passage or recorded silence about its harmony?",
  "artefact": {
    "mentions": [
      {
        "artefact": "…/Temp/residue-walk/evidence/group-D-beethoven-bach-chopin.md",
        "line": 7,
        "excerpt": "- n07op59-1_01 m. 163, `bvii6`. No engraving. Literature SILENT at chord level with a SPLIT among region-level readings…"
      }
    ]
  },
  "implications": {
    "yes": "the finding is real and unencoded; the chord's failing condition becomes evidence gathered but unencoded, and an adjudication record of the appropriate source kind should be authored so the conversion pipeline can see it",
    "no": "the mentions do not speak to this chord; the chord's failing condition stays evidence never gathered"
  }
}
```

Three kinds of question exist today. `passage_speaks_to_chord` is raised by stage 3 when report files mention the chord's piece and measure and no record carries what they found. `readings_genuinely_conflict` is raised by stage 4 when both chromatic-semitone neighbours of an expanded member sound, so that the staff offers two candidate surfaces which are different chords, and the question is whether the printed page selects one of them. `search_was_diligent_and_recorded` is reserved for the rule-17 evidence gate.

Answers are storable and re-loadable, which is the "storing it for later rules' use" the instruction asked for. `--requests-out` writes every pending request into a file that already contains an empty `answers` object; a reader fills that object in, keyed by `request_id`; `--judgement-answers` reads it back on the next run. An answer that is consulted is copied onto the chord's evidence record under `judgement_answers`, so every later stage in the same run can see it too, and so the record of a run states not only what was decided but what judgement it rested on.

## The accumulated evidence record

Every stage's findings persist on one JSON record per chord, and the record is written out by `--records-out`, so a run is fully auditable. The record carries the chord's identity and label; the staff facts; the per-member expansion comparison, with each member's status, its resolved staff counterpart, and its two chromatic-semitone neighbours spelled out; the unencoded-evidence finding and the artefacts behind it; the established surface with a membership authority per member; every naming attempt with its route and its reason for failing; the rule-17 gates and their values; the ordered list of blocking conditions with the stage that raised each; every judgement request raised and every judgement answer consulted; and finally the disposition, with the adjudication records that disposition would warrant if the run were an emitting run rather than a dry run.

## How to run it

The stage order can be printed without touching any data, which is the quickest way to see what the tool believes it is doing.

```sh
python3 -m tools.tims_to_jims.dispose --explain-order
```

A dry run over the whole residue reports dispositions and writes no adjudication records. Dry run is the default; `--emit` is the only way to write, and it refuses to run without an `--adjudications` file to write into.

```sh
python3 -m tools.tims_to_jims.dispose \
  --source-root /path/to/distant_listening_corpus \
  --chain-detail /path/to/data-chain-audit/detail.json \
  --adjudications research/tims_to_jims/adjudications.json \
  --evidence-scan research/tims_to_jims/reports \
  --evidence-scan /path/to/Temp \
  --records-out /path/to/records.json \
  --requests-out /path/to/requests.json \
  --summary /path/to/summary.json
```

`--chord` restricts the run to chords whose token identifier or source location contains a given text, and may be repeated, so a single chord can be walked in isolation. `--on-judgement continue` surveys the whole residue without halting on unanswered questions, at the cost of reasoning past a question that has not been answered; the default `halt` is the honest setting.

## The dry run over the current residue

The run below used the residue population as the data-chain audit reported it on 2026-08-07, pinned to a snapshot because the audit's detail file is regenerated live; the snapshot has SHA-256 digest `131deace811e0a15b351c1249e1d90371294247356dd5780f2720259cc3074f1` and holds 36 chords. Both the committed reports directory and the working directory were scanned for unencoded evidence. No answer file was supplied, so every judgement request went unanswered and its chord halted.

| Outcome | Chords |
|---|---:|
| Named | 7 |
| Refused with a named failing condition | 18 |
| Halted with a judgement request attached | 11 |

| Failing condition | Chords |
|---|---:|
| Surface undetermined | 11 |
| Pending owner design decision | 4 |
| Evidence never gathered | 3 |

Twenty-five of the 36 chords carry a corrupt expansion by the note-class comparison, which agrees exactly with the data-chain audit's own count of 25 chords whose chain verdict is that the expansion contradicts the score. Eleven chords reached an established surface. The seven names would warrant seven `score_surface` adjudication records between them; in a dry run none was written, and the repository's `adjudications.json` is byte-for-byte unchanged.

Three things in that table are worth stating plainly.

All seven names fall on chords in the Schulhoff *Suite dansante en jazz*, which the owner excused from all further consideration until 2027-01-01. The tool has no notion of that excusal and reported them like any other chord. On the population the project is actually working, the pipeline names nothing new, which is the right first result: the residue that survives is genuinely hard, and a tool that had produced a flurry of new names on its first pass would be suspect rather than reassuring.

Later the same day the owner narrowed the excusal to what it had always rested on — the printed page, which cannot lawfully be read from this jurisdiction until 2027-01-01 — and instructed that these chords be named from the corpus note tables, which the project lawfully holds. The Schulhoff pass (`schulhoff-pass.md`) re-ran the pipeline over the regenerated audit and treated these seven as a hypothesis rather than a result. All seven were confirmed, an eighth was added by the pitch-preserving duplicate collapse described above, and four more were added once the documented silence the project had already established was encoded at each chord's own location, which is precisely the unencoded-evidence failure mode stage 3 exists to catch. Twelve of the thirteen now carry names and one is held until the engraving can be read.

The eleven refusals for an undetermined surface reproduce the residue walk's own dispositions where the two overlap: the six Grieg Op. 47 No. 7 chords, the three Medtner Op. 26 No. 3 chords at m. 48, and Medtner Op. 34 No. 2 m. 24 all refuse for want of an established surface, exactly as the walk and its re-examination concluded. That agreement is the strongest evidence available that the order encoded here is the order the project has actually been using.

Eleven chords hold evidence in project report files that no adjudication record carries. That is the failure mode the owner named, now detected mechanically rather than by memory. The artefacts are specific: a residue-walk evidence brief for the Beethoven Op. 59 No. 1 and Medtner chords, the mirror audit's report for two more, the committed weak-tiers audit, the trail-fleet report, and the cusp calibration. Each chord's request names the file and the line.

## Honest anomalies and limits

Chopin, Mazurka Op. 56 No. 3, m. 186 is the one live finding. With its engraving-confirmed surface adopted, the pipeline would name it `?@DoMeFiLa` under rule 17, but a recorded project decision parks the chord, so the pipeline deferred and reported the candidate name instead of taking the decision. The park's own reason was that the block had become a missing shape mapping for a published function, and that the literature is split; the rule-17 route is a different route from the shape mapping the park was waiting on, so this is new information for that pending decision rather than a contradiction of it. It is reported here and changed nowhere.

The residue population moved underneath this session. The data-chain audit's detail file was regenerated at 11:12 on 2026-08-07 while this work was in progress, dropping from 37 chords to 36; the chord that left was Beethoven Op. 18 No. 6 fourth movement m. 24, the sole verified-exact chain in the residue. The run above is pinned to the later snapshot and its digest is recorded so the numbers can be reproduced, but a reader should know that this population is live.

The artefact scan is mechanical and nothing more. It establishes that a report file names a chord's piece and its printed measure on one line; it never establishes that the file says anything about the chord. That is exactly why the finding is paired with a judgement request rather than acted on. The scan reads Markdown files only, skips files above four megabytes, skips lines that begin with a brace or bracket because those are machine transcript payloads rather than prose a reader could consult, and carries at most five mentioning lines per chord.

The tool does not know which chords the owner has excused from consideration, and it does not know how to weigh a split literature. Both remain owner and judgement territory by design.

The record emitter had a defect, found and fixed on 2026-08-07 by the Schulhoff pass. It wrote the adjudications file back with every key sorted, so appending eight records reordered the keys of all six hundred and fifty-four standing records and produced a thirteen-thousand-line difference in which the eight new records were invisible. It now writes the file back with its keys in the order they were read, so records already in the file come out exactly as they went in and the difference a reader must review is the records the run added and nothing else. The fix is held by a red-first test.

## Reproduction

The module is `tools/tims_to_jims/dispose.py`. Its test oracle is `tools/tests/test_tims_to_jims_dispose.py`, forty-seven tests written red first, covering the stage order itself, the note-class comparison including a regression lock on the pitch-class defect of 2026-08-06, each stage's own behaviour, the judgement-request round trip through an answer file, the records a disposition warrants, and the command-line interface end to end over a synthetic one-chord corpus. Run them with `python3 -m pytest tools/tests/test_tims_to_jims_dispose.py -q`, and the whole Python suite with `python3 -m pytest tools/tests -q`.
