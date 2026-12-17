// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
plugins { id("org.jetbrains.kotlin.multiplatform"); id("com.android.library") }
kotlin {
    jvm()
    androidTarget()
    jvmToolchain(17)
    sourceSets {
        commonTest.dependencies { implementation(kotlin("test")) }
        val jvmAndAndroidMain by creating { dependsOn(commonMain.get()); dependencies { compileOnly("org.json:json:20240303") } }
        jvmMain.dependencies { implementation("org.json:json:20240303") }
        jvmMain.get().dependsOn(jvmAndAndroidMain)
        androidMain.get().dependsOn(jvmAndAndroidMain)
    }
}
android { namespace = "org.melopresto.connection"; compileSdk = 36; defaultConfig { minSdk = 27 }; compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 } }
