// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
pluginManagement { repositories { google(); mavenCentral(); gradlePluginPortal() } }
dependencyResolutionManagement { repositories { google(); mavenCentral() } }
rootProject.name = "jammer-shujaa"
include(":connection", ":desktop", ":age-gate")
project(":age-gate").projectDir = file("../../examples/melopresto-jammer-kotlin/age-gate")
