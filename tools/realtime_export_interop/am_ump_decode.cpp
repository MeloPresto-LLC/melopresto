// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

#include <cstdint>
#include <fstream>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

#include "umpProcessor.h"

int main(int argc, char** argv) {
    if (argc != 2) {
        std::cerr << "usage: am_ump_decode UMP_WORDS\n";
        return 2;
    }
    std::ifstream input(argv[1]);
    if (!input) {
        std::cerr << "cannot read UMP words\n";
        return 2;
    }
    std::string line;
    while (std::getline(input, line)) {
        if (line.empty() || line[0] == '#') continue;
        std::istringstream fields(line);
        std::string vector;
        fields >> vector;
        std::vector<uint32_t> words;
        std::string encoded;
        while (fields >> encoded) words.push_back(static_cast<uint32_t>(std::stoul(encoded, nullptr, 16)));
        umpProcessor processor;
        size_t sysex8 = 0;
        size_t channel_voice = 0;
        size_t unknown = 0;
        processor.setSysEx([&](umpData message) {
            if (message.messageType == 5 && message.dataLength <= 13) ++sysex8;
        });
        processor.setCVM([&](umpCVM message) {
            if (message.messageType == 4 && message.channel <= 15) ++channel_voice;
        });
        processor.setUnknownUMP([&](uint32_t*, uint8_t) { ++unknown; });
        for (uint32_t word : words) processor.processUMP(word);
        if (sysex8 + channel_voice == 0 || unknown != 0) {
            throw std::runtime_error(vector + ": expected standard UMP callback was not produced");
        }
        std::cout << "receiver=AM_MIDI2.0Lib vector=" << vector << " sysex8=" << sysex8
                  << " channel_voice=" << channel_voice << " unknown=" << unknown << '\n';
    }
    umpProcessor truncated;
    size_t completed = 0;
    truncated.setSysEx([&](umpData) { ++completed; });
    truncated.processUMP(0x501e0000);
    truncated.processUMP(0x7d7f4a01);
    if (completed != 0) throw std::runtime_error("truncated 128-bit UMP was accepted as complete");
    std::cout << "receiver=AM_MIDI2.0Lib negative=truncated-ump rejected=true\n";
}
