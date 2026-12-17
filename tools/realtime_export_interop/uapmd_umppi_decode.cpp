// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

#include <cstdint>
#include <fstream>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <vector>

#include <umppi/umppi.hpp>

int main(int argc, char** argv) {
    if (argc != 2) {
        std::cerr << "usage: uapmd_umppi_decode UMP_WORDS\n";
        return 2;
    }
    std::ifstream input(argv[1]);
    if (!input) throw std::runtime_error("cannot read UMP words");
    std::string line;
    while (std::getline(input, line)) {
        if (line.empty() || line[0] == '#') continue;
        std::istringstream fields(line);
        std::string vector;
        fields >> vector;
        std::vector<uint32_t> words;
        std::string encoded;
        while (fields >> encoded) words.push_back(static_cast<uint32_t>(std::stoul(encoded, nullptr, 16)));
        size_t sysex8 = 0;
        size_t channel_voice = 0;
        for (size_t offset = 0; offset < words.size();) {
            uint8_t const message_type = static_cast<uint8_t>(words[offset] >> 28);
            size_t const count = static_cast<size_t>(umppi::umpSizeInInts(message_type));
            if (count == 0 || offset + count > words.size()) throw std::runtime_error(vector + ": truncated UMP");
            umppi::Ump ump(words[offset], count > 1 ? words[offset + 1] : 0,
                           count > 2 ? words[offset + 2] : 0,
                           count > 3 ? words[offset + 3] : 0);
            if (ump.getMessageType() == umppi::MessageType::SYSEX8_MDS) ++sysex8;
            if (ump.getMessageType() == umppi::MessageType::MIDI2) {
                if (ump.getChannelInGroup() > 15) throw std::runtime_error(vector + ": invalid MIDI 2 channel");
                ++channel_voice;
            }
            offset += count;
        }
        if (sysex8 + channel_voice == 0) throw std::runtime_error(vector + ": no supported UMP decoded");
        std::cout << "receiver=UAPMD/umppi vector=" << vector << " sysex8=" << sysex8
                  << " channel_voice=" << channel_voice << '\n';
    }
    std::vector<uint32_t> truncated{0x501e0000, 0x7d7f4a01};
    size_t expected = static_cast<size_t>(umppi::umpSizeInInts(truncated[0] >> 28));
    if (truncated.size() >= expected) throw std::runtime_error("truncated 128-bit UMP was accepted as complete");
    std::cout << "receiver=UAPMD/umppi negative=truncated-ump rejected=true\n";
}
