<!-- SPDX-FileCopyrightText: 2026 Jim Plamondon -->
<!-- SPDX-License-Identifier: CC-BY-4.0 -->
# Audio transcription candidates

Layer 1 now provides two thin adapters. The adapters call original free and open-source software (FOSS), preserve raw predictions and retain failures. Neither adapter declares recovered notation correct. The downstream MIDI (Musical Instrument Digital Interface) normalization and complete symbolic-analysis routes already exist; a failed audio prediction does not enter the final writer as an accepted score.

| Adapter | Inputs | Outputs | Upstream reuse and modifications | Measured limits |
|---|---|---|---|---|
| `audio_source.transcribe_basic_pitch` | Audio file; isolated runtime; optional frozen parameters | Original audio, raw note/onset/contour arrays, note events with pitch bends, MIDI, logs, execution and worker receipts | Unchanged Basic Pitch 0.4.0 with ONNX Runtime 1.23.2, an Open Neural Network Exchange model executor; select the upstream ONNX model explicitly. Install the original wheel without automatic dependency resolution after installing the pinned ONNX dependencies. No model/source fork. | Pitched-note predictions lack verified source instruments, voice allocation, percussion classes and meter. Encoding tempo 120 does not mean estimated musical tempo. |
| `omnizart_source.transcribe_drums` | Audio; isolated Python 3.10 executable; pinned Omnizart checkout; drum checkpoint | Original audio, beat candidates, constant-Q spectral patches, 13-class predictions, three-family drum MIDI, logs, execution and worker receipts | Unchanged Omnizart 0.6.3 at `bcd8cb44d4da66ce87df10b6abee5c35a8cc2886`, unchanged madmom 0.16.1 and original drum checkpoint. Import upstream Omnizart initialization at module scope so spawned madmom workers receive upstream's Python/NumPy aliases. No source/model fork. | Upstream MIDI inference emits bass drum 35, snare 38 and hi-hat 42, fixed 50-millisecond durations and velocity 100. Beat candidates do not establish a time signature. |
| `audio_evaluation.compare_notes` | Independent reference and predicted note events; frozen onset/release tolerances | One-to-one matches, missing/extra events, precision, recall and separate release accuracy | Unchanged SciPy optimal assignment with exact pitch/percussion matching. MeloPresto supplies the small evidence adapter because corpus references and downstream coverage requirements differ. | Note-event accuracy does not establish instrumentation, voice, meter, notation, harmonic or expressive accuracy. The comparison maximizes valid pitch/onset matches, then valid releases, then minimizes onset error; simultaneous unisons cannot fail solely because prediction order differs. The comparison never deletes false predictions or repairs timing. |

The wrappers avoid a transcription fork: upstream updates remain replaceable, upstream parameters and raw predictions remain inspectable, and MeloPresto owns only execution, evidence and coverage checks. Runtime installation complexity and measured transcription errors remain costs. A dedicated transcription model would require training data, training/evaluation work and maintenance; the finite results do not yet establish a material payoff for a replacement model.

## Installation and invocation

Use the project virtual environment for the adapters. Install `basic-pitch-onnx-requirements.txt` into a separate target directory, then install the original `basic-pitch==0.4.0` wheel into the same target with `--no-deps`. The adapter validates pinned distributions and hashes the runtime, model and worker. Run `python -m tools.musicxml_to_melo.audio_source --source AUDIO --output NEW_DIRECTORY --runtime TARGET`. Optional `--parameters JSON` overrides must contain known finite values.

For Omnizart, use a separate Python 3.10 environment. The tested runtime uses NumPy 1.26.4, SciPy 1.14.1, TensorFlow 2.15.1, tf-keras 2.15.1, librosa 0.10.2.post1, numba 0.61.2, pretty_midi 0.2.11, mir_eval 0.8.2, Pillow 11.3.0, Cython 0.29.37 and madmom 0.16.1. Build the unchanged madmom source with `--no-build-isolation --no-deps` after installing the build requirements. Avoid Omnizart's setup script: the setup script performs additional installations. Supply the original checkout through the adapter's `--project` argument. The tested complete dependency list remains in the dated execution evidence as `omnizart-runtime-freeze.txt`.

