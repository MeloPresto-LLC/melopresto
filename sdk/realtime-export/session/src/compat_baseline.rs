// SPDX-FileCopyrightText: 2026 Jim Plamondon
// SPDX-License-Identifier: Apache-2.0
//! The frozen "last stable release" side of the 2x2 Jammer-by-Score
//! compatibility contract (see `docs/RELEASE.md`). Everything else the
//! contract check needs — the current link-protocol version and the
//! minimum version this build still accepts — is read live from
//! [`crate::score_link`]; only the stable baseline has to be recorded here,
//! because it describes a release that already shipped and cannot be
//! recomputed from the working tree.
//!
//! Update both constants together, and only when `release/1.0` cuts a new
//! signed stable tag (never for a prerelease or store-submission tag): set
//! them to the tag just cut and to that tag's
//! [`crate::score_link::LINK_PROTOCOL_VERSION`]. Leaving them pointed at an
//! older stable tag keeps the 2x2 check honest about what is actually
//! installed in the field; advancing them early would make the check
//! compare the candidate against itself.

/// The most recent signed stable release tag this baseline reflects.
pub const LAST_STABLE_RELEASE_TAG: &str = "jammer/v1.0.0";

/// `LINK_PROTOCOL_VERSION` as it shipped in [`LAST_STABLE_RELEASE_TAG`].
pub const LAST_STABLE_LINK_PROTOCOL_VERSION: u16 = 1;

#[cfg(test)]
mod tests {
    use super::*;
    use crate::score_link::LINK_PROTOCOL_VERSION;

    #[test]
    fn baseline_tag_is_recorded_and_not_ahead_of_the_working_tree() {
        assert!(!LAST_STABLE_RELEASE_TAG.is_empty());
        assert!(
            LAST_STABLE_LINK_PROTOCOL_VERSION <= LINK_PROTOCOL_VERSION,
            "the stable baseline must never be newer than the candidate build"
        );
    }
}
