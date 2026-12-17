# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0

CC ?= cc
CFLAGS ?= -O2 -Wall -Wextra -Werror -std=c11
PKG_CONFIG ?= pkg-config

jack_midi_capture: jack_midi_capture.c
	$(CC) $(CFLAGS) $$($(PKG_CONFIG) --cflags jack sndfile) $< -o $@ $$($(PKG_CONFIG) --libs jack sndfile)

JS80P_SOURCE ?=

js80p_source_receiver: js80p_source_receiver.cpp
	@test -n "$(JS80P_SOURCE)" || (echo "set JS80P_SOURCE to a JS80P source checkout" >&2; exit 2)
	/usr/bin/g++ -O3 -ffast-math -std=c++17 -w \
		-DJS80P_VERSION_STR=interop -DJS80P_VERSION_INT=40101 \
		-DJS80P_TARGET_PLATFORM=macos -DJS80P_INSTRUCTION_SET=native \
		-I$(JS80P_SOURCE)/lib -I$(JS80P_SOURCE)/src \
		$$($(PKG_CONFIG) --cflags sndfile) $< -o $@ $$($(PKG_CONFIG) --libs sndfile)

AM_MIDI2_SOURCE ?=

am_ump_decode: am_ump_decode.cpp
	@test -n "$(AM_MIDI2_SOURCE)" || (echo "set AM_MIDI2_SOURCE to an AM_MIDI2.0Lib source checkout" >&2; exit 2)
	/usr/bin/g++ -O2 -std=c++17 -Wall -Wextra -Werror -Wno-deprecated-declarations \
		-I$(AM_MIDI2_SOURCE)/include $< -o $@ $(AM_MIDI2_SOURCE)/build-codex/liblibmidi2.a

UAPMD_SOURCE ?=

uapmd_umppi_decode: uapmd_umppi_decode.cpp
	@test -n "$(UAPMD_SOURCE)" || (echo "set UAPMD_SOURCE to a UAPMD source checkout" >&2; exit 2)
	/usr/bin/g++ -O2 -std=c++20 -Wall -Wextra -Werror \
		-I$(UAPMD_SOURCE)/build-codex/_deps/midicci-src/include $< -o $@

mts_esp_master: mts_esp_master.cpp
	/usr/bin/g++ -O2 -std=c++17 -Wall -Wextra -Werror $< -o $@

mts_esp_client: mts_esp_client.cpp
	/usr/bin/g++ -O2 -std=c++17 -Wall -Wextra -Werror $< -o $@