The drum model uses the original `drum_keras` configuration, saved model, variable index and [official checkpoint release](https://github.com/Music-and-Culture-Technology-Lab/omnizart/releases/tag/checkpoints-20211001). The downloaded variable data has SHA-256 (Secure Hash Algorithm, 256-bit) `9e5105215ec8bdee5ebba57c2eef8655a310de99da9f3169b3f857e2185ab464`. Run `python -m tools.musicxml_to_melo.omnizart_source --source AUDIO --output NEW_DIRECTORY --python ISOLATED_PYTHON --project OMNIZART_CHECKOUT --model DRUM_MODEL_DIRECTORY`. The adapter hashes source, model, runtime and worker before and after execution. A ten-minute limit terminates the complete worker process group, including nested beat-estimation workers.

## Frozen finite trial — 17 September 2026

The reference generator created three five-second audio files from explicit source note events before transcription. FluidSynth 2.6.0 rendered the original Score soundfont at 44,100 samples per second. The references contain an eight-note flute phrase, a 20-note polyphonic piano passage and the same piano passage with 24 drum attacks. The recorded soundfont, library and generator hashes bind the audio to the event reference. The trial measures synthetic soundfont examples; the trial makes no claim about commercial recordings or unseen training timbres.

The frozen criteria require exact pitches and percussion classes, onset error at most 80 milliseconds, release error at most 150 milliseconds, onset precision/recall at least 95%, and all reference attacks for complete notation. Instrument and voice identity require separate evidence. Codex recorded a separate bass-drum-family comparison before Omnizart inference; the family comparison never replaces exact instrument identity.

| Trial | Reference events | Predicted events | Exact pitch/class and onset matches | Result |
|---|---:|---:|---:|---|
| Basic Pitch flute | 8 | 10 | 8 | Two extra notes; maximum matched release error 258 milliseconds. |
| Basic Pitch piano | 20 | 23 | 20 | Three extra notes; maximum matched release error 328 milliseconds. |
| Basic Pitch mixed passage, pitched notes only | 20 | 37 | 20 | Seventeen extra pitched notes; maximum matched release error 427 milliseconds; no classified percussion. |
| Omnizart mixed passage, exact drum class | 24 | 26 | 19 | Four bass-drum class substitutions, one missing hi-hat and three extra events. |
| Omnizart mixed passage, declared bass-family grouping | 24 | 26 | 23 | One missing hi-hat and three extra events; precision 88.46%, recall 95.83%. |

Basic Pitch inference took 4.84, 0.76 and 0.83 seconds respectively, with peak resident memory about 356, 249 and 246 MB (megabytes). The initial successful Omnizart component run took 9.57 seconds with parent-process peak resident memory about 1.24 GB (gigabytes); the memory measurement excludes child-process peaks. All runs used the local ARM64 Mac CPU (central processing unit). The reusable adapter rerun retains separate execution measurements.

No audio specimen meets the frozen complete-notation criteria. Raw MIDI and all intermediate arrays remain available for analysis and future improvements. Missing instrument/voice/meter recovery and incorrect note predictions prevent a complete audio-to-Melo claim; the failures do not alter the completed notation/corpus routes.

Evidence root: `~/Developer/MeloPresto/Plans/Results_Source_Melo_Toolchain_20260916_Codex/`. References: `audio-references/reference.json`; Basic Pitch comparison: `audio-pilots/basic-pitch/evaluation-v3.json`; original Omnizart comparison: `audio-pilots/omnizart-drums-v3/evaluation.json`; reusable Omnizart output: `audio-pilots/omnizart-adapter/`. Original failed dependency/worker trials remain diagnostic records.

Upstream authorities: [Basic Pitch](https://github.com/spotify/basic-pitch), [Omnizart](https://github.com/Music-and-Culture-Technology-Lab/omnizart), and the pinned checkout's `drum/labels.py`, `drum/inference.py`, `feature/wrapper_func.py` and package initializer. Preserve upstream license notices with distributed code and model artifacts.
