// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

(
var output = thisProcess.argv.at(0);
if(output.isNil, { "missing output WAV path".postln; 2.exit; });
s.options.sampleRate = 48000;
s.waitForBoot({
    SynthDef(\melo_voice, {
        |frequency_hz = 440, strength = 0.5, arousal = 0, blue_axis = 0,
        motion_vibrato_intensity = 0, tremolo_intensity = 0|
        var vibratoCents = SinOsc.kr(5) * motion_vibrato_intensity * 25;
        var pitchRatio = 2 ** ((blue_axis + vibratoCents) / 1200);
        var tremolo = 1 - (tremolo_intensity * 0.5)
            + (SinOsc.kr(6) * tremolo_intensity * 0.5);
        var arousalGain = arousal.linlin(-1, 1, 0.6, 1.0);
        var signal = SinOsc.ar(frequency_hz * pitchRatio)
            * strength * 0.2 * arousalGain * tremolo;
        Out.ar(0, signal ! 2);
    }).add;
    s.sync;
    s.record(output, bus: 0, numChannels: 2);
    s.sync;
    "MELO_SUPERCOLLIDER_READY".postln;
    8.0.wait;
    s.stopRecording;
    0.2.wait;
    s.quit;
    0.exit;
});
)
