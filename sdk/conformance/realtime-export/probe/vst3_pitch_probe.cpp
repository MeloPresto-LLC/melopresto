/* SPDX-FileCopyrightText: 2026 Jim Plamondon
 * SPDX-License-Identifier: Apache-2.0
 *
 * vst3_pitch_probe: a headless VST3 host that measures what a synthesizer
 * plug-in does with each form of per-note pitch. It is a measuring tool, not
 * the product host; the product host is sdk/audio/vst3-host.
 *
 * Loads one unmodified VST3 instrument (bundle folder or single-file .vst3)
 * and renders single notes under several pitch-delivery methods, writing raw
 * mono float32 audio per test plus a JSON description of what the plug-in
 * advertises. A separate script measures the sounding fundamental of each
 * render.
 *
 * Usage: vst3_pitch_probe <plugin.vst3> <output-directory> [class-index]
 *                         [--state <state-file>] [--param-title <title>=<val>]...
 *                         [all|vst3|mpe|delay|mts|bytes <messages-file>|noteon <tuning-cents> [key]] [bend-range-cents] [mcm]
 *   all:   every test on one instance (default).
 *   vst3:  only the VST3 note-on, expression, and pitch-bend tests (t0..t9).
 *   mpe:   only the MPE (MIDI Polyphonic Expression) tests, on a just-loaded instance.
 *   mts:   MTS-ESP (ODDSound's shared tuning table). This program registers as the
 *          master, sets the table and plays key 69: with no table, with every key
 *          50 cents sharp, with the table changed under a held note, and with two
 *          channels given two tunings of one key. Needs a build with the MTS-ESP
 *          sources and libMTS installed where its clients look for it.
 *   delay: one note per test with its pitch bend 0, 1, 16, 64, 256 and 960 samples
 *          after the note-on, sized for bend-range-cents; "mcm" sends the MPE
 *          configuration message first.
 *   bytes: MIDI 1.0 messages read from a text file, translated into VST3 note
 *          events and IMidiMapping controller parameter changes on a just-loaded
 *          instance (matching clap_pitch_probe's bytes mode).
 *   noteon: single note-on on key (default 69) with the given VST3 note-on
 *          tuning field in cents (1.50 s hold, 1.95 s post-release tail).
 *   --state <state-file>: restore raw component state bytes via IComponent::setState
 *          (and IEditController::setComponentState) before rendering.
 *   --param-title <title>=<val>: repeatable; set a VST3 parameter matched by exact
 *          UTF-8 title to a normalized value in [0, 1] via IEditController::setParamNormalized
 *          before activation and via inputParameterChanges at sample offset 0 of block 0.
 */
#include "pluginterfaces/base/funknown.h"
#include "pluginterfaces/base/ipluginbase.h"
#include "pluginterfaces/vst/ivstaudioprocessor.h"
#include "pluginterfaces/vst/ivsteditcontroller.h"
#include "pluginterfaces/vst/ivstevents.h"
#include "pluginterfaces/vst/ivstnoteexpression.h"
#include "pluginterfaces/vst/ivstmidicontrollers.h"
#include "pluginterfaces/vst/ivstprocesscontext.h"
#include "public.sdk/source/common/memorystream.h"
#include "public.sdk/source/vst/hosting/eventlist.h"
#include "public.sdk/source/vst/hosting/hostclasses.h"
#include "public.sdk/source/vst/hosting/module.h"
#include "public.sdk/source/vst/hosting/parameterchanges.h"
#include "public.sdk/source/vst/hosting/plugprovider.h"
#include "public.sdk/source/vst/hosting/processdata.h"
#include "public.sdk/source/vst/utility/stringconvert.h"

#if defined(__APPLE__)
#include <CoreFoundation/CoreFoundation.h>
#include <dlfcn.h>
#elif defined(_WIN32)
#ifndef NOMINMAX
#define NOMINMAX
#endif
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#else
#include <dlfcn.h>
#include <filesystem>
#endif

#if defined(MELO_WITH_MTS_ESP)
#include "libMTSMaster.h"
#endif

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <deque>
#include <fstream>
#include <map>
#include <sstream>
#include <string>
#include <thread>
#include <utility>
#include <vector>

using namespace Steinberg;
using namespace Steinberg::Vst;

namespace {

using SteadyClock = std::chrono::steady_clock;

void serviceMainThread(double seconds, bool returnAfterSource)
{
#if defined(__APPLE__)
    CFRunLoopRunInMode(kCFRunLoopDefaultMode, seconds, returnAfterSource);
#elif defined(_WIN32)
    auto pump = []() {
        bool any = false;
        MSG msg {};
        while (PeekMessageW(&msg, nullptr, 0, 0, PM_REMOVE)) {
            TranslateMessage(&msg);
            DispatchMessageW(&msg);
            any = true;
        }
        return any;
    };
    const bool handled = pump();
    if (seconds > 0.0 && !(returnAfterSource && handled)) {
        const auto us = static_cast<int64_t>(std::llround(seconds * 1000000.0));
        const auto deadline = SteadyClock::now() + std::chrono::microseconds(std::max<int64_t>(us, 0));
        while (true) {
            const auto now = SteadyClock::now();
            if (now >= deadline) { break; }
            const auto remaining = deadline - now;
            const auto step = std::min<SteadyClock::duration>(remaining, std::chrono::milliseconds(1));
            std::this_thread::sleep_for(step);
            if (pump() && returnAfterSource) { break; }
        }
    }
#else
    (void)returnAfterSource;
    if (seconds > 0.0) {
        const auto us = static_cast<int64_t>(std::llround(seconds * 1000000.0));
        if (us > 0) {
            std::this_thread::sleep_for(std::chrono::microseconds(us));
        }
    }
#endif
}

struct Plug {
    VST3::Hosting::Module::Ptr module;
#if !defined(__APPLE__) && !defined(_WIN32)
    void* rawHandle = nullptr;
    bool (*rawModuleExit)() = nullptr;
#endif
    IPtr<PlugProvider> provider;
    IPtr<IComponent> component;
    IPtr<IAudioProcessor> processor;
    IPtr<IEditController> controller;
    std::string name, vendor, version, subcats, sdk;

    void close()
    {
        processor = nullptr;
        component = nullptr;
        controller = nullptr;
        provider = nullptr;
        module = nullptr;
#if !defined(__APPLE__) && !defined(_WIN32)
        if (rawModuleExit) {
            rawModuleExit();
            rawModuleExit = nullptr;
        }
        if (rawHandle) {
            dlclose(rawHandle);
            rawHandle = nullptr;
        }
#endif
    }

