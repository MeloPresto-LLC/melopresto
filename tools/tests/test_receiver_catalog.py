# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Publication guards use real profiles and native OPA, never a policy mock."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess

import pytest

from tools import receiver_catalog as catalog

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def original():
    return catalog.load_input(ROOT)


def entry(data, identity):
    return next(r for r in data["profiles"] if r["profile"]["profile_id"] == identity)


def test_current_catalog_matches_application_array(original):
    profiles = catalog.validate_input(original)
    assert (
        len(profiles)
        == len(list((ROOT / "sdk/realtime-export/profiles").glob("*.json"))) - 1
    )
    assert profiles == [r["profile"] for r in original["profiles"]]


@pytest.mark.parametrize(
    "mutation,rule",
    [
        (lambda d: d["profiles"].append(copy.deepcopy(d["profiles"][0])), "CAT001"),
        (
            lambda d: entry(d, "dexed-1").update(
                path="sdk/realtime-export/profiles/wrong.json"
            ),
            "CAT002",
        ),
        (
            lambda d: entry(d, "dexed-1")["profile"]["facts"].append(
                copy.deepcopy(entry(d, "dexed-1")["profile"]["facts"][0])
            ),
            "CAT003",
        ),
        (
            lambda d: entry(d, "js80p-4")["profile"]["control_maps"][0][
                "source_range"
            ].update(minimum=1),
            "CAT004",
        ),
        (
            lambda d: entry(d, "js80p-4")["profile"]["control_maps"][0].update(
                maximum_rate=1
            ),
            "CAT004",
        ),
        (
            lambda d: entry(d, "js80p-4")["profile"]["control_maps"][1].update(
                source_semantic="motion_vibrato_intensity"
            ),
            "CAT005",
        ),
        (
            lambda d: entry(d, "js80p-4")["profile"]["control_maps"][1].update(
                destination=entry(d, "js80p-4")["profile"]["control_maps"][0][
                    "destination"
                ]
            ),
            "CAT006",
        ),
        (
            lambda d: entry(d, "js80p-4")["profile"]["control_maps"][0][
                "required_capability"
            ].update(key="missing"),
            "CAT007",
        ),
        (
            lambda d: entry(d, "dexed-1")["profile"]["endpoint_match"].update(
                route_prefix="clap"
            ),
            "CAT011",
        ),
        (
            lambda d: entry(d, "dexed-1")["profile"]["endpoint_match"].update(
                firmware_prefix="9."
            ),
            "CAT011",
        ),
        (
            lambda d: entry(d, "dexed-1")["profile"]["facts"][0].update(value=False),
            "CAT010",
        ),
        (
            lambda d: entry(d, "dexed-1")["profile"]["source_evidence"].append(
                "sdk/conformance/realtime-export/results/missing.json#dexed-1"
            ),
            "CAT008",
        ),
        (
            lambda d: entry(d, "dexed-1")["profile"]["source_evidence"].append(
                "sdk/conformance/realtime-export/results/stage1-e2e.json#six-sines-1"
            ),
            "CAT009",
        ),
        (
            lambda d: entry(d, "dexed-1")["profile"]["facts"][0].update(
                evidence="sdk/conformance/realtime-export/results/stage1-probe/dexed.measured.json#missing"
            ),
            "CAT008",
        ),
        (
            lambda d: next(
                e
                for e in d["evidence"]
                if e["reference"].endswith("stage1-e2e.json#dexed-1")
            )["node"].update(pass_=False),
            None,
        ),
    ],
)
def test_catalog_relations(original, mutation, rule):
    d = copy.deepcopy(original)
    mutation(d)
    if rule is None:
        # JSON key spelling differs from Python's keyword.
        n = next(
            e["node"]
            for e in d["evidence"]
            if e["reference"].endswith("stage1-e2e.json#dexed-1")
        )
        n["pass"] = n.pop("pass_")
        rule = "CAT012"
    with pytest.raises(catalog.CatalogError) as error:
        catalog.validate_input(d)
    assert rule in str(error.value)
    assert (
        "profile" in str(error.value).lower()
        or "dexed" in str(error.value).lower()
        or "js80p" in str(error.value).lower()
    )


def test_structure_rejects_bool_as_number_and_unknown_fields(original):
    d = copy.deepcopy(original)
    entry(d, "js80p-4")["profile"]["control_maps"][0]["destination"][
        "controller"
    ] = True
    with pytest.raises(catalog.CatalogError, match="SCHEMA"):
        catalog.validate_input(d)
    d = copy.deepcopy(original)
    d["profiles"][0]["profile"]["verified_dynamic_tonality"] = True
    with pytest.raises(catalog.CatalogError, match="SCHEMA"):
        catalog.validate_input(d)


