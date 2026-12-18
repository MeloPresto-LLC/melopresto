<!-- SPDX-FileCopyrightText: 2026 MeloPresto LLC -->
<!-- SPDX-License-Identifier: CC-BY-4.0 -->
## Summary

<!-- What does this change, and why? -->

Closes #

## Test plan

<!-- How did you verify this change? List commands you ran and their result. -->

- [ ] `cd Libraries/melo && cargo test --workspace --locked` (if Rust changed)
- [ ] `tools/check_split_readiness.sh` (if Kernel/SDK split or license boundaries changed)
- [ ] Other:

## Checklist

- [ ] Every commit is signed off (`git commit -s`) per [`CONTRIBUTING.md`](../CONTRIBUTING.md#developer-certificate-of-origin-dco).
- [ ] This change follows [`Code_Architecture_Rules.md`](../Code_Architecture_Rules.md) if it touches the Kernel/SDK boundary.
- [ ] This change updates [`docs/RELEASE.md`](../docs/RELEASE.md) if it changes the Jammer/Score link protocol, branching, or release channels.
- [ ] New or changed files carry the correct SPDX license header for their layer (MPL-2.0 Kernel, Apache-2.0 SDK/app, CC-BY-4.0 docs).