    ~Plug() { close(); }
};

bool initFromFactory(const VST3::Hosting::PluginFactory& factory, Plug& plug, int wantIndex)
{
    int idx = 0;
    for (const auto& info : factory.classInfos()) {
        if (info.category() == kVstAudioEffectClass) {
            if (idx++ != wantIndex) { continue; }
            plug.provider = owned(new PlugProvider(factory, info, true));
            plug.name = info.name();
            plug.vendor = info.vendor();
            plug.version = info.version();
            plug.subcats = info.subCategoriesString();
            plug.sdk = info.sdkVersion();
            break;
        }
    }
    if (!plug.provider || !plug.provider->initialize()) {
        std::fprintf(stderr, "plug provider initialize failed\n");
        return false;
    }
    plug.component = plug.provider->getComponentPtr();
    plug.controller = plug.provider->getControllerPtr();
    plug.processor = FUnknownPtr<IAudioProcessor>(plug.component);
    return plug.component && plug.processor;
}

bool load(const std::string& path, Plug& plug, int wantIndex)
{
    std::string error;
    plug.module = VST3::Hosting::Module::create(path, error);
    if (plug.module) {
        return initFromFactory(plug.module->getFactory(), plug, wantIndex);
    }

#if !defined(__APPLE__) && !defined(_WIN32)
    // Steinberg's Linux Module loader expects a .vst3 bundle directory
    // (<name>.vst3/Contents/<arch>-linux/<name>.so). Some Linux plug-ins
    // (such as single-file JS80P builds) ship as a flat .vst3 shared library.
    std::error_code ec;
    if (std::filesystem::is_regular_file(path, ec)) {
        const std::string dlPath = path.find('/') == std::string::npos ? ("./" + path) : path;
        void* handle = dlopen(dlPath.c_str(), RTLD_LAZY);
        if (!handle) {
            std::fprintf(stderr, "single-file dlopen failed for %s: %s\n", path.c_str(), dlerror());
            return false;
        }
        using ModuleEntryProc = bool (*)(void*);
        using ModuleExitProc = bool (*)();
        using GetFactoryProc = IPluginFactory* (*)();
        if (auto entry = reinterpret_cast<ModuleEntryProc>(dlsym(handle, "ModuleEntry"))) {
            if (!entry(handle)) {
                std::fprintf(stderr, "single-file ModuleEntry failed for %s\n", path.c_str());
                dlclose(handle);
                return false;
            }
        }
        auto exitProc = reinterpret_cast<ModuleExitProc>(dlsym(handle, "ModuleExit"));
        auto getFactory = reinterpret_cast<GetFactoryProc>(dlsym(handle, "GetPluginFactory"));
        if (!getFactory) {
            std::fprintf(stderr, "single-file GetPluginFactory missing in %s\n", path.c_str());
            if (exitProc) { exitProc(); }
            dlclose(handle);
            return false;
        }
        IPluginFactory* rawFactory = getFactory();
        if (!rawFactory) {
            std::fprintf(stderr, "single-file GetPluginFactory returned null for %s\n", path.c_str());
            if (exitProc) { exitProc(); }
            dlclose(handle);
            return false;
        }
        plug.rawHandle = handle;
        plug.rawModuleExit = exitProc;
        bool initialized = false;
        {
            VST3::Hosting::PluginFactory factory(Steinberg::owned(rawFactory));
            initialized = initFromFactory(factory, plug, wantIndex);
        }
        if (!initialized) {
            plug.close();
            return false;
        }
        return true;
    }
#endif

    std::fprintf(stderr, "module load failed: %s\n", error.c_str());
    return false;
}

bool applyStateFile(Plug& plug, const std::string& statePath)
{
    std::ifstream in(statePath, std::ios::binary | std::ios::ate);
    if (!in.is_open()) {
        std::fprintf(stderr, "failed to open state file: %s\n", statePath.c_str());
        return false;
    }
    const std::streamsize size = in.tellg();
    if (size < 0 || size > 16 * 1024 * 1024) {
        std::fprintf(stderr, "invalid state file size (%lld): %s\n",
                     static_cast<long long>(size), statePath.c_str());
        return false;
    }
    in.seekg(0, std::ios::beg);
    std::vector<uint8_t> bytes(static_cast<size_t>(size));
    if (size > 0 && !in.read(reinterpret_cast<char*>(bytes.data()), size)) {
        std::fprintf(stderr, "failed to read state file: %s\n", statePath.c_str());
        return false;
    }
    MemoryStream stream(bytes.empty() ? nullptr : bytes.data(), static_cast<TSize>(bytes.size()));
    const tresult compRc = plug.component->setState(&stream);
    if (compRc != kResultOk) {
        std::fprintf(stderr, "component setState failed (%d) for %s\n",
                     static_cast<int>(compRc), statePath.c_str());
        return false;
    }
    if (plug.controller) {
        stream.seek(0, IBStream::kIBSeekSet, nullptr);
        const tresult ctrlRc = plug.controller->setComponentState(&stream);
        if (ctrlRc != kResultOk && ctrlRc != kNotImplemented) {
            std::fprintf(stderr, "controller setComponentState failed (%d) for %s\n",
                         static_cast<int>(ctrlRc), statePath.c_str());
            return false;
        }
    }
    return true;
}

struct ParamOverrideSpec {
    std::string title;
    double value = 0.0;
};

struct ResolvedParamOverride {
    std::string title;
    ParamID id = kNoParamId;
    double requestedValue = 0.0;
    double appliedValue = 0.0;
};

bool parseParamOverrideSpec(const std::string& raw, ParamOverrideSpec& out)
{
    const size_t eq = raw.rfind('=');
    if (eq == std::string::npos || eq == 0 || eq + 1 >= raw.size()) {
        std::fprintf(stderr, "invalid --param-title argument (expected '<title>=<normalized-value>'): %s\n", raw.c_str());
        return false;
    }
    const std::string title = raw.substr(0, eq);
    const std::string valStr = raw.substr(eq + 1);
    char* end = nullptr;
    const double val = std::strtod(valStr.c_str(), &end);
    if (end == valStr.c_str() || *end != '\0' || !std::isfinite(val) || val < 0.0 || val > 1.0) {
        std::fprintf(stderr, "invalid --param-title value (must be finite in [0, 1]): %s\n", raw.c_str());
        return false;
    }
    out.title = title;
    out.value = val;
    return true;
}

bool resolveAndApplyParamOverrides(
    Plug& plug,
    const std::vector<ParamOverrideSpec>& specs,
    std::vector<ResolvedParamOverride>& resolved)
{
    resolved.clear();
    if (specs.empty()) { return true; }
    if (!plug.controller) {
        std::fprintf(stderr, "--param-title requested, but plug-in has no IEditController\n");
        return false;
    }
    const int32 count = plug.controller->getParameterCount();
    std::vector<std::pair<std::string, ParamID>> catalog;
    catalog.reserve(static_cast<size_t>(std::max<int32>(0, count)));
    for (int32 i = 0; i < count; ++i) {
        ParameterInfo info {};
        if (plug.controller->getParameterInfo(i, info) == kResultOk) {
            catalog.emplace_back(Vst::StringConvert::convert(info.title), info.id);
        }
    }
    for (const auto& spec : specs) {
        ParamID foundId = kNoParamId;
        for (const auto& entry : catalog) {
            if (entry.first == spec.title) {
                foundId = entry.second;
                break;
            }
        }
        if (foundId == kNoParamId) {
            std::fprintf(stderr, "parameter titled '%s' not found among %d parameters\n",
                         spec.title.c_str(), count);
            const std::string prefix = spec.title.substr(0, std::min<size_t>(spec.title.size(), 8));
            int shown = 0;
            for (const auto& entry : catalog) {
                if (!prefix.empty() && entry.first.find(prefix) != std::string::npos) {
                    std::fprintf(stderr, "  candidate [%u]: '%s'\n",
                                 static_cast<unsigned int>(entry.second), entry.first.c_str());
                    if (++shown >= 10) { break; }
                }
            }
            return false;
        }
        const tresult setRc = plug.controller->setParamNormalized(foundId, spec.value);
        if (setRc != kResultOk) {
            std::fprintf(stderr, "controller setParamNormalized failed (%d) for '%s' (id=%u)\n",
                         static_cast<int>(setRc), spec.title.c_str(), static_cast<unsigned int>(foundId));
            return false;
        }
        const double applied = plug.controller->getParamNormalized(foundId);
        resolved.push_back({spec.title, foundId, spec.value, applied});
        std::fprintf(stderr, "param override '%s' (id=%u) = %.6f (readback=%.6f)\n",
                     spec.title.c_str(), static_cast<unsigned int>(foundId), spec.value, applied);
    }
    for (int i = 0; i < 10; ++i) { serviceMainThread(0.005, false); }
    return true;
}

struct TimedEvent { double seconds; Event e; int order = 0; };

Event noteOn(int32 id, int16 pitch, float tuning)
{
    Event e {}; e.type = Event::kNoteOnEvent; e.noteOn.noteId = id; e.noteOn.pitch = pitch;
    e.noteOn.tuning = tuning; e.noteOn.velocity = 0.8f; e.noteOn.channel = 0; e.noteOn.length = 0; return e;
}
Event noteOff(int32 id, int16 pitch)
{
    Event e {}; e.type = Event::kNoteOffEvent; e.noteOff.noteId = id; e.noteOff.pitch = pitch;
    e.noteOff.channel = 0; e.noteOff.velocity = 0.0f; return e;
}
Event expression(int32 id, NoteExpressionTypeID type, double value)
{
    Event e {}; e.type = Event::kNoteExpressionValueEvent; e.noteExpressionValue.noteId = id;
    e.noteExpressionValue.typeId = type; e.noteExpressionValue.value = value; return e;
}

struct TimedBend { double seconds; int16 channel; double value; int16 ctrl = kPitchBend; int order = 0; };
// One MIDI registered-parameter write on a channel: CC 101, CC 100, CC 6, a few samples apart so their order is kept.
void rpn(std::vector<TimedBend>& v, double t, int16 ch, int lsb, int value) { v.push_back({t, ch, 0.0, 101}); v.push_back({t + 0.0005, ch, lsb / 127.0, 100}); v.push_back({t + 0.0010, ch, value / 127.0, 6}); }
double bendFor(double cents, double rangeCents) { return 0.5 + cents / (2.0 * rangeCents); }
// One change to the MTS-ESP table at a time in the render. kind 0: every key
// `cents` from its 12-TET pitch; 1: one key; 2: one key on one MIDI channel.
struct TableAction { double seconds; int kind; double cents; int key; int channel; };
struct Test {
    std::string name;
    std::string what;
    std::vector<TimedEvent> events;
    std::vector<TimedBend> bends;
    std::vector<TableAction> tables;
    double seconds = 2.5;
};
double keyHz(int key, double cents) { return 440.0 * std::pow(2.0, (key - 69) / 12.0 + cents / 1200.0); }
void applyTable(const TableAction& a)
{
#if defined(MELO_WITH_MTS_ESP)
    if (a.kind == 0) { double all[128]; for (int k = 0; k < 128; ++k) { all[k] = keyHz(k, a.cents); } MTS_SetNoteTunings(all); }
    else if (a.kind == 1) { MTS_SetNoteTuning(keyHz(a.key, a.cents), static_cast<char>(a.key)); }
    else if (a.kind == 2) { MTS_SetMultiChannel(true, static_cast<signed char>(a.channel)); MTS_SetMultiChannelNoteTuning(keyHz(a.key, a.cents), static_cast<char>(a.key), static_cast<signed char>(a.channel)); }
#else
    (void)a;
#endif
}
Event onCh(Event e, int16 ch) { if (e.type == Event::kNoteOnEvent) { e.noteOn.channel = ch; } else { e.noteOff.channel = ch; } return e; }

double tuningNorm(double cents) { return 0.5 + cents / 24000.0; }

std::vector<Test> delayTests(double rangeCents, bool sendConfiguration);
std::vector<Test> mtsTests();

Test noteOnTuningTest(double tuningCents, int16 key)
{
    std::ostringstream what;
    what << "note-on key " << key << ", tuning field " << tuningCents
         << " cents (1.50 s hold, 1.95 s post-release tail)";
    Test t {
        "n0_key" + std::to_string(key) + "_noteon_tuning",
        what.str(),
        {{0.05, noteOn(1, key, static_cast<float>(tuningCents))}, {1.55, noteOff(1, key)}},
        {},
        {},
        3.50,
    };
    return t;
}

// Mode "bytes <file>": MIDI 1.0 messages in the same text format as
// clap_pitch_probe's bytes mode (`<seconds> <hex-byte> ...`), translated into
// VST3 note events and IMidiMapping controller parameter changes. The render
// lasts until two seconds after the last message.
Test bytesTest(const std::string& path, bool& opened)
{
    Test t {"b0_recorded_bytes", "MIDI 1.0 messages read from " + path + ", translated to VST3 events and IMidiMapping controllers", {}, {}, {}, 2.5};
    std::ifstream in(path);
    if (!in.is_open()) {
        std::fprintf(stderr, "failed to open messages file: %s\n", path.c_str());
        opened = false;
        return t;
    }
    opened = true;
    std::string line;
    int order = 0;
    int32 nextNoteId = 1;
    std::map<int, std::deque<int32>> activeIds;
    double last = 0.0;
    while (std::getline(in, line)) {
        if (line.empty() || line[0] == '#') { continue; }
        std::istringstream fields(line);
        double at = 0.0;
        if (!(fields >> at)) { continue; }
        unsigned int value = 0;
        std::vector<uint8_t> bytes;
        while (fields >> std::hex >> value) {
            bytes.push_back(static_cast<uint8_t>(value));
        }
        if (bytes.empty()) { continue; }
        bytes.resize(3, 0);
        const uint8_t status = static_cast<uint8_t>(bytes[0] & 0xF0);
        const int16 ch = static_cast<int16>(bytes[0] & 0x0F);
        const uint8_t d1 = static_cast<uint8_t>(bytes[1] & 0x7F);
        const uint8_t d2 = static_cast<uint8_t>(bytes[2] & 0x7F);
        const int keySlot = (static_cast<int>(ch) << 7) | static_cast<int>(d1);
        if (status == 0x90 && d2 > 0) {
            Event e {};
            e.type = Event::kNoteOnEvent;
            e.noteOn.channel = ch;
            e.noteOn.pitch = static_cast<int16>(d1);
            e.noteOn.tuning = 0.0f;
            e.noteOn.velocity = static_cast<float>(d2) / 127.0f;
            e.noteOn.length = 0;
            e.noteOn.noteId = nextNoteId++;
            activeIds[keySlot].push_back(e.noteOn.noteId);
            t.events.push_back({at, e, order++});
        } else if (status == 0x80 || (status == 0x90 && d2 == 0)) {
            Event e {};
            e.type = Event::kNoteOffEvent;
            e.noteOff.channel = ch;
            e.noteOff.pitch = static_cast<int16>(d1);
            e.noteOff.velocity = status == 0x80 ? static_cast<float>(d2) / 127.0f : 0.0f;
            int32 nid = -1;
            auto it = activeIds.find(keySlot);
            if (it != activeIds.end() && !it->second.empty()) {
                nid = it->second.front();
                it->second.pop_front();
            }
            e.noteOff.noteId = nid;
            t.events.push_back({at, e, order++});
        } else if (status == 0xE0) {
            const int raw = static_cast<int>(d1) | (static_cast<int>(d2) << 7);
            const double norm = static_cast<double>(raw) / 16383.0;
            t.bends.push_back({at, ch, norm, kPitchBend, order++});
        } else if (status == 0xB0) {
            const double norm = static_cast<double>(d2) / 127.0;
            t.bends.push_back({at, ch, norm, static_cast<int16>(d1), order++});
        } else if (status == 0xD0) {
            const double norm = static_cast<double>(d1) / 127.0;
            t.bends.push_back({at, ch, norm, kAfterTouch, order++});
        } else if (status == 0xA0) {
            Event e {};
            e.type = Event::kPolyPressureEvent;
            e.polyPressure.channel = ch;
            e.polyPressure.pitch = static_cast<int16>(d1);
            e.polyPressure.pressure = static_cast<float>(d2) / 127.0f;
            auto it = activeIds.find(keySlot);
            e.polyPressure.noteId = (it != activeIds.end() && !it->second.empty()) ? it->second.back() : -1;
            t.events.push_back({at, e, order++});
        }
        last = std::max(last, at);
    }
    t.seconds = last + 2.0;
    return t;
}

std::vector<Test> tests()
{
    std::vector<Test> t;
    t.push_back({"t0_key69_plain", "note-on key 69, tuning field 0", {{0.05, noteOn(1, 69, 0.f)}, {1.9, noteOff(1, 69)}}});
    t.push_back({"t1_key69_noteon_tuning_plus50", "note-on key 69, tuning field +50 cents", {{0.05, noteOn(1, 69, 50.f)}, {1.9, noteOff(1, 69)}}});
    t.push_back({"t2_key69_noteon_tuning_minus31", "note-on key 69, tuning field -31.2 cents", {{0.05, noteOn(1, 69, -31.2f)}, {1.9, noteOff(1, 69)}}});
    t.push_back({"t3_key69_expr_plus50_at_start", "note-on key 69, tuning 0, tuning note expression +50 cents at the note-on offset",
                 {{0.05, noteOn(1, 69, 0.f)}, {0.05, expression(1, kTuningTypeID, tuningNorm(50))}, {1.9, noteOff(1, 69)}}});
    t.push_back({"t4_key69_expr_plus50_at_1s", "note-on key 69, tuning 0, tuning note expression +50 cents at 1.0 s (held-note retune)",
                 {{0.05, noteOn(1, 69, 0.f)}, {1.0, expression(1, kTuningTypeID, tuningNorm(50))}, {1.9, noteOff(1, 69)}}});
    t.push_back({"t5_key69_both_plus50_plus20", "note-on key 69, tuning field +50, plus tuning note expression +20 at the note-on offset",
                 {{0.05, noteOn(1, 69, 50.f)}, {0.05, expression(1, kTuningTypeID, tuningNorm(20))}, {1.9, noteOff(1, 69)}}});
    t.push_back({"t6_key60_plain", "note-on key 60, tuning field 0", {{0.05, noteOn(1, 60, 0.f)}, {1.9, noteOff(1, 60)}}});
    t.push_back({"t7_two_notes_same_key", "two note-ons on key 69 with different note ids: tuning 0 and +50 cents (same key, two pitches)",
                 {{0.05, noteOn(1, 69, 0.f)}, {0.05, noteOn(2, 69, 50.f)}, {1.9, noteOff(1, 69)}, {1.9, noteOff(2, 69)}}});
    t.push_back({"t8_key69_pitchbend_0p75", "note-on key 69 channel 0, MIDI pitch bend at three quarters (via the plug-in's MIDI mapping) from 0.02 s",
                 {{0.05, noteOn(1, 69, 0.f)}, {1.9, noteOff(1, 69)}}, {{0.02, 0, 0.75}}});
    t.push_back({"t9_two_channels_two_bends", "key 69 on channel 1 with bend 0.5 (none) and key 69 on channel 2 with bend 0.75, both held (per-channel pitch test)",
                 {{0.05, onCh(noteOn(1, 69, 0.f), 1)}, {0.05, onCh(noteOn(2, 69, 0.f), 2)}, {1.9, onCh(noteOff(1, 69), 1)}, {1.9, onCh(noteOff(2, 69), 2)}},
                 {{0.02, 1, 0.5}, {0.02, 2, 0.75}}});
    {
        // MPE: the MPE configuration message (registered parameter 6 on the master channel, 15 member channels),
        // a per-note bend range of 4800 cents on two member channels, then one note per member channel.
        Test m0 {"m0_mpe_no_range_message", "MPE switched on by message, NO bend-range message; key 69 on member channel 1 and on member channel 2, bends sent before the note-ons sized for a 4800-cent range (+50 and -31.2 cents if the range is 4800; +25 and -15.6 if it is 2400)", {}, {}};
        for (int16 ch = 0; ch < 4; ++ch) { m0.bends.push_back({0.0, ch, 0.5}); }
        rpn(m0.bends, 0.010, 0, 6, 15);
        m0.bends.push_back({0.035, 1, bendFor(50.0, 4800.0)});
        m0.bends.push_back({0.035, 2, bendFor(-31.2, 4800.0)});
        m0.events = {{0.06, onCh(noteOn(1, 69, 0.f), 1)}, {0.06, onCh(noteOn(2, 69, 0.f), 2)}, {1.9, onCh(noteOff(1, 69), 1)}, {1.9, onCh(noteOff(2, 69), 2)}};
        t.push_back(m0);
        Test m1 {"m1_mpe_bend_before_note", "MPE switched on by message; key 69 on member channel 1 bent +50 cents and key 69 on member channel 2 bent -31.2 cents, bends sent BEFORE the note-ons", {}, {}};
        for (int16 ch = 0; ch < 4; ++ch) { m1.bends.push_back({0.0, ch, 0.5}); }
        rpn(m1.bends, 0.010, 0, 6, 15);
        rpn(m1.bends, 0.020, 1, 0, 48);
        rpn(m1.bends, 0.024, 2, 0, 48);
        m1.bends.push_back({0.035, 1, bendFor(50.0, 4800.0)});
        m1.bends.push_back({0.035, 2, bendFor(-31.2, 4800.0)});
        m1.events = {{0.06, onCh(noteOn(1, 69, 0.f), 1)}, {0.06, onCh(noteOn(2, 69, 0.f), 2)}, {1.9, onCh(noteOff(1, 69), 1)}, {1.9, onCh(noteOff(2, 69), 2)}};
        t.push_back(m1);
        Test m2 {"m2_mpe_bend_after_note", "MPE still on; same two notes, bends reset first, then sent 20 ms AFTER the note-ons", {}, {}};
        for (int16 ch = 0; ch < 4; ++ch) { m2.bends.push_back({0.0, ch, 0.5}); }
        m2.events = m1.events;
        m2.bends.push_back({0.08, 1, bendFor(50.0, 4800.0)});
        m2.bends.push_back({0.08, 2, bendFor(-31.2, 4800.0)});
        t.push_back(m2);
        Test m3 {"m3_mpe_range_set_to_1200", "MPE on; bend range set by message to 1200 cents on both member channels; same two notes, bends sized for 1200 cents and sent 20 ms after the note-ons (+50 and -31.2 if the range message is obeyed; +200 and -124.8 if the range stayed 4800)", {}, {}};
        for (int16 ch = 0; ch < 4; ++ch) { m3.bends.push_back({0.0, ch, 0.5}); }
        rpn(m3.bends, 0.010, 1, 0, 12);
        rpn(m3.bends, 0.014, 2, 0, 12);
        m3.events = m1.events;
        m3.bends.push_back({0.08, 1, bendFor(50.0, 1200.0)});
        m3.bends.push_back({0.08, 2, bendFor(-31.2, 1200.0)});
        t.push_back(m3);
    }
    return t;
}

// Bend-after-note-on timing: one note on member channel 1, bend of +50 cents sent d samples after the note-on.
std::vector<Test> mtsTests()
{
    std::vector<Test> t;
    const TableAction equal {0.0, 0, 0.0, 0, 0};
    t.push_back({"s0_mts_equal_table", "MTS-ESP master registered, table at 12-TET; note-on key 69 (the reference)", {{0.05, noteOn(1, 69, 0.f)}, {1.9, noteOff(1, 69)}}, {}, {equal}});
    t.push_back({"s1_mts_all_keys_plus50", "table set to every key 50 cents sharp before the note; note-on key 69 (+50 if the plug-in reads the table when a note starts)", {{0.05, noteOn(1, 69, 0.f)}, {1.9, noteOff(1, 69)}}, {}, {{0.0, 0, 50.0, 0, 0}}});
    t.push_back({"s2_mts_held_note_retuned", "table at 12-TET; note-on key 69; at 1.0 s key 69 alone is set 50 cents sharp while the note is held (late window +50 if a held note follows the table)", {{0.05, noteOn(1, 69, 0.f)}, {1.9, noteOff(1, 69)}}, {}, {equal, {1.0, 1, 50.0, 69, 0}}});
    t.push_back({"s3_mts_one_key_minus31", "table at 12-TET but key 69 alone 31.2 cents flat; note-on key 69", {{0.05, noteOn(1, 69, 0.f)}, {1.9, noteOff(1, 69)}}, {}, {equal, {0.0, 1, -31.2, 69, 0}}});
    t.push_back({"s4_mts_two_channels_two_tunings", "per-channel tables: key 69 is 50 cents sharp on channel 1 and 31.2 cents flat on channel 2; key 69 held on both channels (two pitches if the plug-in reads per-channel tables)",
                 {{0.05, onCh(noteOn(1, 69, 0.f), 1)}, {0.05, onCh(noteOn(2, 69, 0.f), 2)}, {1.9, onCh(noteOff(1, 69), 1)}, {1.9, onCh(noteOff(2, 69), 2)}}, {}, {equal, {0.0, 2, 50.0, 69, 1}, {0.0, 2, -31.2, 69, 2}}});
    t.push_back({"s6_mts_neighbour_key_carries_second_pitch", "table at 12-TET but key 70 alone set to the pitch of key 69 less 31.2 cents; keys 69 and 70 held together (0 and -31.2 if a neighbouring key can carry a second pitch close to the first)",
                 {{0.05, noteOn(1, 69, 0.f)}, {0.05, noteOn(2, 70, 0.f)}, {1.9, noteOff(1, 69)}, {1.9, noteOff(2, 70)}}, {}, {equal, {0.0, 1, -131.2, 70, 0}}});
    t.push_back({"s8_mts_neighbour_key_alone", "table at 12-TET but key 70 alone set to the pitch of key 69; note-on key 70 only (0, and a spectrum to compare with s0: what else the plug-in ties to the key number)",
                 {{0.05, noteOn(1, 70, 0.f)}, {1.9, noteOff(1, 70)}}, {}, {equal, {0.0, 1, -100.0, 70, 0}}});
    t.push_back({"s7_mts_one_channel_table", "per-channel table: key 69 is 50 cents sharp on channel 1 only, the main table at 12-TET; one note, key 69 on channel 1 (+50 if the plug-in reads per-channel tables)",
                 {{0.05, onCh(noteOn(1, 69, 0.f), 1)}, {1.9, onCh(noteOff(1, 69), 1)}}, {}, {equal, {0.0, 2, 50.0, 69, 1}}});
    t.push_back({"s5_mts_equal_again", "table back at 12-TET; note-on key 69 (0 if the plug-in follows the table back)", {{0.05, noteOn(1, 69, 0.f)}, {1.9, noteOff(1, 69)}}, {}, {equal}});
    return t;
}

std::vector<Test> delayTests(double rangeCents, bool sendConfiguration)
{
    std::vector<Test> t;
    const int delays[] = {0, 1, 16, 64, 256, 960};
    const double noteSample = 2880.0; // 0.06 s at 48 kHz
    for (int d : delays) {
        Test x {"d" + std::to_string(d) + "_bend_" + std::to_string(d) + "_samples_after_note_on",
                "key 69 on member channel 1; pitch bend of +50 cents sent " + std::to_string(d) + " samples after the note-on (0 = same sample offset)", {}, {}};
        x.bends.push_back({0.0, 1, 0.5});
        if (sendConfiguration) { rpn(x.bends, 0.010, 0, 6, 15); }
        x.events = {{(noteSample + 0.5) / 48000.0, onCh(noteOn(1, 69, 0.f), 1)}, {1.9, onCh(noteOff(1, 69), 1)}};
        x.bends.push_back({(noteSample + d + 0.5) / 48000.0, 1, bendFor(50.0, rangeCents)});
        t.push_back(x);
    }
    return t;
}

bool render(
    Plug& plug,
    const Test& test,
    double sr,
    int32 block,
    const std::string& outPath,
    float& peak,
    const std::vector<ResolvedParamOverride>& paramOverrides)
{
    ProcessSetup setup {};
    setup.processMode = kOffline; setup.symbolicSampleSize = kSample32; setup.maxSamplesPerBlock = block; setup.sampleRate = sr;
    if (plug.processor->setupProcessing(setup) != kResultOk) { std::fprintf(stderr, "setupProcessing failed\n"); return false; }
    const int32 nOut = plug.component->getBusCount(kAudio, kOutput);
    const int32 nIn = plug.component->getBusCount(kAudio, kInput);
    for (int32 i = 0; i < nOut; ++i) { plug.component->activateBus(kAudio, kOutput, i, i == 0); }
    for (int32 i = 0; i < nIn; ++i) { plug.component->activateBus(kAudio, kInput, i, false); }
    if (plug.component->getBusCount(kEvent, kInput) > 0) {
        plug.component->activateBus(kEvent, kInput, 0, true);
    }
    if (plug.controller && !paramOverrides.empty()) {
        for (const auto& ov : paramOverrides) {
            plug.controller->setParamNormalized(ov.id, ov.requestedValue);
        }
    }
    if (plug.component->setActive(true) != kResultOk) { std::fprintf(stderr, "setActive failed\n"); return false; }
    plug.processor->setProcessing(true);

    HostProcessData data;
    data.prepare(*plug.component, block, kSample32);
    EventList events(256);
    ParameterChanges changes;
    const int32 maxParams = std::max<int32>(64, plug.controller ? plug.controller->getParameterCount() : 64);
    changes.setMaxParameters(maxParams);
    ProcessContext ctx {};
    ctx.sampleRate = sr; ctx.tempo = 120.0; ctx.timeSigNumerator = 4; ctx.timeSigDenominator = 4;
    ctx.state = ProcessContext::kPlaying | ProcessContext::kTempoValid | ProcessContext::kTimeSigValid | ProcessContext::kContTimeValid;
    data.processContext = &ctx; data.inputEvents = &events; data.inputParameterChanges = &changes; data.processMode = kOffline;

    // Cache IMidiMapping assignments once before rendering so processing stays clean.
    constexpr int32 kMidiChannels = 16;
    constexpr int32 kMidiControllers = 130; // CC 0..127, kAfterTouch (128), kPitchBend (129)
    std::vector<ParamID> midiMap(static_cast<size_t>(kMidiChannels * kMidiControllers), kNoParamId);
    if (FUnknownPtr<IMidiMapping> mm {plug.controller}) {
        for (int32 ch = 0; ch < kMidiChannels; ++ch) {
            for (int32 ctrl = 0; ctrl < kMidiControllers; ++ctrl) {
                ParamID pid = kNoParamId;
                if (mm->getMidiControllerAssignment(0, static_cast<int16>(ch), static_cast<CtrlNumber>(ctrl), pid) == kResultOk) {
                    midiMap[static_cast<size_t>(ch * kMidiControllers + ctrl)] = pid;
                }
            }
        }
    }

    std::vector<TimedEvent> sortedEvents = test.events;
    std::stable_sort(sortedEvents.begin(), sortedEvents.end(), [](const TimedEvent& a, const TimedEvent& b) {
        return a.seconds < b.seconds || (a.seconds == b.seconds && a.order < b.order);
    });
    std::vector<TimedBend> sortedBends = test.bends;
    std::stable_sort(sortedBends.begin(), sortedBends.end(), [](const TimedBend& a, const TimedBend& b) {
        return a.seconds < b.seconds || (a.seconds == b.seconds && a.order < b.order);
    });

    const int64 frames = static_cast<int64>(sr * test.seconds);
    std::vector<float> mono; mono.reserve(static_cast<size_t>(frames));
    peak = 0.f; bool ok = true;
    bool hadControlChange = false;
    for (int64 pos = 0; pos < frames && ok;) {
        const int32 n = static_cast<int32>(std::min<int64>(block, frames - pos));
        events.clear(); changes.clearQueue();
        bool blockHasControlChange = false;
        bool blockHasNoteOrBend = false;

        if (pos == 0 && !paramOverrides.empty()) {
            for (const auto& ov : paramOverrides) {
                int32 idx = 0;
                if (IParamValueQueue* q = changes.addParameterData(ov.id, idx)) {
                    int32 pidx = 0;
                    q->addPoint(0, ov.requestedValue, pidx);
                }
            }
            blockHasControlChange = true;
        }

        // The table changes at the start of the block that holds its time.
        for (const TableAction& a : test.tables) {
            const int64 at = static_cast<int64>(a.seconds * sr);
            if (at >= pos && at < pos + n) { applyTable(a); }
        }
        for (const TimedEvent& t : sortedEvents) {
            const int64 at = static_cast<int64>(t.seconds * sr);
            if (at >= pos && at < pos + n) {
                Event e = t.e;
                e.sampleOffset = static_cast<int32>(at - pos);
                events.addEvent(e);
                if (e.type == Event::kNoteOnEvent) { blockHasNoteOrBend = true; }
            }
        }
        for (const TimedBend& b : sortedBends) {
            const int64 at = static_cast<int64>(b.seconds * sr);
            if (at >= pos && at < pos + n) {
                if (b.ctrl >= 0 && b.ctrl < 128) { blockHasControlChange = true; }
                if (b.ctrl == kPitchBend) { blockHasNoteOrBend = true; }
                if (b.channel >= 0 && b.channel < kMidiChannels && b.ctrl >= 0 && b.ctrl < kMidiControllers) {
                    const ParamID pid = midiMap[static_cast<size_t>(b.channel * kMidiControllers + b.ctrl)];
                    if (pid != kNoParamId) {
                        int32 idx = 0;
                        if (IParamValueQueue* q = changes.addParameterData(pid, idx)) {
                            int32 pidx = 0;
                            q->addPoint(static_cast<int32>(at - pos), b.value, pidx);
                        }
                    }
                }
            }
        }
        if (hadControlChange && blockHasNoteOrBend) {
            // Give plug-ins that apply setup messages on the main loop
            // wall-clock settle time before the first note or bend.
            for (int i = 0; i < 20; ++i) { serviceMainThread(0.005, false); }
            hadControlChange = false;
        }
        for (int32 b = 0; b < data.numInputs; ++b) {
            for (int32 c = 0; c < data.inputs[b].numChannels; ++c) {
                if (data.inputs[b].channelBuffers32 && data.inputs[b].channelBuffers32[c]) {
                    std::memset(data.inputs[b].channelBuffers32[c], 0, sizeof(float) * static_cast<size_t>(n));
                }
            }
        }
        for (int32 b = 0; b < data.numOutputs; ++b) {
            for (int32 c = 0; c < data.outputs[b].numChannels; ++c) {
                if (data.outputs[b].channelBuffers32 && data.outputs[b].channelBuffers32[c]) {
                    std::memset(data.outputs[b].channelBuffers32[c], 0, sizeof(float) * static_cast<size_t>(n));
                }
            }
        }
        data.numSamples = n;
        ctx.projectTimeSamples = pos;
        ctx.continousTimeSamples = pos;
        ok = plug.processor->process(data) == kResultOk;
        // Let the plug-in's main-thread callbacks run, as they would in a real host with an event loop.
        serviceMainThread(0.0, true);
        if (ok && data.numOutputs > 0 && data.outputs[0].numChannels > 0) {
            float* l = data.outputs[0].channelBuffers32[0];
            float* r = data.outputs[0].numChannels > 1 ? data.outputs[0].channelBuffers32[1] : l;
            for (int32 i = 0; i < n; ++i) {
                const float v = 0.5f * (l[i] + r[i]);
                mono.push_back(std::isfinite(v) ? v : 0.f);
                peak = std::max(peak, std::fabs(v));
            }
        }
        if (blockHasControlChange) { hadControlChange = true; }
        pos += n;
    }
    plug.processor->setProcessing(false);
    plug.component->setActive(false);
    data.unprepare();
    std::ofstream f(outPath, std::ios::binary);
    f.write(reinterpret_cast<const char*>(mono.data()), static_cast<std::streamsize>(mono.size() * sizeof(float)));
    return ok;
}

std::string esc(const std::string& s)
{
    std::string o; for (char c : s) { if (c == '"' || c == '\\') { o += '\\'; } if (static_cast<unsigned char>(c) >= 0x20) { o += c; } } return o;
}

} // namespace

