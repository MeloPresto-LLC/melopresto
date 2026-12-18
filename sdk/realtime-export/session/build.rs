// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
use std::{env, path::PathBuf, process::Command};

fn main() {
    if env::var("CARGO_CFG_TARGET_OS").as_deref() != Ok("ios")
        || env::var_os("CARGO_FEATURE_SCORE_TLS").is_none()
    {
        return;
    }
    let source = "src/score_tls/AppleClient.swift";
    println!("cargo:rerun-if-changed={source}");
    println!("cargo:rerun-if-env-changed=IPHONEOS_DEPLOYMENT_TARGET");
    let target = env::var("TARGET").unwrap();
    let simulator = target.ends_with("-sim") || target.starts_with("x86_64");
    let sdk = if simulator {
        "iphonesimulator"
    } else {
        "iphoneos"
    };
    let arch = if target.starts_with("x86_64") {
        "x86_64"
    } else {
        "arm64"
    };
    let suffix = if simulator { "-simulator" } else { "" };
    let version = env::var("IPHONEOS_DEPLOYMENT_TARGET").unwrap_or_else(|_| "16.0".into());
    let triple = format!("{arch}-apple-ios{version}{suffix}");
    let out = PathBuf::from(env::var_os("OUT_DIR").unwrap());
    let status = Command::new("xcrun")
        .args([
            "--sdk",
            sdk,
            "swiftc",
            "-target",
            &triple,
            "-O",
            "-parse-as-library",
            "-module-name",
            "ScoreAppleTLS",
            "-emit-library",
            "-static",
            source,
            "-o",
        ])
        .arg(out.join("libScoreAppleTLS.a"))
        .status()
        .expect("run Apple Swift compiler");
    assert!(
        status.success(),
        "building Score Network.framework transport"
    );
    println!("cargo:rustc-link-search=native={}", out.display());
    println!("cargo:rustc-link-lib=static=ScoreAppleTLS");
    println!("cargo:rustc-link-lib=framework=Network");
    println!("cargo:rustc-link-lib=framework=Security");
    println!("cargo:rustc-link-lib=framework=Foundation");
}
