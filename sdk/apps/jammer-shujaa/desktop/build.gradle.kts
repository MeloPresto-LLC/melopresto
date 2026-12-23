// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
import org.jetbrains.compose.desktop.application.dsl.TargetFormat
plugins { id("org.jetbrains.kotlin.multiplatform"); id("org.jetbrains.kotlin.plugin.compose"); id("org.jetbrains.compose") }
kotlin {
    jvm("desktop")
    jvmToolchain(17)
    sourceSets {
        commonMain.dependencies { implementation(project(":connection")); implementation(project(":age-gate")) }
        val desktopMain by getting {
            dependencies { implementation(compose.desktop.currentOs); implementation(compose.material3); implementation("net.java.dev.jna:jna:5.19.1"); implementation("org.json:json:20240303"); implementation("org.jmdns:jmdns:3.6.2") }
        }
        commonTest.dependencies { implementation(kotlin("test")) }
        @OptIn(org.jetbrains.compose.ExperimentalComposeLibrary::class)
        getByName("desktopTest").dependencies { implementation(compose.uiTest) }
    }
}
// Apple's age-range entitlement needs a provisioning profile that grants it: macOS stops an
// app that carries it without one. Both variables sign the app and add it; with neither,
// the app is signed ad hoc, macOS shares no age range and the app asks for the birth month.
val macSigningIdentity=System.getenv("SHUJAA_MAC_SIGNING_IDENTITY")
val macProvisioningProfile=System.getenv("SHUJAA_MAC_PROVISIONING_PROFILE")
require((macSigningIdentity==null)==(macProvisioningProfile==null)) {"Set both SHUJAA_MAC_SIGNING_IDENTITY and SHUJAA_MAC_PROVISIONING_PROFILE, or neither"}
val macBundleId="org.melopresto.shujaa"
val macEntitlements=layout.buildDirectory.file("generated/macos/entitlements.plist")
val writeMacEntitlements=tasks.register<Exec>("writeMacEntitlements") {
    onlyIf {macProvisioningProfile!=null}
    workingDir(rootProject.projectDir.resolve("../../.."))
    commandLine(System.getenv("SHUJAA_PYTHON") ?: "python3","tools/write_shujaa_mac_entitlements.py","--profile",macProvisioningProfile ?: "","--bundle-id",macBundleId,"--output",macEntitlements.get().asFile.absolutePath)
}
// Compose passes a profile to jpackage in an option that the Java 17 kit does not have, so the
// profile and the entitlements go into the finished, signed app here, before any disk image.
tasks.matching {it.name=="createDistributable"}.configureEach {
    if(macSigningIdentity!=null)doLast {
        val app=layout.buildDirectory.dir("compose/binaries/main/app/Jammer Shujaa.app").get().asFile
        file(macProvisioningProfile!!).copyTo(app.resolve("Contents/embedded.provisionprofile"),overwrite=true)
        exec {commandLine("codesign","--force","--options","runtime","--timestamp","--entitlements",macEntitlements.get().asFile.absolutePath,"--sign",macSigningIdentity,app.absolutePath)}
        exec {commandLine("codesign","--verify","--deep","--strict",app.absolutePath)}
    }
}
compose.desktop {
    application {
        mainClass = "org.melopresto.shujaa.MainKt"
        nativeDistributions { targetFormats(TargetFormat.Dmg); packageName="Jammer Shujaa"; packageVersion="1.0.0"; modules("java.desktop","java.logging","java.net.http","jdk.unsupported"); appResourcesRootDir.set(layout.buildDirectory.dir("generated/appResources")); macOS {
            bundleID=macBundleId; minimumSystemVersion="11.0"; appCategory="public.app-category.music"
            if(macSigningIdentity!=null) {
                signing {sign.set(true);identity.set(macSigningIdentity)}
            }
        } }
    }
}