int main(int argc, char** argv)
{
    if (argc < 3) {
        std::fprintf(stderr, "usage: vst3_pitch_probe <plugin.vst3> <out-dir> [class-index] [--state <file>] [--param-title <title>=<val>]... [all|vst3|mpe|delay|mts|bytes <messages-file>|noteon <tuning-cents> [key]]\n");
        return 2;
    }
    const std::string path = argv[1], outDir = argv[2];
    std::string stateFile;
    std::vector<ParamOverrideSpec> paramOverrideSpecs;
    std::vector<std::string> positional;
    for (int i = 3; i < argc; ++i) {
        const std::string arg = argv[i];
        if (arg == "--state") {
            if (i + 1 >= argc) {
                std::fprintf(stderr, "--state requires a file path\n");
                return 2;
            }
            stateFile = argv[++i];
        } else if (arg == "--param-title") {
            if (i + 1 >= argc) {
                std::fprintf(stderr, "--param-title requires '<title>=<normalized-value>'\n");
                return 2;
            }
            ParamOverrideSpec spec;
            if (!parseParamOverrideSpec(argv[++i], spec)) {
                return 2;
            }
            paramOverrideSpecs.push_back(std::move(spec));
        } else {
            positional.emplace_back(arg);
        }
    }
    const int classIndex = positional.size() > 0 ? std::atoi(positional[0].c_str()) : 0;
    const std::string mode = positional.size() > 1 ? positional[1] : "all";
    HostApplication host;
    PluginContextFactory::instance().setPluginContext(&host);
    int rc = 0;
    {
        Plug plug;
        if (!load(path, plug, classIndex)) { PluginContextFactory::instance().setPluginContext(nullptr); return 1; }
        bool stateLoaded = false;
        if (!stateFile.empty()) {
            if (!applyStateFile(plug, stateFile)) {
                plug.close();
                PluginContextFactory::instance().setPluginContext(nullptr);
                return 1;
            }
            stateLoaded = true;
        }
        std::vector<ResolvedParamOverride> resolvedOverrides;
        if (!resolveAndApplyParamOverrides(plug, paramOverrideSpecs, resolvedOverrides)) {
            plug.close();
            PluginContextFactory::instance().setPluginContext(nullptr);
            return 1;
        }
        std::string json = "{\n";
        json += " \"plugin_path\": \"" + esc(path) + "\",\n \"format\": \"VST3\",\n \"name\": \"" + esc(plug.name)
                + "\",\n \"vendor\": \"" + esc(plug.vendor) + "\",\n \"version\": \"" + esc(plug.version) + "\",\n";
        json += " \"subcategories\": \"" + esc(plug.subcats) + "\",\n \"sdk_version\": \"" + esc(plug.sdk) + "\",\n";
        if (!stateFile.empty()) {
            json += " \"state_file\": \"" + esc(stateFile) + "\",\n \"state_loaded\": " + std::string(stateLoaded ? "true" : "false") + ",\n";
        }
        if (!resolvedOverrides.empty()) {
            json += " \"param_overrides\": [";
            for (size_t i = 0; i < resolvedOverrides.size(); ++i) {
                const auto& ov = resolvedOverrides[i];
                const std::string appliedStr = std::isfinite(ov.appliedValue) ? std::to_string(ov.appliedValue) : "null";
                json += std::string(i ? "," : "") + "\n  {\"title\": \"" + esc(ov.title)
                        + "\", \"param_id\": " + std::to_string(ov.id)
                        + ", \"requested_value\": " + std::to_string(ov.requestedValue)
                        + ", \"applied_value\": " + appliedStr + "}";
            }
            json += "],\n";
        }
        json += " \"event_input_buses\": " + std::to_string(plug.component->getBusCount(kEvent, kInput)) + ",\n";
        json += " \"audio_output_buses\": " + std::to_string(plug.component->getBusCount(kAudio, kOutput)) + ",\n";
        json += " \"parameter_count\": " + std::to_string(plug.controller ? plug.controller->getParameterCount() : -1) + ",\n";
        // Keep interface queries scoped so their IPtr handles are released
        // before plug.close() terminates the plug-in and unloads its module.
        {
            FUnknownPtr<INoteExpressionController> nec(plug.controller);
            json += std::string(" \"has_note_expression_controller\": ") + (nec ? "true" : "false") + ",\n \"note_expressions\": [";
            if (nec) {
                const int32 count = nec->getNoteExpressionCount(0, 0);
                for (int32 i = 0; i < count; ++i) {
                    NoteExpressionTypeInfo info {};
                    if (nec->getNoteExpressionInfo(0, 0, i, info) != kResultOk) { continue; }
                    json += std::string(i ? "," : "") + "\n  {\"type_id\": " + std::to_string(info.typeId) + ", \"title\": \""
                            + esc(Vst::StringConvert::convert(info.title)) + "\", \"min\": " + std::to_string(info.valueDesc.minimum)
                            + ", \"max\": " + std::to_string(info.valueDesc.maximum) + ", \"steps\": " + std::to_string(info.valueDesc.stepCount) + "}";
                }
            }
            json += "],\n";
        }
        {
            FUnknownPtr<IMidiMapping> mm(plug.controller);
            json += std::string(" \"has_midi_mapping\": ") + (mm ? "true" : "false") + ",\n";
            if (mm) {
                ParamID pid = 0;
                const bool pb = mm->getMidiControllerAssignment(0, 0, kPitchBend, pid) == kResultOk;
                json += std::string(" \"pitch_bend_mapped_to_parameter\": ") + (pb ? std::to_string(pid) : "null") + ",\n";
                ParamID q = 0;
                const bool pb2 = mm->getMidiControllerAssignment(0, 2, kPitchBend, q) == kResultOk;
                const bool c101 = mm->getMidiControllerAssignment(0, 0, 101, q) == kResultOk;
                const bool c6 = mm->getMidiControllerAssignment(0, 0, 6, q) == kResultOk;
                json += std::string(" \"pitch_bend_mapped_on_channel_2\": ") + (pb2 ? "true" : "false") + ",\n \"cc101_mapped\": " + (c101 ? "true" : "false") + ",\n \"cc6_mapped\": " + (c6 ? "true" : "false") + ",\n";
            }
        }
        json += " \"sample_rate\": 48000,\n \"tests\": [";
        bool first = true;
        for (int i = 0; i < 20; ++i) { serviceMainThread(0.005, false); }
        const double delayRange = positional.size() > 2 ? std::atof(positional[2].c_str()) : 4800.0;
        const bool delayConfig = positional.size() > 3 && positional[3] == "mcm";
        bool mtsLibrary = false;
        bool mtsMaster = false;
#if defined(__APPLE__)
        // Ask the loader, as ODDSound's client and master code do, so that a library found through DYLD_LIBRARY_PATH counts.
        void* const mtsHandle = dlopen("/Library/Application Support/MTS-ESP/libMTS.dylib", RTLD_NOW);
        mtsLibrary = mtsHandle != nullptr;
#endif
        if (mode == "mts") {
#if defined(MELO_WITH_MTS_ESP)
            // Never displace a master that is already registered.
            if (mtsLibrary && MTS_CanRegisterMaster()) { MTS_RegisterMaster(); mtsMaster = true; }
#endif
            std::fprintf(stderr, "MTS-ESP library present=%d master registered=%d\n", mtsLibrary ? 1 : 0, mtsMaster ? 1 : 0);
        }
        std::vector<Test> all;
        if (mode == "bytes") {
            if (positional.size() < 3) {
                std::fprintf(stderr, "usage: vst3_pitch_probe <plugin.vst3> <out-dir> <class-index> [--state <file>] bytes <messages-file>\n");
                plug.close();
                PluginContextFactory::instance().setPluginContext(nullptr);
                return 2;
            }
            bool opened = false;
            Test bt = bytesTest(positional[2], opened);
            if (!opened) {
                plug.close();
                PluginContextFactory::instance().setPluginContext(nullptr);
                return 2;
            }
            all.push_back(std::move(bt));
        } else if (mode == "noteon") {
            if (positional.size() < 3) {
                std::fprintf(stderr, "usage: vst3_pitch_probe <plugin.vst3> <out-dir> <class-index> [--state <file>] [--param-title <title>=<val>]... noteon <tuning-cents> [key]\n");
                plug.close();
                PluginContextFactory::instance().setPluginContext(nullptr);
                return 2;
            }
            char* end = nullptr;
            const double tuningCents = std::strtod(positional[2].c_str(), &end);
            if (end == positional[2].c_str() || *end != '\0' || !std::isfinite(tuningCents)) {
                std::fprintf(stderr, "invalid noteon tuning cents: %s\n", positional[2].c_str());
                plug.close();
                PluginContextFactory::instance().setPluginContext(nullptr);
                return 2;
            }
            int key = 69;
            if (positional.size() >= 4) {
                char* keyEnd = nullptr;
                const long parsedKey = std::strtol(positional[3].c_str(), &keyEnd, 10);
                if (keyEnd == positional[3].c_str() || *keyEnd != '\0' || parsedKey < 0 || parsedKey > 127) {
                    std::fprintf(stderr, "invalid noteon key (must be 0..127): %s\n", positional[3].c_str());
                    plug.close();
                    PluginContextFactory::instance().setPluginContext(nullptr);
                    return 2;
                }
                key = static_cast<int>(parsedKey);
            }
            all.push_back(noteOnTuningTest(tuningCents, static_cast<int16>(key)));
        } else if (mode == "delay") {
            all = delayTests(delayRange, delayConfig);
        } else if (mode == "mts") {
            all = mtsTests();
        } else {
            all = tests();
        }
        for (const Test& t : all) {
            if (mode == "mpe" && t.name[0] != 'm') { continue; }
            if (mode == "vst3" && t.name[0] != 't') { continue; }
            float peak = 0.f;
            const std::string raw = outDir + "/" + t.name + ".f32";
            const bool ok = render(plug, t, 48000.0, 512, raw, peak, resolvedOverrides);
            json += std::string(first ? "" : ",") + "\n  {\"name\": \"" + t.name + "\", \"what\": \"" + esc(t.what) + "\", \"ok\": "
                    + (ok ? "true" : "false") + ", \"peak\": " + std::to_string(peak) + "}";
            first = false;
            std::fprintf(stderr, "%s ok=%d peak=%g\n", t.name.c_str(), ok ? 1 : 0, peak);
            if (!ok) { rc = 3; }
        }
        json += "]";
        if (mode == "mts") {
            int clients = -1;
#if defined(MELO_WITH_MTS_ESP)
            if (mtsMaster) { clients = MTS_GetNumClients(); MTS_DeregisterMaster(); }
#endif
            json += std::string(",\n \"mts_library_present\": ") + (mtsLibrary ? "true" : "false") + ",\n \"mts_master_registered\": "
                    + (mtsMaster ? "true" : "false") + ",\n \"mts_clients\": " + std::to_string(clients);
        }
        json += "\n}\n";
        std::ofstream(outDir + "/probe.json") << json;
        plug.close();
    }
    PluginContextFactory::instance().setPluginContext(nullptr);
    return rc;
}
