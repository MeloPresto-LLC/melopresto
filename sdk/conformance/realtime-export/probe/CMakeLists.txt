# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
cmake_minimum_required(VERSION 3.25)
project(MeloPrestoVst3PitchProbe VERSION 1.0.0 LANGUAGES C CXX)
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

option(MELO_BUILD_VST3_PROBE "Build the VST3 pitch probe" ${APPLE})

if(MELO_BUILD_VST3_PROBE)
  if(NOT EXISTS "${MELO_VST3_SDK}/CMakeLists.txt")
    message(FATAL_ERROR "MELO_VST3_SDK must point to the pinned VST3 SDK")
  endif()
  set(SMTG_ENABLE_VST3_PLUGIN_EXAMPLES OFF CACHE BOOL "" FORCE)
  set(SMTG_ENABLE_VSTGUI_SUPPORT OFF CACHE BOOL "" FORCE)
  set(SMTG_ENABLE_VST3_HOSTING_EXAMPLES OFF CACHE BOOL "" FORCE)
  set(SMTG_CREATE_PLUGIN_LINK OFF CACHE BOOL "" FORCE)
  set(SMTG_RUN_VST_VALIDATOR OFF CACHE BOOL "" FORCE)
  set(vst3sdk_SOURCE_DIR "${MELO_VST3_SDK}")
  add_subdirectory("${MELO_VST3_SDK}" "vst3sdk" EXCLUDE_FROM_ALL)
  smtg_enable_vst3_sdk()
  if(APPLE)
    set(module_loader "${MELO_VST3_SDK}/public.sdk/source/vst/hosting/module_mac.mm")
    set_source_files_properties("${module_loader}" PROPERTIES COMPILE_FLAGS "-fobjc-arc")
  elseif(WIN32)
    set(module_loader "${MELO_VST3_SDK}/public.sdk/source/vst/hosting/module_win32.cpp")
  else()
    set(module_loader "${MELO_VST3_SDK}/public.sdk/source/vst/hosting/module_linux.cpp")
  endif()
  add_executable(vst3_pitch_probe vst3_pitch_probe.cpp
    "${MELO_VST3_SDK}/public.sdk/source/vst/hosting/plugprovider.cpp"
    "${MELO_VST3_SDK}/public.sdk/source/common/memorystream.cpp"
    "${module_loader}")
  target_link_libraries(vst3_pitch_probe PRIVATE sdk_hosting base pluginterfaces)
  if(APPLE)
    target_link_libraries(vst3_pitch_probe PRIVATE "-framework CoreFoundation" "-framework Foundation" "-framework Cocoa")
  elseif(WIN32)
    target_link_libraries(vst3_pitch_probe PRIVATE user32)
  else()
    find_package(Threads REQUIRED)
    target_link_libraries(vst3_pitch_probe PRIVATE ${CMAKE_DL_LIBS} Threads::Threads)
  endif()
  set_target_properties(vst3_pitch_probe PROPERTIES
    RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/bin/Release"
    RUNTIME_OUTPUT_DIRECTORY_RELEASE "${CMAKE_BINARY_DIR}/bin/Release"
  )
  # MTS-ESP (ODDSound's shared tuning table): with its sources at hand the VST3
  # probe can register as the master and set the table (mode "mts").
  if(EXISTS "${MELO_MTS_ESP_SDK}/Master/libMTSMaster.cpp")
    target_sources(vst3_pitch_probe PRIVATE "${MELO_MTS_ESP_SDK}/Master/libMTSMaster.cpp")
    target_include_directories(vst3_pitch_probe PRIVATE "${MELO_MTS_ESP_SDK}/Master")
    target_compile_definitions(vst3_pitch_probe PRIVATE MELO_WITH_MTS_ESP)
  endif()
endif()

# The CLAP probe needs only the CLAP headers and builds on macOS, Linux, and Windows.
if(EXISTS "${MELO_CLAP_SDK}/include/clap/clap.h")
  add_executable(clap_pitch_probe clap_pitch_probe.cpp)
  target_include_directories(clap_pitch_probe PRIVATE "${MELO_CLAP_SDK}/include")
  if(APPLE)
    target_link_libraries(clap_pitch_probe PRIVATE "-framework CoreFoundation")
  elseif(WIN32)
    target_link_libraries(clap_pitch_probe PRIVATE user32)
  else()
    find_package(Threads REQUIRED)
    target_link_libraries(clap_pitch_probe PRIVATE ${CMAKE_DL_LIBS} Threads::Threads)
  endif()
  set_target_properties(clap_pitch_probe PROPERTIES
    RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}/bin/Release"
    RUNTIME_OUTPUT_DIRECTORY_RELEASE "${CMAKE_BINARY_DIR}/bin/Release"
  )
elseif(NOT MELO_BUILD_VST3_PROBE)
  message(FATAL_ERROR "MELO_CLAP_SDK must point to the pinned CLAP headers (missing include/clap/clap.h)")
endif()
