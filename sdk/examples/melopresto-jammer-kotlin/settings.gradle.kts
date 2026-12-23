// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        mavenCentral()
    }
}

rootProject.name = "melopresto-jammer-kotlin"
include(":app")
include(":aap-host")
// MeloPresto Synth, the AAP plug-in that ships inside MeloPresto Jammer's package.
include(":synth-plugin")

// The first-run age gate, shared with the Jammer Shujaa desktop build.
include(":age-gate")

include(":connection")
project(":connection").projectDir = file("../../apps/jammer-shujaa/connection")
