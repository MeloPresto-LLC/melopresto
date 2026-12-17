// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

#include <dlfcn.h>

#include <chrono>
#include <cmath>
#include <iostream>
#include <stdexcept>
#include <thread>

template <typename Function>
Function symbol(void* library, char const* name) {
    auto function = reinterpret_cast<Function>(dlsym(library, name));
    if (function == nullptr) {
        throw std::runtime_error(name);
    }
    return function;
}

int main(int argc, char** argv) {
    if (argc != 2) {
        std::cerr << "usage: " << argv[0] << " LIBMTS\n";
        return 2;
    }
    void* library = dlopen(argv[1], RTLD_NOW);
    if (library == nullptr) {
        std::cerr << dlerror() << '\n';
        return 2;
    }
    try {
        auto register_client = symbol<void (*)()>(library, "MTS_RegisterClient");
        auto deregister_client = symbol<void (*)()>(library, "MTS_DeregisterClient");
        auto has_master = symbol<bool (*)()>(library, "MTS_HasMaster");
        auto tuning = symbol<double const* (*)()>(library, "MTS_GetTuningTable");
        register_client();
        double const* frequencies = tuning();
        bool saw_initial = false;
        bool saw_retuned = false;
        for (int sample = 0; sample != 100; sample += 1) {
            double const frequency = frequencies[69];
            std::cout << "sample=" << sample << " master=" << has_master()
                      << " note69=" << frequency << '\n';
            saw_initial = saw_initial || std::abs(frequency - 440.0) < 0.01;
            saw_retuned = saw_retuned || std::abs(frequency - 452.892984) < 0.01;
            std::this_thread::sleep_for(std::chrono::milliseconds(100));
        }
        deregister_client();
        dlclose(library);
        if (!saw_initial || !saw_retuned) {
            std::cerr << "client did not observe both tuning states\n";
            return 4;
        }
        std::cout << "client_observed_live_retune\n";
    } catch (std::exception const& error) {
        std::cerr << "missing MTS-ESP symbol: " << error.what() << '\n';
        return 2;
    }
}
