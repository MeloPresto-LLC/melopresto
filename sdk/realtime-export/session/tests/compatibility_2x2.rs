// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
#![cfg(feature = "score-tls")]
//! The 2x2 Jammer-by-Score protocol-contract compatibility check described
//! in `docs/RELEASE.md`. This exercises the shared, two-sided
//! `check_compatibility()` negotiation rule across every combination of:
//!
//! - Jammer side: the last stable release's link-protocol version
//!   ([`compat_baseline::LAST_STABLE_LINK_PROTOCOL_VERSION`]) and the
//!   current PR candidate's version (`score_link::LINK_PROTOCOL_VERSION`).
//! - Score side: the minimum link-protocol version this build still
//!   accepts (`score_link::MIN_SUPPORTED_LINK_PROTOCOL_VERSION`) and the
//!   current version (`score_link::LINK_PROTOCOL_VERSION`).
//!
//! This is deliberately a fast, deterministic, fork-safe contract check on
//! plain version numbers, not a binary cross-app smoke test: building and
//! pairing the actual Qt/C++ MeloPresto Score application runs in that
//! project's own release gate instead, so it is not duplicated on every
//! `melopresto` pull request (see `docs/RELEASE.md`).

use melo_realtime_session::compat_baseline::{LAST_STABLE_LINK_PROTOCOL_VERSION, LAST_STABLE_RELEASE_TAG};
use melo_realtime_session::score_link::{
    check_compatibility, VersionCompatibility, LINK_PROTOCOL_VERSION, MIN_SUPPORTED_LINK_PROTOCOL_VERSION,
};

/// One axis of the grid: a Jammer build's link-protocol version.
fn jammer_axis() -> [(&'static str, u16); 2] {
    [
        ("last stable Jammer release baseline", LAST_STABLE_LINK_PROTOCOL_VERSION),
        ("current PR candidate Jammer", LINK_PROTOCOL_VERSION),
    ]
}

/// The other axis: a Score build's link-protocol version.
fn score_axis() -> [(&'static str, u16); 2] {
    [
        ("minimum supported Score protocol version", MIN_SUPPORTED_LINK_PROTOCOL_VERSION),
        ("current Score protocol version", LINK_PROTOCOL_VERSION),
    ]
}

#[test]
fn every_cell_of_the_2x2_grid_is_compatible() {
    for (jammer_label, jammer_version) in jammer_axis() {
        for (score_label, score_version) in score_axis() {
            let result = check_compatibility(jammer_version, score_version);
            assert_eq!(
                result,
                VersionCompatibility::Compatible,
                "{jammer_label} (v{jammer_version}) against {score_label} (v{score_version}) \
                 must negotiate as compatible, got {result:?}. If this fails after a deliberate \
                 link-protocol bump, update docs/RELEASE.md's compatibility window and, once the \
                 new version has shipped in a signed stable tag, compat_baseline.rs."
            );
        }
    }
}

#[test]
fn recorded_baseline_tag_is_non_empty() {
    assert!(
        !LAST_STABLE_RELEASE_TAG.trim().is_empty(),
        "compat_baseline::LAST_STABLE_RELEASE_TAG must name the last signed stable tag"
    );
}