val rustWorkspace=rootProject.projectDir.resolve("../../../Libraries/melo")
val writeRuntimeInventory=tasks.register("writeRuntimeInventory") {
    val destination=layout.buildDirectory.file("runtime-inventory.json")
    outputs.file(destination)
    // Resolve every run so changed dependency metadata cannot leave stale notices.
    outputs.upToDateWhen {false}
    doLast {
        val records=configurations.getByName("desktopRuntimeClasspath").resolvedConfiguration.resolvedArtifacts.map {
            mapOf("group" to it.moduleVersion.id.group,"name" to it.moduleVersion.id.name,"version" to it.moduleVersion.id.version,"file" to it.file.absolutePath)
        }
        destination.get().asFile.apply {parentFile.mkdirs();writeText(groovy.json.JsonOutput.toJson(records))}
    }
}
val stageNotices=tasks.register<Exec>("stageNotices") {
    dependsOn(writeRuntimeInventory)
    workingDir(rootProject.projectDir.resolve("../../.."))
    commandLine(System.getenv("SHUJAA_PYTHON") ?: "python3","tools/stage_shujaa_notices.py","--jvm-inventory",layout.buildDirectory.file("runtime-inventory.json").get().asFile.absolutePath,"--output",layout.buildDirectory.dir("generated/appResources/common/notices").get().asFile.absolutePath)
}
val bundledInstrument=tasks.register<Exec>("bundledInstrument") {
    workingDir(rootProject.projectDir.resolve("../../.."))
    commandLine("bash","tools/build_shujaa_instrument.sh")
}
val stageBundledInstrument=tasks.register<Sync>("stageBundledInstrument") {
    dependsOn(bundledInstrument)
    from(rustWorkspace.resolve("target/melo-synth-vst3/build/VST3/Release/MeloPresto Synth.vst3")) {into("MeloPresto Synth.vst3")}
    into(layout.buildDirectory.dir("generated/appResources/macos-arm64/instruments"))
}
tasks.matching {it.name=="createDistributable" || it.name=="prepareAppResources"}.configureEach {dependsOn(stageBundledInstrument,stageNotices,writeMacEntitlements)}
tasks.register<Test>("boundedBackingImportTest") {
    val tests=kotlin.targets.getByName("desktop").compilations.getByName("test")
    dependsOn("desktopTestClasses")
    testClassesDirs=tests.output.classesDirs
    classpath=tests.output.allOutputs+checkNotNull(tests.runtimeDependencyFiles)
    filter {includeTestsMatching("org.melopresto.shujaa.BackingImportTest")}
    maxHeapSize="64m"
}
val nativeForTests=tasks.register<Exec>("nativeForTests") {
    workingDir(rustWorkspace)
    commandLine("cargo","build","-p","jammer-shujaa-bindings","--locked","--offline")
}
tasks.register<Test>("boundedRecordingIndexTest") {
    val tests=kotlin.targets.getByName("desktop").compilations.getByName("test")
    dependsOn("desktopTestClasses")
    testClassesDirs=tests.output.classesDirs
    classpath=tests.output.allOutputs+checkNotNull(tests.runtimeDependencyFiles)
    filter {includeTestsMatching("org.melopresto.shujaa.LargeRecordingTest")}
    maxHeapSize="64m"
}
tasks.withType<Test>().configureEach {
    dependsOn(nativeForTests)
    systemProperty("uniffi.component.jammer_shujaa_bindings.libraryOverride",rustWorkspace.resolve("target/debug/${System.mapLibraryName("jammer_shujaa_bindings")}").absolutePath)
}

