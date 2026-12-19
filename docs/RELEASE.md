<!-- SPDX-FileCopyrightText: 2026 MeloPresto LLC -->
<!-- SPDX-License-Identifier: CC-BY-4.0 -->
# Release process

This document is the single source of truth for how MeloPresto™ cuts, tags,
publishes and verifies releases of the Rust Kernel, SDK and Jammer apps in
this repository. The MeloPresto Score application has its own source,
version and release process in
[`MeloPresto-LLC/melopresto-score`](https://github.com/MeloPresto-LLC/melopresto-score);
this document only describes the protocol-contract boundary between the two
projects, not Score's own release mechanics.

## Branching

- **`main`** is active development. Every merged pull request lands here
  first.
- **`release/<major>.<minor>`** branches (starting with `release/1.0`, cut
  from `main` for the initial store release) are supported release
  branches. Only fixes that a maintainer backports from `main` — security
  fixes, store-rejection fixes, crash fixes — land on a release branch,
  via its own pull request. Release branches are not rebased and do not
  receive new features.
- A new `release/<major>.<minor>` branch is cut only when the previous one
  stops receiving fixes (a new minor line supersedes it) or a breaking
  change forces a new major line. Until `release/1.1` exists, `release/1.0`
  is the only supported release branch.

## Versioning and tags

MeloPresto follows [SemVer 2.0.0](https://semver.org/). `MUSIC_SYSTEM_VERSION`
at the repository root holds the `major.minor` that the Rust Kernel, SDK and
every Jammer platform build must agree on; `tools/check-music-system-version`
enforces that agreement in CI (see `.github/workflows/checks.yml`).

- **Release tags** are annotated, signed Git tags of the form
  `jammer/v<major>.<minor>.<patch>` (e.g. `jammer/v1.0.0`), created with
  `git tag -s jammer/vX.Y.Z -m "..."` from a commit on a `release/<major>.<minor>`
  branch. A tag's signature is how anyone — a contributor, a store review
  team, or CI — verifies the tag was cut by an authorized maintainer and not
  forged or altered after the fact; verify locally with `git tag -v
  jammer/vX.Y.Z` or check GitHub's "Verified" badge on the tag.
- **Prerelease tags** add a SemVer prerelease suffix,
  `jammer/v<major>.<minor>.<patch>-rc.<n>` (e.g. `jammer/v1.0.0-rc.1`), for
  release-candidate builds cut from a `release/<major>.<minor>` branch before
  it is declared stable.
- **Store-submission tags** record the build actually submitted to a given
  app store using SemVer build metadata, `jammer/v<major>.<minor>.<patch>+<platform>.<build>`
  (e.g. `jammer/v1.0.0+ios.3`, `jammer/v1.0.0+android.7`). Build metadata does
  not affect version precedence; it exists so a specific App Store Connect
  or Play Console submission can be traced back to an exact commit even when
  a store requires several build-number bumps against the same marketing
  version.

## GitHub Release channels

Every release tag gets a GitHub Release. Each release is published in
exactly one channel:

- **`stable`** — a release-tag (`jammer/v<major>.<minor>.<patch>`, no
  prerelease suffix) GitHub Release, published with the "Set as the latest
  release" option and the "prerelease" flag unchecked. This is what
  `MUSIC_SYSTEM_VERSION` and store listings track as the shipping version.
- **`prerelease`** — a prerelease-tag GitHub Release (`-rc.<n>` suffix) or a
  store-submission tag awaiting store review, published with GitHub's
  "prerelease" flag checked. Prereleases never carry the "latest release"
  marker.

**"Last stable build" per product and platform** means: the most recent
`stable`-channel GitHub Release for that product, together with the most
recent store-submission tag for that platform whose `major.minor.patch`
matches that stable release. For Jammer this is evaluated per platform
(iOS, Android) independently, since store review timelines differ; for
MeloPresto Score, the equivalent "last stable build" is defined in
`melopresto-score`'s own release documentation.

## 2x2 Jammer-by-Score compatibility contract

Jammer and MeloPresto Score negotiate a private link protocol (see
[`score_link`](../sdk/realtime-export/session/src/score_link.rs)) independent
of MIDI-CI and of the `MUSIC_SYSTEM_VERSION` major.minor. Each side's
`LINK_PROTOCOL_VERSION` and `MIN_SUPPORTED_LINK_PROTOCOL_VERSION` decide
whether a pairing is accepted via the existing, two-sided
`check_compatibility()`.

To catch a protocol regression before it reaches either store, every pull
request that touches protocol or Kernel code (`Libraries/melo/**`,
`sdk/realtime-export/session/**`) runs an automated 2x2 compatibility check —
[`.github/workflows/compatibility-2x2.yml`](../.github/workflows/compatibility-2x2.yml),
also runnable on demand via `workflow_dispatch` — across:

|                                   | minimum supported Score protocol version | current Score protocol version |
|-----------------------------------|:---:|:---:|
| **last stable Jammer release baseline** | must be compatible | must be compatible |
| **current PR candidate Jammer**         | must be compatible | must be compatible |

The "last stable Jammer release baseline" cell is recorded in
[`compat_baseline.rs`](../sdk/realtime-export/session/src/compat_baseline.rs)
and updated only when `release/1.0` (or a later release branch) cuts a new
signed stable tag. The "current" values are read live from
[`score_link.rs`](../sdk/realtime-export/session/src/score_link.rs), so the
check always reflects the PR's actual candidate code. The test itself lives
in
[`tests/compatibility_2x2.rs`](../sdk/realtime-export/session/tests/compatibility_2x2.rs).

This check is deliberately a fast, deterministic, fork-safe test of plain
version numbers — it has no network access, no secrets, and no store
credentials, so it runs safely on pull requests from forks. It is **not** a
substitute for building and pairing the actual MeloPresto Score application:
that full binary cross-app smoke test runs in `melopresto-score`'s own
release gate, so the heavy Qt/C++ build is not duplicated on every
`melopresto` pull request. A maintainer cutting a `melopresto` release
should confirm the corresponding `melopresto-score` smoke test has passed
against the new `LINK_PROTOCOL_VERSION` before publishing a `stable`
channel release.

## Fork-safe CI

Workflows that run on `pull_request` (not `pull_request_target`) never see
repository secrets from a fork's pull request and are checked out with
`persist-credentials: false`, so a workflow run triggered by an external
contributor cannot exfiltrate tokens or push with repository credentials.
As of this document, `.github/workflows/checks.yml`,
`.github/workflows/tims-to-midi.yml`,
`.github/workflows/compatibility-2x2.yml` and `.github/workflows/dco.yml`
each declare top-level
`permissions: contents: read`, use only the `pull_request` and
`workflow_dispatch`/`push`-to-`main` triggers, and reference no `secrets.*`
context. Any new workflow that needs a secret (for example, a future signed
store-submission step) must gate that step behind `workflow_dispatch` or a
`push` to a release branch, never behind a fork-triggerable `pull_request`
event.
