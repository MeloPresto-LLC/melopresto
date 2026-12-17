// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0

#include <dlfcn.h>

#include <chrono>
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
        auto has_master = symbol<bool (*)()>(library, "MTS_HasMaster");
        auto register_master = symbol<void (*)(void*)>(library, "MTS_RegisterMaster");
        auto deregister_master = symbol<void (*)()>(library, "MTS_DeregisterMaster");
        auto set_note = symbol<void (*)(double, char)>(library, "MTS_SetNoteTuning");
        auto set_name = symbol<void (*)(char const*)>(library, "MTS_SetScaleName");
        auto clients = symbol<int (*)()>(library, "MTS_GetNumClients");
        if (has_master()) {
            std::cerr << "another MTS-ESP master is already registered\n";
            return 3;
        }
        register_master(nullptr);
        set_name("MeloPresto MTS-ESP interoperability");
        set_note(440.0, 69);
        std::cout << "master_registered clients=" << clients() << " note69=440\n";
        std::this_thread::sleep_for(std::chrono::seconds(5));
        set_note(452.892984, 69);
        std::cout << "retuned clients=" << clients() << " note69=452.892984\n";
        std::this_thread::sleep_for(std::chrono::seconds(8));
        deregister_master();
        std::cout << "master_deregistered\n";
        dlclose(library);
    } catch (std::exception const& error) {
        std::cerr << "missing MTS-ESP symbol: " << error.what() << '\n';
        return 2;
    }
}
