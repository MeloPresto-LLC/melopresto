<!--
SPDX-FileCopyrightText: 2026 Jim Plamondon
SPDX-License-Identifier: Apache-2.0
-->

# AAP measuring tool

This folder holds a measuring tool for AAP (Audio Plugins For Android, `https://github.com/atsushieno/aap-core`, MIT licence), in which each synthesizer is its own installed Android app that a host app calls across processes. The tool answers three questions about an installed AAP synthesizer by measurement: is it ready to be hosted, which pitch carriers does it follow, and how long does a note take to reach the host as sound. It is a test tool and no product reads it.

## What is here

- `host/` is a small Android app, the measuring host. It is written in Java so that it builds with the Android Gradle plug-in already in the local cache. It replays a plan of UMP (Universal MIDI Packet, the MIDI 2.0 message format that AAP uses for every event) words into one plug-in through the AAP host library and records the plug-in's own output buffers. It decides nothing about pitch.
- `aap_ump.py` writes UMP words for MIDI 1.0 messages, MPE (MIDI Polyphonic Expression: one note per MIDI channel with its own pitch bend) and MIDI 2.0 per-note pitch.
- `aap_plan.py` writes the plans: readiness, pitch carriers and timing.
- `aap_analyze.py` reads the recordings: sounding pitch in cents, first sounding sample, release level, timing statistics.
- `run_measure.py` installs the apps on an emulator, sends a plan, pulls the recordings and writes `summary.json`. It refuses any device whose serial does not start with `emulator-`.
- `aap_claims.py` checks `part1-claims.json`, the facts stated for each measured build, against `results/part1-summary.json`, the compact record of what was measured. `results/README.md` says what that record holds.
- `../probe/probe_to_facts.py` makes one receiver profile per measured build from `part1-claims.json` (in `sdk/realtime-export/profiles/`, with the route `aap`) and writes `results/part1-facts.json`, the facts with what was observed. Change the claims and run that script, never the profiles.
- `run_part2_e2e.py` is the end-to-end check of the shared code. It reads each build's identity on the emulator, asks the session crate's example program `aap_ump_words` what it selects for that build and which UMP words it sends for a note set, hands exactly those words to the plug-in app through the measuring host, and reads the sounding pitch from the recording. It forms no MIDI message of its own. Its compact result is `results/part2-e2e.json`.
- `run_part3_jammer.py` is the check of MeloPresto Jammer itself. It works the app through its screen with scripted touches: it chooses a synthesizer on the menu, opens Free Play and holds note-buttons in a tuning away from 12-edo (the tuning that divides the octave into 12 equal steps), then reads the words the app handed the plug-in and the plug-in's audio, which a debug build of MeloPresto Jammer records on request. The pitch it expects of a note-button is computed from the lattice definition alone. It also runs the lifecycle cases: the plug-in app stopped or removed while a note-button is held (MeloPresto Jammer then goes to MeloPresto Singer and says so), the app in the background and back, a synthesizer that takes over while a touch is held, the MIDI destination chooser, and the process of MeloPresto Jammer's own synthesizers (`:synth`, in which MeloPresto Singer and MeloPresto Synth run) stopped from outside (one start by itself, then the state in which no synthesizer can sound, with its one notice and "Retry"). The case `lesson-click` asks for an ordinary and an accented lesson click through the debug bridge, with MeloPresto Singer playing and with no synthesizer able to sound, and finds each in the output stream at the length, pitch and level `engine/src/lesson_click.rs` states, with no note taken and no word handed to the synthesizer. MeloPresto Jammer makes no synthesizer's sound itself, so every pitch it is checked on is a hosted synthesizer's; `--apps melopresto_singer_as_started` checks the synthesizer the app starts with nothing stored, with no row of the menu touched. Its compact result is `results/part3-jammer.json`.
- `run_phone_latency.py` and `phone_latency.py` measure, on a phone, the time from a note event to the presentation of its first frame for a hosted synthesizer, from the debug tap of MeloPresto Jammer's output stream and the debug recorder of the plug-in's blocks. Each case's path measure at the 95th percentile is judged against the absolute bound `PATH_BOUND` in `phone_latency.py`, which states where its figure was recorded and the one device it holds for; on any other device the times are reported and not judged. `results/README.md` says how the bound was fixed.
- `test_android_aap.py` holds the tests. The expected UMP words are written out by hand from the MIDI specifications, and the analysis is tested on synthetic recordings with a known onset and pitch.

## Third-party files

The AAP host library and the plug-in apps are third-party files. They are never committed and never changed. Keep them outside the repository and pass their paths as arguments. The operator must specify each third-party file explicitly before it is fetched or run.