def test_missing_or_untrusted_engine_cannot_publish(tmp_path, monkeypatch):
    monkeypatch.setenv("MELO_OPA", str(tmp_path / "missing"))
    output = tmp_path / "catalog.json"
    assert catalog.main(["--output", str(output)]) != 0
    assert not output.exists()


def test_invalid_catalog_preserves_previous_bundle(tmp_path, monkeypatch, original):
    data = copy.deepcopy(original)
    entry(data, "dexed-1")["profile"]["facts"][0]["value"] = False
    monkeypatch.setattr(catalog, "load_input", lambda root: data)
    # Measurements are checked against the real unmodified tree; invalid proposed bundle must still fail.
    output = tmp_path / "catalog.json"
    output.write_text("previous verified bundle")
    assert catalog.main(["--output", str(output)]) != 0
    assert output.read_text() == "previous verified bundle"


def test_json_loader_rejects_duplicate_keys_and_nonfinite(tmp_path):
    for text in [
        '{"profile_id":"a","profile_id":"b"}',
        '{"value":NaN}',
        '{"value":1e999}',
    ]:
        p = tmp_path / "bad.json"
        p.write_text(text)
        with pytest.raises(catalog.CatalogError):
            catalog.read_json(p)


def test_claim_and_profile_must_both_exist(original):
    data = copy.deepcopy(original)
    data["claims"] = [
        r for r in data["claims"] if r["claim"]["profile_id"] != "dexed-1"
    ]
    with pytest.raises(catalog.CatalogError, match="CAT013"):
        catalog.validate_input(data)
    data = copy.deepcopy(original)
    data["profiles"].remove(entry(data, "dexed-1"))
    with pytest.raises(catalog.CatalogError, match="CAT014"):
        catalog.validate_input(data)


def test_failed_child_check_cannot_hide_under_passing_status(original):
    data = copy.deepcopy(original)
    node = next(
        e["node"]
        for e in data["evidence"]
        if e["reference"].endswith("stage1-e2e.json#dexed-1")
    )
    assert node["status"] == "pass"
    node["checks"][0]["pass"] = False
    with pytest.raises(catalog.CatalogError, match="CAT012"):
        catalog.validate_input(data)


@pytest.mark.parametrize(
    "reply",
    [
        "{}",
        '{"result":null}',
        "[]",
        "not JSON",
        '{"result":[{"expressions":[{"value":false}]}]}',
    ],
)
def test_engine_protocol_errors_refuse_publication(original, monkeypatch, reply):
    # Fault injection at the process boundary tests fail-closed handling, not policy semantics.
    monkeypatch.setattr(
        catalog.subprocess,
        "run",
        lambda *a, **k: subprocess.CompletedProcess(a, 0, reply, ""),
    )
    with pytest.raises(catalog.CatalogError):
        catalog.validate_input(original)


def test_engine_timeout_refuses_publication(original, monkeypatch):
    def timeout(*args, **kwargs):
        raise subprocess.TimeoutExpired("opa", 30)

    monkeypatch.setattr(catalog.subprocess, "run", timeout)
    with pytest.raises(catalog.CatalogError):
        catalog.validate_input(original)


def test_untrusted_engine_rejected_before_execution(tmp_path, monkeypatch):
    engine = tmp_path / "opa"
    engine.write_text("#!/bin/sh\nexit 0\n")
    engine.chmod(0o755)
    monkeypatch.setenv("MELO_OPA", str(engine))
    output = tmp_path / "catalog.json"
    assert catalog.main(["--output", str(output)]) == 1
    assert not output.exists()


def test_local_evidence_cannot_escape_repository(tmp_path):
    root = tmp_path / "repo"
    root.mkdir()
    (tmp_path / "outside.json").write_text("{}")
    assert not catalog.resolve_reference(root, "../outside.json")["exists"]


def test_publication_matches_profiles_and_is_repeatable(tmp_path, original):
    output = tmp_path / "receiver-profiles.json"
    assert catalog.main(["--output", str(output)]) == 0
    first = output.read_bytes()
    assert json.loads(first) == [r["profile"] for r in original["profiles"]]
    digest = catalog.publish(catalog.validate_input(original), output)
    assert output.read_bytes() == first
    assert digest == hashlib.sha256(first).hexdigest()


def test_actuate_retains_measured_facts_without_invented_end_to_end_citation(original):
    profile = entry(original, "actuate-1")["profile"]
    assert profile["facts"]
    assert any("stage1-facts.json#actuate-1" in r for r in profile["source_evidence"])
    e2e = catalog.read_json(ROOT / catalog.KIT / "results/stage1-e2e.json")
    recorded = any(r["profile_id"] == "actuate-1" for r in e2e["results"])
    assert (
        any("stage1-e2e.json#actuate-1" in r for r in profile["source_evidence"])
        == recorded
    )
