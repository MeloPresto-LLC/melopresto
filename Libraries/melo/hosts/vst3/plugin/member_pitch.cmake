# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
# Keep desktop MIDI transport out of the engines used by mobile hosts.
function(add_member_pitch target)
    set(source "${CMAKE_CURRENT_FUNCTION_LIST_DIR}/member_pitch.rs")
    set(object "${CMAKE_CURRENT_BINARY_DIR}/member_pitch${CMAKE_CXX_OUTPUT_EXTENSION}")
    add_custom_command(OUTPUT "${object}"
        COMMAND rustc --edition 2021 --crate-type lib --emit=obj -O -C panic=abort
                -C relocation-model=pic "${source}" -o "${object}"
        DEPENDS "${source}" VERBATIM)
    target_sources(${target} PRIVATE "${object}")
endfunction()
