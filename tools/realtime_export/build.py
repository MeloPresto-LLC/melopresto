#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Regenerate the JiMS Real-Time Export canonical data from its Python source.

The canonical JSON under `Specs/RealTimeExport/` is a generated artifact. Its
source of truth is the sibling modules in this package:

    manifest.py   the frozen 34-item research manifest (plan section 6)
    schema.py     the v1 JSON Schema for the five collections (plan section 7)
    sources.py    the source ledger, with independence groups and rights routing
    records.py    the canonical records
    vectors.py    the conformance test vectors
    behaviors.py  the behaviour-to-contract map

Edit those, run this, then run the validator. Never hand-edit the JSON: this
script is the generator and the JSON is the artifact, so they travel together
(GEN-001..004 discipline).

Deterministic by construction: rows are sorted by `id`, JSON is written with a
two-space indent and a trailing newline, and every emitted file gets a
`.license` sidecar matching the `perception/` precedent. Running this on an
unchanged source tree produces no diff.

Usage, from the repository root:

    python3 tools/realtime_export/build.py
    python3 tools/check_realtime_export.py --mode final
    python3 -m unittest tools.test_check_realtime_export
"""

from __future__ import annotations

import copy
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
REPO_ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE))

from behaviors import build_behaviors  # noqa: E402
from implementation_contract import IMPLEMENTATION_CONTRACT  # noqa: E402
from human_docs import SPEC, render_contract  # noqa: E402
from manifest import MANIFEST  # noqa: E402
from records import RECORDS  # noqa: E402
from schema import SCHEMA  # noqa: E402
from sources import SOURCES  # noqa: E402
from vectors import VECTORS  # noqa: E402

DATA_ROOT = REPO_ROOT / "Specs" / "RealTimeExport"
FIXTURE_ROOT = REPO_ROOT / "tools" / "tests" / "fixtures" / "real_time_export"

SCHEMA_VERSION = "melo-realtime-export/v1"
LICENSE_SIDECAR = (
    "SPDX-FileCopyrightText: 2026 Jim Plamondon\nSPDX-License-Identifier: Apache-2.0\n"
)


def write_json(path: pathlib.Path, payload: object, *, raw: str | None = None) -> None:
    """Write canonical JSON plus its .license sidecar."""
    path.parent.mkdir(parents=True, exist_ok=True)
    text = raw if raw is not None else json.dumps(payload, indent=2, ensure_ascii=False) + "\n"
    path.write_text(text, encoding="utf-8")
    (path.parent / (path.name + ".license")).write_text(LICENSE_SIDECAR, encoding="utf-8")


def write_collection(path: pathlib.Path, rows: list[dict]) -> None:
    write_json(path, {"schema_version": SCHEMA_VERSION, "rows": rows})
    print(f"  {path.relative_to(REPO_ROOT)}: {len(rows)} rows")


def build_canonical() -> None:
    """The five collections plus the schema."""
    print("canonical data")
    write_json(DATA_ROOT / "schemas" / "realtime-export.schema.json", SCHEMA)
    print(f"  {(DATA_ROOT / 'schemas' / 'realtime-export.schema.json').relative_to(REPO_ROOT)}")

    write_collection(DATA_ROOT / "manifest.json", sorted(MANIFEST, key=lambda r: r["id"]))
    write_collection(DATA_ROOT / "data" / "sources.json", sorted(SOURCES, key=lambda r: r["id"]))
    write_collection(DATA_ROOT / "data" / "records.json", sorted(RECORDS, key=lambda r: r["id"]))
    write_collection(
        DATA_ROOT / "data" / "test-vectors.json", sorted(VECTORS, key=lambda r: r["id"])
    )
    write_collection(
        DATA_ROOT / "data" / "behavior-contract-map.json",
        sorted(build_behaviors(VECTORS), key=lambda r: r["id"]),
    )
    write_collection(
        DATA_ROOT / "data" / "implementation-contract.json",
        sorted(IMPLEMENTATION_CONTRACT, key=lambda r: r["id"]),
    )
    (REPO_ROOT / "Specs" / "MeloPresto_RealTime_Export_Spec.md").write_text(SPEC, encoding="utf-8")
    (REPO_ROOT / "Specs" / "MeloPresto_RealTime_Export_Class_Contract.md").write_text(
        render_contract(IMPLEMENTATION_CONTRACT), encoding="utf-8"
    )


# --------------------------------------------------------------------------
# Negative fixtures. Each mutation is the valid baseline with exactly one
# defect, so a failing test names one rule rather than a tangle of them.
# --------------------------------------------------------------------------


def _fixture_baseline() -> dict[str, list[dict]]:
    def src(sid, kind, group, found, verified):
        return {
            "id": sid, "title": f"Fixture source {sid}", "publisher": "Fixture Publisher",
            "version": "1", "publication_date": "2026-01-01", "accessed_date": "2026-07-25",
            "source_kind": kind, "independence_group": group,
            "location": "fixture://" + sid, "locator": "section 1",
            "found_by": found, "verified_by": verified, "rights_class": "fact",
            "rights_route": ["PROVENANCE.md"], "rights_notes": "Fixture.", "notes": "Fixture.",
        }

    def vec(vid, kind, inputs, expected, disposition, notes="Fixture."):
        return {
            "id": vid, "kind": kind, "projection": "midi1",
            "description": f"Fixture vector {vid}.", "behavior_ids": ["BHV-01"],
            "record_ids": ["REC-0001"], "source": ["SRC-KERNEL-01"], "inputs": inputs,
            "expected": expected, "expected_disposition": disposition,
            "oracle": "check_realtime_export.py recomputes the projection independently.",
            "notes": notes,
        }

    fixture_contract = copy.deepcopy(IMPLEMENTATION_CONTRACT)
    for row in fixture_contract:
        row["source"] = ["SRC-KERNEL-01"]

    return {
        "manifest.json": [{
            "id": "A02", "wave": "inventory", "question": "Fixture manifest row.",
            "minimum_records": 1, "load_bearing": True,
            "required_source_kinds": ["repo_code"], "deliverables": ["records.json:midi1"],
            "status": "inventoried", "notes": "Fixture only.",
        }],
        "data/sources.json": [
            src("SRC-KERNEL-01", "repo_code", "melo-kernel", "research-a", "review-b"),
            src("SRC-STD-01", "official_standard", "mma-standards", "research-a", "review-b"),
        ],
        "data/records.json": [{
            "id": "REC-0001", "domain": "midi1", "subject": "n1_projection",
            "claim_class": "derived", "decision_state": "n/a", "evidence_state": "verified",
            "code_status": "latent",
            "statement": "N1 = 62 + 12*nPer + 7*nGen, projected into the 7-bit note-number space.",
            "value": "62 + 12*nPer + 7*nGen", "units": "MIDI note number", "valid_range": "0-127",
            "load_bearing": True, "contested": False, "confidence": "high",
            "source": ["SRC-KERNEL-01", "SRC-STD-01"], "alternatives": [],
            "consumers": ["OutputMode"], "test_ids": ["VEC-0001"], "notes": "Fixture.",
        }],
        "data/test-vectors.json": [
            vec("VEC-0001", "positive", {"nPer": 0, "nGen": 0},
                {"N1": 62, "L": 0, "N2": 62, "channel": 1}, "emit"),
            vec("VEC-0002", "boundary", {"nPer": -5, "nGen": -3}, {"N1": -19}, "omit"),
        ],
        "data/behavior-contract-map.json": [{
            "id": "BHV-01",
            "behavior": "Preserve signed lattice identity in a shared event model.",
            "projections": ["shared"], "requirement_ids": ["B1"], "record_ids": ["REC-0001"],
            "contract_symbols": ["ExportEvent"],
            "test_vector_ids": ["VEC-0001", "VEC-0002"], "source": ["SRC-KERNEL-01"],
            "status": "verified", "notes": "Fixture.",
        }],
        "data/implementation-contract.json": fixture_contract,
    }


def build_fixtures() -> None:
    print("negative fixtures")
    base = _fixture_baseline()
    for rel, rows in base.items():
        write_json(FIXTURE_ROOT / "valid" / rel, {"schema_version": SCHEMA_VERSION, "rows": rows})

    records = base["data/records.json"]
    sources = base["data/sources.json"]
    vectors = base["data/test-vectors.json"]
    behaviors = base["data/behavior-contract-map.json"]
    mutations: dict[str, tuple[str, list | None, str | None]] = {}

    def mutate(name, rel, rows=None, raw=None):
        mutations[name] = (rel, rows, raw)

    r = copy.deepcopy(records); r[0]["source"] = []
    mutate("01_empty_source", "data/records.json", r)
    r = copy.deepcopy(records); r[0]["source"] = ["SRC-KERNEL-01", "SRC-DOES-NOT-EXIST"]
    mutate("02_unknown_source_id", "data/records.json", r)
    r = copy.deepcopy(records); r[0]["source"] = ["SRC-KERNEL-01"]
    mutate("03_single_source_load_bearing", "data/records.json", r)
    s = copy.deepcopy(sources); s[1]["independence_group"] = "melo-kernel"
    mutate("04_one_group_as_two", "data/sources.json", s)
    s = copy.deepcopy(sources)
    for row in s:
        row["verified_by"] = "research-a"
    mutate("05_identical_hands", "data/sources.json", s)
    r = copy.deepcopy(records); r[0]["unexpected_field"] = "nope"
    mutate("06_extra_field", "data/records.json", r)
    r = copy.deepcopy(records)
    r[0]["claim_class"] = "observed"; r[0]["decision_state"] = "binding"
    mutate("07_invalid_state_combination", "data/records.json", r)
    r = copy.deepcopy(records); r.append(copy.deepcopy(records[0]))
    mutate("08_duplicate_ids", "data/records.json", r)
    mutate("08b_duplicate_json_keys", "data/records.json", None,
           '{\n  "schema_version": "melo-realtime-export/v1",\n  "rows": [],\n  "rows": []\n}\n')
    b = copy.deepcopy(behaviors); b[0]["test_vector_ids"] = ["VEC-0001", "VEC-NOPE"]
    mutate("09_broken_cross_ref", "data/behavior-contract-map.json", b)
    r = copy.deepcopy(records)
    r[0]["alternatives"] = [{
        "label": "Unsourced candidate", "value": "x", "status": "preferred",
        "tradeoff": "none stated", "source": [], "ratification_test": "ratification criteria satisfied",
    }]
    mutate("10_unsourced_alternative", "data/records.json", r)
    r = copy.deepcopy(records)
    r[0].update({"claim_class": "design_recommendation", "decision_state": "decision_pending",
                 "contested": True, "alternatives": []})
    mutate("11_contested_without_alternatives", "data/records.json", r)
    r = copy.deepcopy(records); r[0]["consumers"] = []
    mutate("12_orphan_consumer", "data/records.json", r)
    v = copy.deepcopy(vectors); v[0]["expected"]["N1"] = 63
    mutate("13_incorrect_n1", "data/test-vectors.json", v)
    v = copy.deepcopy(vectors)
    v[1]["expected_disposition"] = "emit"
    v[1]["notes"] = "Out-of-range note is clamped to 0."
    mutate("14_unauthorised_clamp", "data/test-vectors.json", v)
    mutate("15_non_canonical_json", "data/records.json", None,
           json.dumps({"schema_version": SCHEMA_VERSION, "rows": records}, indent=4,
                      ensure_ascii=False) + "\n")

    def extra(vid, inputs, expected, kind="positive", projection="midi1",
              description="Fixture vector for a round-trip rule.",
              disposition="state_only",
              oracle="check_realtime_export.py recomputes the inverse independently."):
        rows = copy.deepcopy(vectors)
        v = copy.deepcopy(rows[0])
        v.update({
            "id": vid, "kind": kind, "projection": projection,
            "description": description, "inputs": inputs,
            "expected": expected, "expected_disposition": disposition,
            "oracle": oracle, "notes": "Fixture only.",
        })
        rows.append(v)
        return sorted(rows, key=lambda x: x["id"])

    mutate("16_osc_tag_arg_mismatch", "data/test-vectors.json",
           extra("VEC-0003", {"type_tags": "sfi", "args": ["syntonic", 700.0, 1200.0]},
                 {"valid": True}, projection="osc",
                 description="Fixture vector with an OSC type tag string that contradicts "
                             "its own argument list.",
                 disposition="emit",
                 oracle="check_realtime_export.py cross-checks each type tag against "
                        "its argument."))
    mutate("17_false_round_trip_claim", "data/test-vectors.json",
           extra("VEC-0003",
                 {"nPer": 0, "nGen": 2, "round_trip": "midi1", "round_trip_window": [-17, 17]},
                 {"N1": 76, "round_trip_identity": True}))
    mutate("18_non_colliding_pair", "data/test-vectors.json",
           extra("VEC-0004",
                 {"collision_pair": [{"nPer": 0, "nGen": 2}, {"nPer": 0, "nGen": 3}]},
                 {"shared_N1": 76, "bare_note_round_trip_identity": False,
                  "note_channel_round_trip_identity": True}))
    mutate("19_wire_to_2032_shortcut", "data/test-vectors.json",
           extra("VEC-0005", {"N1": 13, "channel": 2},
                 {"dtf0_index": 141, "namespaces_disjoint": True},
                 kind="falsification", projection="cross_projection"))
    mutate("20_round_trip_without_claim", "data/test-vectors.json",
           extra("VEC-0006", {"nPer": 0, "nGen": 4, "round_trip": "midi2_ump"},
                 {"N2": 89, "channel": 3}))

    for name, (rel, rows, raw) in mutations.items():
        payload = None if raw is not None else {"schema_version": SCHEMA_VERSION, "rows": rows}
        write_json(FIXTURE_ROOT / "mutations" / name / rel, payload, raw=raw)
    print(f"  {len(base)} baseline files, {len(mutations)} mutations")


def main() -> int:
    build_canonical()
    build_fixtures()
    print("\nNow run:")
    print("  python3 tools/check_realtime_export.py --mode final")
    print("  python3 -m unittest tools.test_check_realtime_export")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