## Build and run

The host builds with the Gradle wrapper of MeloPresto Jammer. Build offline only:

```sh
export JAVA_HOME="/Applications/Dev/Android Studio.app/Contents/jbr/Contents/Home" ANDROID_HOME="$HOME/Library/Android/sdk"
sdk/examples/melopresto-jammer-kotlin/gradlew -p sdk/conformance/realtime-export/android-aap/host --offline \
  -PaapCoreAar=<path to androidaudioplugin-release.aar> assembleDebug
```

Then, with one Android emulator running:

```sh
python run_measure.py install --host-apk host/app/build/outputs/apk/debug/app-debug.apk --plugin-apk <plug-in app> ...
python run_measure.py ready  --package <plug-in package> --out <evidence folder>
python run_measure.py pitch  --package <plug-in package> --out <evidence folder>
python run_measure.py timing --package <plug-in package> --out <evidence folder> --long-seconds 600
python run_measure.py presets --package <plug-in package> --out <evidence folder>
python run_measure.py pitch  --package <plug-in package> --out <evidence folder> --preset-index <number>
python run_measure.py collect --runs <folder that holds one evidence folder per app> --out results/part1-summary.json
python aap_claims.py
python ../probe/probe_to_facts.py
python run_part2_e2e.py --out <evidence folder>
python ../probe/probe_to_facts.py --check
python run_part3_jammer.py pitch --out <evidence folder>
python run_part3_jammer.py pitch --out <evidence folder> --apps melopresto_singer_as_started
python run_part3_jammer.py lifecycle --out <evidence folder> --ob-xf-apk <the installed OB-Xf port's own file>
python run_part3_jammer.py lifecycle --out <evidence folder> --cases synth-process-killed
python run_part3_jammer.py lifecycle --out <evidence folder> --cases lesson-click
python run_part3_jammer.py summarize --out <evidence folder> --record results/part3-jammer.json
```

`run_part2_e2e.py` runs `cargo run --offline -p melo-realtime-session --example aap_ump_words` from `Libraries/melo`, so it needs the Rust workspace as well as the emulator. `probe_to_facts.py --check` fails while `results/part2-e2e.json` is missing or holds a build that did not pass.

`run_part3_jammer.py` needs a debug build of MeloPresto Jammer installed on the emulator (`sdk/examples/melopresto-jammer-kotlin`, `assembleDebug`, then `adb install`). Its removal case uninstalls the OB-Xf port while a note-button is held and installs the same file again afterwards.

Run the tests with `python -m pytest sdk/conformance/realtime-export/android-aap -q`.

## What each plan measures

- Readiness: the host library lists the plug-in, binds to its service, makes an instance, prepares, activates and processes it; one note sounds and is released; the plug-in app is stopped from outside while a note is held; a new connection is made and the note is played again.
- Pitch carriers: for each carrier, a plain key, a key with an offset of 31 cents, two notes on one key with offsets of −31 and +50 cents, and a held note that moves by 40 cents after one second, each at three octaves. The sounding pitch is read from the recording by spectral peak, with no knowledge of what was sent. A carrier counts as followed only when every note sounds within 1 cent of the intended pitch. The summary also gives each reading against the case's own plain note on the same key, because a patch may sit a fraction of a cent or more away from a key's standard pitch by itself.
- End to end: the same note set as the pitch-carrier plan, asked of the shared code as key numbers and offsets in cents. A build whose selected route carries each note's pitch passes when every note of every set sounds within 1 cent of what was asked, in each of three runs, each in a new plug-in instance. A build that is sent key numbers alone passes when nothing but Note On and Note Off words were sent and the plain key sounds within 50 cents of its standard pitch, which is to say as that key and not as a neighbouring one. A packet the shared code marks to follow its Note On is placed after that Note On in the same event buffer, the order the pitch-carrier plan used for a bend after the Note On.
- Timing: the time from the host submitting a note to the host holding the block that contains the note's first sounding sample, for 50 isolated notes, three runs of 200 onsets at eight a second after a warm-up, and one long run. The summary also gives how long each process call took and how many calls took longer than one block.

## Limits

- The recordings are the plug-in's output buffers as the host receives them. Nothing is played through an audio device, so the numbers do not include an audio output path.
- The timing is a software path on an emulator. It is not a phone's touch-to-sound time and it does not replace a measurement on a phone.
- The host calls the plug-in from an ordinary thread at raised priority, not from an audio device's callback thread.
- Each synthesizer is measured with the sound it loads by itself. A different patch may behave differently.
