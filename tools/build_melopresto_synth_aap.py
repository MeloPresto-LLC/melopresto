#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Build libmelopresto_synth_aap.so for Android so that its bytes do not depend on where the checkout is.

Cargo hashes absolute paths for crates outside its workspace, even with rustc path
remapping. Give Cargo a private view rooted above all the local crates. Only the
workspace membership paths and workspace pointers move. Sources and Cargo.lock
are linked from the checkout. No build shares a writable alias with another.
"""
import argparse
import os
import re
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REMAPPED = {"alias": "/melopresto", "cargo_home": "/cargo"}
# The cargo-ndk command. It enables no feature (the plug-in crate's test-hooks feature is for its tests only).
NDK_TARGETS = ["-t", "armeabi-v7a", "-t", "arm64-v8a", "-P", "29"]
NDK_BUILD = ["--release", "-p", "melopresto-synth-aap", "--lib", "--locked", "--offline"]
# How the build is made independent of the checkout's folder, as the build record's toolchain block
# states it: a change here is a change of toolchain, and the plug-in is measured again.
PATH_INDEPENDENCE = {
    "built_through": "private repository-root workspace",
    "rustflags": [f"--remap-path-prefix=<alias>={REMAPPED['alias']}", f"--remap-path-prefix=<Cargo's home>={REMAPPED['cargo_home']}"],
}


def cargo_home(env):
    return Path(env.get("CARGO_HOME") or Path.home() / ".cargo")


def command(out, alias):
    """The cargo-ndk command, run in the workspace as the alias names it."""
    return ["cargo", "ndk", *NDK_TARGETS, "-o", str(out), "build", "--manifest-path", str(Path(alias) / "Cargo.toml"), *NDK_BUILD]


def environment(env, alias):
    """`env` with the flags that remap the alias and Cargo's home. CARGO_ENCODED_RUSTFLAGS comes before
    RUSTFLAGS and every configured flag, so no flag set elsewhere reaches this build."""
    flags = [f"--remap-path-prefix={alias}={REMAPPED['alias']}", f"--remap-path-prefix={cargo_home(env)}={REMAPPED['cargo_home']}"]
    out = {key: value for key, value in env.items() if key not in ("RUSTFLAGS", "CARGO_BUILD_RUSTFLAGS")}
    out["CARGO_ENCODED_RUSTFLAGS"] = "\x1f".join(flags)
    return out


def stage_workspace(root, stage):
    """Keep every package at its repository-relative path, including MeloSinger's separate workspace."""
    workspace = root / "Libraries/melo"
    manifest = (workspace / "Cargo.toml").read_text()
    expected = tomllib.loads(manifest)
    members = expected["workspace"]["members"]
    paths = [(workspace / member).resolve().relative_to(root) for member in members]
    expected["workspace"]["members"] = [path.as_posix() for path in paths]
    expected["workspace"]["exclude"] = ["sdk/audio/melosinger"]
    manifest = manifest.replace("[workspace]", '[workspace]\nexclude = ["sdk/audio/melosinger"]')
    for member, path in zip(members, paths):
        manifest = manifest.replace(f'"{member}"', f'"{path.as_posix()}"')
        source, folder = root / path, stage / path
        folder.parent.mkdir(parents=True, exist_ok=True)
        package = (source / "Cargo.toml").read_text()
        parsed = tomllib.loads(package)
        pointer = parsed["package"].pop("workspace", None)
        if pointer is None:
            folder.symlink_to(source)
            continue
        # External members name Libraries/melo explicitly. Let Cargo find the new root.
        adjusted = re.sub(r'(?m)^workspace\s*=\s*"[^"]+"\s*$', '', package)
        if (source / pointer).resolve() != workspace or tomllib.loads(adjusted) != parsed:
            raise SystemExit(f"cannot relocate workspace pointer in {path}")
        folder.mkdir()
        (folder / "Cargo.toml").write_text(adjusted)
        for child in source.iterdir():
            if child.name != "Cargo.toml":
                (folder / child.name).symlink_to(child)
    if tomllib.loads(manifest) != expected:
        raise SystemExit("cannot relocate Cargo workspace members")
    (stage / "Cargo.toml").write_text(manifest)
    (stage / "Cargo.lock").symlink_to(workspace / "Cargo.lock")
    for path in ("sdk/audio/melosinger", "Sounds"):
        (stage / path).symlink_to(root / path)


def build(out, env=None, root=ROOT):
    env = dict(os.environ if env is None else env)
    with tempfile.TemporaryDirectory(prefix="synth-aap-", dir=root / "Libraries/melo") as temporary:
        stage = Path(temporary).resolve()
        stage_workspace(root, stage)
        subprocess.run(command(out, stage), cwd=stage, env=environment(env, stage), check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", required=True)
    build(Path(parser.parse_args().out).resolve())


if __name__ == "__main__":
    sys.exit(main())
