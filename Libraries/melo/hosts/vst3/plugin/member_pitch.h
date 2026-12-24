// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
#pragma once

#include "pluginterfaces/vst/ivstmidicontrollers.h"
#include "public.sdk/source/vst/vstparameters.h"
#include "pluginterfaces/base/ustring.h"
#include <cstdio>

namespace member_pitch {
using namespace Steinberg;
using namespace Steinberg::Vst;

// Bus zero, lower zone. Leave the manager channel to native host controls.
// The transport parameters are transient and never part of a sound preset.
constexpr ParamID base = 0x4d500000;
inline bool isWheel(ParamID id) { return id > base && id < base + 16; }

inline void addParameters(ParameterContainer& parameters)
{
    for (int16 channel = 1; channel < 16; ++channel) {
        char name[48];
        std::snprintf(name, sizeof(name), "MPE pitch channel %d", channel + 1);
        String128 title {};
        UString(title, 128).fromAscii(name);
        parameters.addParameter(title, nullptr, 0, 8192.0 / 16383.0,
                                ParameterInfo::kCanAutomate, base + channel);
    }
}

inline tresult assign(int32 bus, int16 channel, CtrlNumber cc, ParamID& id)
{
    if (bus != 0 || channel < 1 || channel > 15 || cc != kPitchBend)
        return kResultFalse;
    id = base + channel;
    return kResultTrue;
}
} // namespace member_pitch
