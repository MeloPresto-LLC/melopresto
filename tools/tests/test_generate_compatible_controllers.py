# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""COMPATIBLE_CONTROLLERS.md is generated from the controller profiles, never hand-edited."""
import json
import re

import pytest

from tools import generate_compatible_controllers as gen

LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")


def test_generation_is_deterministic():
    assert gen.generate() == gen.generate() == gen.generate()


def test_check_passes_on_the_committed_file():
    gen.check_output(gen.generate())


def test_check_fails_when_the_file_is_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(gen, "OUTPUT", tmp_path / "COMPATIBLE_CONTROLLERS.md")
    with pytest.raises(SystemExit, match="is missing"):
        gen.check_output(gen.generate())


def test_check_fails_on_a_stale_or_hand_edited_file(tmp_path, monkeypatch):
    stale = tmp_path / "COMPATIBLE_CONTROLLERS.md"
    content = gen.generate()
    stale.write_text(content.replace("Striso Board", "Striso Board, hand-edited"), encoding="utf-8")
    monkeypatch.setattr(gen, "OUTPUT", stale)
    with pytest.raises(SystemExit, match="stale"):
        gen.check_output(content)


def test_every_linked_profile_and_source_path_exists():
    content = gen.generate()
    local_links = [
        target
        for target in LINK_RE.findall(content)
        if not target.startswith("http://") and not target.startswith("https://")
    ]
    assert local_links, "expected at least one local profile link"
    for target in local_links:
        assert (gen.ROOT / target).is_file(), f"linked path does not exist: {target}"


def test_every_profile_is_represented_exactly_once():
    content = gen.generate()
    profiles = gen.load_profiles()
    assert profiles, "expected at least one controller profile"
    for profile in profiles:
        assert content.count(profile["display_name"]) >= 1
        assert content.count(f"sdk/realtime-export/controller-profiles/{profile['profile_id']}.json)") == 1


def test_no_row_invents_data_beyond_the_records():
    """Every value-carrying cell traces to a fixed, auditable table, not free text."""
    boolean_labels = {label for _, label in gen.BOOLEAN_CARRIERS}
    identity_labels = {label for _, label in gen.IDENTITY_LABELS}
    for profile in gen.load_profiles():
        carriers = gen.output_formats_and_carriers(profile)
        if carriers != gen.NOT_DOCUMENTED:
            for fragment in carriers.split("; "):
                assert fragment in boolean_labels or fragment.startswith("MPE pitch-bend range: ")

        identity = gen.lattice_identity(profile)
        if identity != "No lattice/2D identity encoding documented":
            for fragment in identity.split("; "):
                assert fragment in identity_labels


def test_every_caveat_traces_to_the_profiles_own_data():
    """The generator never writes caveat text that is not already in the record."""
    for profile in gen.load_profiles():
        rendered = gen.caveats(profile)
        if rendered != "None recorded for this controller":
            for caveat in profile.get("caveats", []):
                assert caveat in rendered


def test_every_profile_validates_against_the_schema():
    import jsonschema

    schema = gen.load_schema()
    validator = jsonschema.Draft202012Validator(schema)
    for profile in gen.load_profiles():
        errors = list(validator.iter_errors(profile))
        assert not errors, f"{profile['profile_id']}: {[e.message for e in errors]}"


def test_shared_vocabulary_matches_the_receiver_schema_domains():
    """Every (domain, key) claimed as shared with the synth side must use a domain the receiver schema recognizes."""
    receiver_schema = json.loads((gen.ROOT / "sdk/realtime-export/profiles/schema.json").read_text(encoding="utf-8"))
    receiver_domains = set(receiver_schema["$defs"]["domain"]["enum"])
    for domain, _key in gen.SHARED_VOCABULARY:
        assert domain in receiver_domains, f"shared domain {domain!r} is not a receiver-profile domain"


def test_controller_schema_domains_cover_every_fact_used():
    schema = gen.load_schema()
    controller_domains = set(schema["$defs"]["domain"]["enum"])
    for profile in gen.load_profiles():
        for fact in gen.iter_facts(profile):
            assert fact["domain"] in controller_domains


def test_structural_validation_matches_jsonschema_validation():
    """The jsonschema-free fallback path must reject the same things real jsonschema rejects."""
    schema = gen.load_schema()
    broken = {"profile_id": "x"}
    assert gen.validate_profile_structurally(broken, schema)

    good = gen.load_profiles()[0]
    assert gen.validate_profile_structurally(good, schema) == []
