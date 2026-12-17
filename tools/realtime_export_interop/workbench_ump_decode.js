// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

"use strict";

const fs = require("fs");
const translations = require(process.argv[2]);
const corpus = JSON.parse(fs.readFileSync(process.argv[3], "utf8"));

function words(packet) {
    const bytes = Buffer.from(packet, "hex");
    if (bytes.length % 4 !== 0) throw new Error("packet is not a whole number of UMP words");
    const result = [];
    for (let offset = 0; offset < bytes.length; offset += 4) result.push(bytes.readUInt32BE(offset));
    return result;
}

for (const vector of corpus.vectors.filter((item) => item.protocol === "MIDI 2.0")) {
    const callbacks = [];
    for (const packet of vector.packets_hex) {
        translations.processUMP(words(packet), vector.id, (type, group, data, errors = [], warnings = []) => {
            callbacks.push({type, group, words: data.ump || data, errors, warnings});
        });
    }
    const errors = callbacks.flatMap((item) => item.errors);
    if (errors.length !== 0) throw new Error(`${vector.id}: ${errors.join("; ")}`);
    if (callbacks.length === 0) throw new Error(`${vector.id}: no complete UMP decoded`);
    process.stdout.write(JSON.stringify({receiver: "MIDI 2.0 Workbench", vector: vector.id, callbacks}) + "\n");
}

let malformedCompleted = false;
translations.processUMP([0x501e0000, 0x7d7f4a01], "truncated", () => { malformedCompleted = true; });
if (malformedCompleted) throw new Error("truncated 128-bit UMP was accepted as complete");
process.stdout.write(JSON.stringify({receiver: "MIDI 2.0 Workbench", negative: "truncated-ump", rejected: true}) + "\n");
