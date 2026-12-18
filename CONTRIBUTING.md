<!-- SPDX-FileCopyrightText: 2026 MeloPresto LLC -->
<!-- SPDX-License-Identifier: CC-BY-4.0 -->
# Contributing to MeloPresto™

Thanks for your interest in the MeloPresto Music System: the Rust Kernel,
SDK and Jammer apps in this repository. This covers how to propose a
change; for where to report a problem instead, see [Support](SUPPORT.md).

## Before you start

- Read [`Code_Architecture_Rules.md`](Code_Architecture_Rules.md) if your
  change touches the Rust Kernel or SDK boundary — it defines what counts as
  Kernel code, the MPL-2.0/Apache-2.0 license split, and the dependency
  rules between layers.
- For anything beyond a small fix, open an issue first so the approach can
  be discussed before you invest time in an implementation.
- Check [`docs/RELEASE.md`](docs/RELEASE.md) if your change touches the
  Jammer/Score link protocol (`sdk/realtime-export/session/`) — protocol
  version bumps have a compatibility contract that CI enforces.

## Making a change

1. Fork the repository and branch from `main`.
2. Make your change, following the existing code's style and the
   architecture rules above. Add or update tests; see
   [build and test](README.md#build-and-test).
3. Run the relevant local checks before opening a pull request:
   - `cd Libraries/melo && cargo test --workspace --locked` for Rust changes.
   - `tools/check_split_readiness.sh` from the repository root.
   - Any test suite under the directory you changed (for example
     `notation/`, `tools/musicxml_to_melo/`) usually has its own `README.md`
     or test script.
4. Open a pull request against `main`. Fill in the pull request template,
   including which issue it closes, if any.
5. Every commit must be signed off (see DCO below), and CI — including the
   [public release checks](.github/workflows/checks.yml) and, for
   protocol/Kernel changes, the
   [2x2 compatibility check](.github/workflows/compatibility-2x2.yml) — must
   pass before a maintainer reviews and merges.

Release branching, signed tags and release channels are documented in
[`docs/RELEASE.md`](docs/RELEASE.md); contributors do not need that process
to open a pull request against `main`.

## Developer Certificate of Origin (DCO)

Every commit in a pull request must be signed off under the
[Developer Certificate of Origin, version 1.1](https://developercertificate.org/):
by adding a `Signed-off-by` trailer, you certify that you wrote the change
or otherwise have the right to submit it under this project's licenses.

Add the trailer automatically with `git commit --signoff` (or `-s`), using
the name and email address you want associated with the contribution:

```
Signed-off-by: Jane Doe <jane@example.com>
```

If you forgot to sign off, amend it with `git commit --amend -s` (for a
single commit) or `git rebase --signoff main` (for every commit on your
branch), then force-push your branch. Pull requests with an unsigned commit
will not be merged.

## Licensing

Contributions are made under the license that already applies to the files
you change (MPL-2.0 for canonical Kernel code, Apache-2.0 for most SDK and
app code, CC-BY-4.0 for documentation — see
[`Code_Architecture_Rules.md`](Code_Architecture_Rules.md) and
[`REUSE.toml`](REUSE.toml) for the exact split). Do not add a new license or
a different copyright header to an existing file.

## Code owners and review

[`.github/CODEOWNERS`](.github/CODEOWNERS) lists who is automatically
requested for review. A pull request needs that review, a passing DCO
check, and passing CI before it can merge.