val nativeAudioForTests=tasks.register<Exec>("nativeAudioForTests") {
    workingDir(rootProject.projectDir.resolve("../../.."))
    commandLine("bash","tools/build_shujaa_audio.sh","--offline")
}
val nativeRuntime=tasks.register<Exec>("nativeRuntime") {
    workingDir(rustWorkspace)
    commandLine("cargo","build","--release","-p","jammer-shujaa-bindings","-p","melo-audio-output","--locked","--offline")
}
val ageRangeHelper=tasks.register<Exec>("ageRangeHelper") {
    val source=file("macos/AgeRange.swift")
    val library=layout.buildDirectory.file("age-range/${System.mapLibraryName("melo_age_range")}")
    val target=if(System.getProperty("os.arch")=="aarch64")"arm64" else "x86_64"
    onlyIf {System.getProperty("os.name").startsWith("Mac")}
    inputs.file(source);outputs.file(library)
    commandLine("xcrun","--sdk","macosx","swiftc","-O","-emit-library","-parse-as-library","-module-name","MeloAgeRange","-target","$target-apple-macosx11.0","-Xlinker","-install_name","-Xlinker","@rpath/${library.get().asFile.name}",source.absolutePath,"-o",library.get().asFile.absolutePath)
}
val stageNativeRuntime=tasks.register<Copy>("stageNativeRuntime") {
    dependsOn(nativeRuntime,nativeAudioForTests)
    from(ageRangeHelper)
    from(rustWorkspace.resolve("target/release/${System.mapLibraryName("jammer_shujaa_bindings")}"))
    from(rustWorkspace.resolve("target/release/${System.mapLibraryName("melo_audio_output")}"))
    from(rootProject.projectDir.resolve("build/vst3-host/lib/Release/${System.mapLibraryName("melo_vst3_host")}"))
    from(rootProject.projectDir.resolve("build/vst3-host/lib/Release/${System.mapLibraryName("melo_clap_host")}"))
    into(layout.buildDirectory.dir("generated/runtime/native/${System.getProperty("os.arch")}"))
}
kotlin.sourceSets.getByName("desktopMain").resources.srcDir(layout.buildDirectory.dir("generated/runtime"))
// The synthesizer profiles travel as one JSON array that the Rust renderer reads.
val stageReceiverProfiles=tasks.register("stageReceiverProfiles") {
    val source=rootProject.projectDir.resolve("../../realtime-export/profiles")
    val target=layout.buildDirectory.file("generated/runtime/receiver-profiles.json")
    inputs.dir(source)
    outputs.file(target)
    doLast {
        val profiles=source.listFiles {file->file.extension=="json" && file.name!="schema.json"}!!.sortedBy {it.name}
        target.get().asFile.apply {parentFile.mkdirs()}.writeText(profiles.joinToString(",\n","[\n","\n]\n") {it.readText().trim()})
    }
}
tasks.matching {it.name=="desktopProcessResources"}.configureEach {dependsOn(stageNativeRuntime,stageReceiverProfiles)}
tasks.withType<Test>().configureEach {
    dependsOn(nativeAudioForTests)
    systemProperty("shujaa.hostLibrary",rootProject.projectDir.resolve("build/vst3-host/lib/Release/${System.mapLibraryName("melo_vst3_host")}").absolutePath)
    systemProperty("shujaa.testPlugin",System.getenv("MELO_TEST_VST3") ?: "${System.getProperty("user.home")}/Library/Audio/Plug-Ins/VST3/MeloPresto Synth.vst3")
    systemProperty("shujaa.expectFullProfile",System.getenv("SHUJAA_EXPECT_FULL_PROFILE") ?: "0")
    systemProperty("shujaa.backingFixture",rustWorkspace.resolve("../../sdk/audio/output/tests/fixtures/backing-tones.ogg").absolutePath)
    System.getenv("SHUJAA_SCREEN_EVIDENCE")?.let {systemProperty("shujaa.screenEvidence",it)}
    System.getenv("SHUJAA_AUDIO_EVIDENCE")?.let {systemProperty("shujaa.audioEvidence",it)}
}

tasks.register<JavaExec>("phoneAcceptanceHost") {
    dependsOn("desktopMainClasses",nativeForTests)
    val compilation=kotlin.targets.getByName("desktop").compilations.getByName("main")
    classpath(compilation.output.allOutputs,compilation.runtimeDependencyFiles)
    mainClass.set("org.melopresto.shujaa.session.PhoneAcceptanceHostKt")
    systemProperty("uniffi.component.jammer_shujaa_bindings.libraryOverride",rustWorkspace.resolve("target/debug/${System.mapLibraryName("jammer_shujaa_bindings")}").absolutePath)
}

tasks.register<JavaExec>("runDevelopment") {
    dependsOn("desktopMainClasses",nativeForTests,nativeAudioForTests)
    val compilation=kotlin.targets.getByName("desktop").compilations.getByName("main")
    classpath(compilation.output.allOutputs,compilation.runtimeDependencyFiles)
    mainClass.set("org.melopresto.shujaa.MainKt")
    systemProperty("shujaa.nativeDir",rustWorkspace.resolve("target/debug").absolutePath)
    systemProperty("shujaa.hostLibrary",rootProject.projectDir.resolve("build/vst3-host/lib/Release/${System.mapLibraryName("melo_vst3_host")}").absolutePath)
}
tasks.register<JavaExec>("audioDeviceAcceptance") {
    dependsOn("desktopMainClasses")
    val compilation=kotlin.targets.getByName("desktop").compilations.getByName("main")
    classpath(compilation.output.allOutputs,compilation.runtimeDependencyFiles)
    mainClass.set("org.melopresto.shujaa.audio.AudioDeviceAcceptanceKt")
}
