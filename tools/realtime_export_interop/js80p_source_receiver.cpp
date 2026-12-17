// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

#include <sndfile.h>

#include <cstdint>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

#include "bank.hpp"
#include "renderer.hpp"
#include "serializer.hpp"

#include "bank.cpp"
#include "programs.cpp"
#include "serializer.cpp"
#include "synth.cpp"

using JS80P::Bank;
using JS80P::Renderer;
using JS80P::Serializer;
using JS80P::Synth;
namespace Midi = JS80P::Midi;

struct RawEvent {
    uint32_t frame;
    std::vector<uint8_t> bytes;
};

static std::vector<RawEvent> read_schedule(char const* path) {
    std::ifstream input(path);
    std::vector<RawEvent> events;
    std::string line;
    while (std::getline(input, line)) {
        if (line.empty() || line[0] == '#') {
            continue;
        }
        std::istringstream fields(line);
        RawEvent event{};
        fields >> event.frame;
        std::string encoded;
        while (fields >> encoded) {
            event.bytes.push_back(static_cast<uint8_t>(std::stoul(encoded, nullptr, 16)));
        }
        if (event.bytes.empty()) {
            throw std::runtime_error("empty MIDI event");
        }
        events.push_back(std::move(event));
    }
    return events;
}

static void deliver(Synth& synth, RawEvent const& event, uint32_t block_start,
                    double sample_rate) {
    uint8_t const status = event.bytes[0] & 0xf0;
    Midi::Channel const channel = event.bytes[0] & 0x0f;
    double const time = static_cast<double>(event.frame - block_start) / sample_rate;
    if (status == 0x80 && event.bytes.size() == 3) {
        synth.note_off(time, channel, event.bytes[1], event.bytes[2]);
    } else if (status == 0x90 && event.bytes.size() == 3) {
        if (event.bytes[2] == 0) {
            synth.note_off(time, channel, event.bytes[1], 0);
        } else {
            synth.note_on(time, channel, event.bytes[1], event.bytes[2]);
        }
    } else if (status == 0xb0 && event.bytes.size() == 3) {
        synth.control_change(time, channel, event.bytes[1], event.bytes[2]);
    } else if (status == 0xd0 && event.bytes.size() == 2) {
        synth.channel_pressure(time, channel, event.bytes[1]);
    } else if (status == 0xe0 && event.bytes.size() == 3) {
        synth.pitch_wheel_change(time, channel, event.bytes[1] | (event.bytes[2] << 7));
    }
}

static std::string read_text(char const* path) {
    std::ifstream input(path);
    if (!input) {
        throw std::runtime_error(std::string("cannot open JS80P overlay: ") + path);
    }
    std::ostringstream contents;
    contents << input.rdbuf();
    return contents.str();
}

static std::string load_mpe_program(Synth& synth, char const* overlay_path) {
    Bank bank;
    for (size_t index = 0; index != Bank::NUMBER_OF_PROGRAMS; index += 1) {
        if (bank[index].get_name() == "Blank") {
            std::string const patch = overlay_path == nullptr
                ? bank[index].serialize()
                : read_text(overlay_path);
            Serializer::import_patch_in_audio_thread(synth, patch);
            synth.mpe_settings.set_value(Synth::MPE_L15);
            return overlay_path == nullptr
                ? bank[index].get_name()
                : "MeloPresto MPE";
        }
    }
    throw std::runtime_error("JS80P Blank program not found");
}

int main(int argc, char** argv) {
    if (argc != 4 && argc != 5) {
        std::cerr << "usage: " << argv[0]
                  << " SCHEDULE OUTPUT_WAV SECONDS [PATCH_OVERLAY]\n";
        return 2;
    }
    constexpr int sample_rate = 48'000;
    constexpr int block_size = 256;
    int const frame_count = static_cast<int>(std::stod(argv[3]) * sample_rate);
    try {
        Synth synth;
        synth.set_sample_rate(sample_rate);
        synth.set_block_size(block_size);
        std::string const program = load_mpe_program(synth, argc == 5 ? argv[4] : nullptr);
        synth.resume();
        std::vector<RawEvent> const events = read_schedule(argv[1]);
        Renderer renderer(synth);
        std::vector<double> left(frame_count, 0.0);
        std::vector<double> right(frame_count, 0.0);
        size_t next_event = 0;
        for (int block_start = 0; block_start < frame_count; block_start += block_size) {
            int const block_frames = std::min(block_size, frame_count - block_start);
            while (next_event != events.size()
                   && events[next_event].frame < static_cast<uint32_t>(block_start + block_frames)) {
                deliver(synth, events[next_event], static_cast<uint32_t>(block_start), sample_rate);
                next_event += 1;
            }
            double* channels[] = {left.data() + block_start, right.data() + block_start};
            renderer.render<double>(block_frames, nullptr, channels);
        }
        std::vector<double> interleaved(2 * frame_count, 0.0);
        for (int frame = 0; frame != frame_count; frame += 1) {
            interleaved[2 * frame] = left[frame];
            interleaved[2 * frame + 1] = right[frame];
        }
        SF_INFO info = {.frames = frame_count, .samplerate = sample_rate, .channels = 2,
                        .format = SF_FORMAT_WAV | SF_FORMAT_DOUBLE};
        SNDFILE* output = sf_open(argv[2], SFM_WRITE, &info);
        if (output == nullptr) {
            throw std::runtime_error(sf_strerror(nullptr));
        }
        sf_count_t const written = sf_writef_double(output, interleaved.data(), frame_count);
        int const close_status = sf_close(output);
        if (written != frame_count || close_status != 0) {
            throw std::runtime_error("incomplete JS80P wave output");
        }
        std::cout << "receiver=JS80P source program=\"" << program << "\" events="
                  << events.size() << " frames=" << frame_count << '\n';
        return 0;
    } catch (std::exception const& error) {
        std::cerr << error.what() << '\n';
        return 2;
    }
}
