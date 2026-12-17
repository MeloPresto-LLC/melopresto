#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Offline validator for the MeloPresto Real-Time Export canonical data authority.

Standard library only. Two modes:

  --mode incremental   permits `pending` manifest entries and empty collections,
                       but strictly validates every row that is present.
  --mode final         additionally requires complete A-E manifest coverage,
                       concrete B2 definitions, >=24 verified vectors, closed
                       behavior/contract loop, no orphans, no placeholders.

The validator independently recomputes the projection vectors (N1, L, N2,
accidental channel, Tone-Diamond lambda/gamma) rather than trusting the data,
and rejects any expected clamp/wrap at the note-range edge (B9) unless a
verified, ratified range-edge revision record is present.

The validator deliberately does NOT enforce SPDX/REUSE metadata; the
repository's own REUSE lint owns that.

Usage:
    python3 tools/check_realtime_export.py --mode incremental
    python3 tools/check_realtime_export.py --mode final
    python3 tools/check_realtime_export.py --mode incremental \
        --root Specs/RealTimeExport/.staging/<batch-id>
"""

from __future__ import annotations

import argparse
import json
import math
import pathlib
import re
import sys
from typing import Any

SCHEMA_VERSION = "melo-realtime-export/v1"
MELO_NGEN_MIN = -17
MELO_NGEN_MAX = 17

DEFAULT_ROOT = pathlib.Path("Specs/RealTimeExport")

MANIFEST_FILE = "manifest.json"
DATA_FILES = {
    "sources": "data/sources.json",
    "records": "data/records.json",
    "test_vectors": "data/test-vectors.json",
    "behavior_contract_map": "data/behavior-contract-map.json",
    "implementation_contract": "data/implementation-contract.json",
}

# --------------------------------------------------------------------------
# Field contracts (7.1 - 7.5)
# --------------------------------------------------------------------------

MANIFEST_FIELDS = {
    "id",
    "wave",
    "question",
    "minimum_records",
    "load_bearing",
    "required_source_kinds",
    "deliverables",
    "status",
    "notes",
}
MANIFEST_STATUS = {"pending", "inventoried", "gathered", "verified", "consolidated", "gap"}
MANIFEST_WAVE = {"inventory", "gather", "verify"}

SOURCE_FIELDS = {
    "id",
    "title",
    "publisher",
    "version",
    "publication_date",
    "accessed_date",
    "source_kind",
    "independence_group",
    "location",
    "locator",
    "found_by",
    "verified_by",
    "rights_class",
    "rights_route",
    "rights_notes",
    "notes",
}
SOURCE_KIND = {
    "owner_directive",
    "repo_code",
    "repo_spec",
    "official_standard",
    "official_documentation",
    "reference_implementation",
    "vendor_documentation",
    "academic_source",
    "computed_observation",
}
RIGHTS_ROUTE = {"PROVENANCE.md", "THIRD_PARTY_NOTICES.md"}
RIGHTS_CLASS = {
    "own_work",
    "citation",
    "fact",
    "formula",
    "restated_rule",
    "public_documentation",
    "restricted",
}

RECORD_FIELDS = {
    "id",
    "domain",
    "subject",
    "claim_class",
    "decision_state",
    "evidence_state",
    "code_status",
    "statement",
    "value",
    "units",
    "valid_range",
    "load_bearing",
    "contested",
    "confidence",
    "source",
    "alternatives",
    "consumers",
    "test_ids",
    "notes",
}
RECORD_DOMAIN = {
    "internal",
    "shared",
    "midi1",
    "midi2_ump",
    "midi_ci_px",
    "osc",
    "comparator",
    "contract",
}
EXTERNAL_WIRE_DOMAINS = {"midi1", "midi2_ump", "midi_ci_px", "osc"}
CLAIM_CLASS = {
    "observed",
    "derived",
    "normative_external",
    "binding_requirement",
    "design_recommendation",
}
DECISION_STATE = {"n/a", "binding", "ratified", "proposed", "decision_pending", "rejected"}
EVIDENCE_STATE = {"inventoried", "gathered", "verified", "contested"}
CODE_STATUS = {"implemented", "latent", "absent", "not_applicable"}
CONFIDENCE = {"high", "medium", "low"}

ALTERNATIVE_FIELDS = {"label", "value", "status", "tradeoff", "source", "ratification_test"}
ALTERNATIVE_STATUS = {"preferred", "considered", "rejected"}

VECTOR_FIELDS = {
    "id",
    "kind",
    "projection",
    "description",
    "behavior_ids",
    "record_ids",
    "source",
    "inputs",
    "expected",
    "expected_disposition",
    "oracle",
    "notes",
}
VECTOR_KIND = {"positive", "boundary", "negative", "falsification"}
VECTOR_PROJECTION = {"shared", "midi1", "midi2_ump", "osc", "cross_projection"}
VECTOR_DISPOSITION = {"emit", "omit", "error", "state_only", "not_applicable"}

BEHAVIOR_FIELDS = {
    "id",
    "behavior",
    "projections",
    "requirement_ids",
    "record_ids",
    "contract_symbols",
    "test_vector_ids",
    "source",
    "status",
    "notes",
}
BEHAVIOR_STATUS = {"planned", "specified", "verified", "blocked"}

IMPLEMENTATION_CONTRACT_FIELDS = {
    "id",
    "kind",
    "name",
    "owner",
    "values",
    "fields",
    "statement",
    "source",
}
IMPLEMENTATION_CONTRACT_KIND = {"enum", "structure", "invariant"}
IMPLEMENTATION_FIELD_FIELDS = {"name", "type", "required", "units", "meaning"}

# --------------------------------------------------------------------------
# Fixed sets the plan freezes (Section 6 manifest, Section 8 contracts)
# --------------------------------------------------------------------------

REQUIRED_MANIFEST_IDS = (
    tuple(f"A{i:02d}" for i in range(1, 10))
    + tuple(f"B{i:02d}" for i in range(1, 5))
    + tuple(f"C{i:02d}" for i in range(1, 7))
    + tuple(f"D{i:02d}" for i in range(1, 6))
    + tuple(f"E{i:02d}" for i in range(1, 11))
)

REQUIRED_BEHAVIOR_IDS = tuple(f"BHV-{i:02d}" for i in range(1, 13))

CONTRACT_SYMBOLS = {
    "LatticePoint",
    "VoiceId",
    "SoundingPitch",
    "DtDefinition",
    "DtSnapshot",
    "DtTuning",
    "TemperamentFingerprint",
    "ExportEvent",
    "ExpressionSnapshot",
    "SchedulerPolicy",
    "ExportDiagnostic",
    "ReceiverCategory",
    "CapabilityStatus",
    "OutputCapabilities",
    "OutputMode",
    "LegacyControlMap",
    "CompatibilityReport",
    "ExportState",
}

RECEIVER_CATEGORIES = {"MeloCompatible", "Legacy"}
OUTPUT_MODES = {
    "NativeMidi2",
    "LegacyMidi2",
    "LegacyMidi1Mpe",
    "LegacyMidi1Mts",
    "LegacyMidi1Basic",
    "NativeOsc",
    "LegacyOscMapped",
    "Vst3TuningExpression",
    "Vst3NoteOnTuning",
    "ClapTuningExpression",
    "MtsEspMaster",
    "Unavailable",
}
SCHEDULER_LANES = {"life_cycle", "continuous", "configuration"}
LEGACY_BASIC_POLICIES = {"polyphonic_quantized", "monophonic_residual_bend"}

# The four B2 open design items must all be concrete in final mode.
B2_SUBJECTS = {
    "osc_address_grammar",
    "native_midi2_structure_carrier",
    "accidental_channel_bank",
    "range_edge_policy",
}

MIN_FINAL_VECTORS = 24

# The closed diagnostic-code set. Nine codes; an implementation may not invent
# a tenth, and both specifications must list exactly these.
DIAGNOSTIC_CODES = {
    "note_out_of_range",
    "accidental_bank_overflow",
    "prime_limit_out_of_domain",
    "frame_field_out_of_range",
    "lattice_out_of_scope",
    "inverse_undefined",
    "nonstandard_type_tag",
    "unknown_message_version",
    "frame_sequence_gap",
}

PLACEHOLDER_RE = re.compile(
    r"\b(TBD|TODO|FIXME|XXX|choose later|to be decided|implementation-defined)\b",
    re.IGNORECASE,
)
CLAMP_WRAP_RE = re.compile(r"\b(clamp|clamped|clamping|wrap|wrapped|wrapping)\b", re.IGNORECASE)
NEGATION_TOKENS = re.compile(
    r"\b(no|not|never|without|forbid\w*|prohibit\w*|reject\w*|separate|distinct|disjoint|"
    r"non-equival\w*|must not|shall not)\b|≠|!=",
    re.IGNORECASE,
)
DTF0_N1_RE = re.compile(r"(dtf0[^.\n]{0,80}\bN1\b|\bN1\b[^.\n]{0,80}dtf0)", re.IGNORECASE)

# MIDI 1.0 / 2.0 note-number range (7-bit), used for the B9 omission oracle.
MIDI_NOTE_MIN = 0
MIDI_NOTE_MAX = 127

RE0_NOTE_NUMBER = 62  # D4 = Re0, per Decisions D3 and Spec section 6.


# --------------------------------------------------------------------------
# Projection oracles - recomputed here, never read from the data
# --------------------------------------------------------------------------


def n1_projection(n_per: int, n_gen: int, t_per: int = 0, t_gen: int = 0) -> int:
    """MIDI 1.0 12-TET note-number projection (Decisions D3, Spec section 6)."""
    return RE0_NOTE_NUMBER + 12 * n_per + 7 * n_gen + (12 * t_per + 7 * t_gen)


def accidental_level(n_gen: int) -> int:
    """Accidental level L = floor((nGen + 3) / 7) (Spec section 3.1)."""
    return math.floor((n_gen + 3) / 7)


def n2_projection(n_per: int, n_gen: int) -> int:
    """MIDI 2.0 nominal note number N2.

    N2 is transposition-INVARIANT (Decisions D4 and D5): on the MIDI 2.0 path
    transposition rides entirely in reference_tone and never touches the note
    stream. This function therefore takes no transpose, by contract.
    """
    return RE0_NOTE_NUMBER + 12 * n_per + 7 * n_gen - accidental_level(n_gen)


def accidental_channel(level: int) -> int:
    """channel(L) = 1 if L == 0; 2|L| if L < 0; 2L+1 if L > 0 (Decisions D5)."""
    if level == 0:
        return 1
    if level < 0:
        return 2 * abs(level)
    return 2 * level + 1


# --------------------------------------------------------------------------
# Inverse maps and the round-trip-invertibility invariant (RT, plan section 8)
#
# The lattice (nPer, nGen) is the single pivot. Every wire representation maps
# to and from the lattice; no peripheral representation is ever mapped to
# another by assuming their integers align. These inverses are what make the
# round-trip provable rather than asserted.
# --------------------------------------------------------------------------

RT_PROJECTIONS = {"midi1", "midi2_ump", "osc"}

# N1 is injective only on a window of at most this many consecutive nGen
# values, because the kernel of (nPer, nGen) -> N1 is generated by (7, -12).
MIDI1_INJECTIVE_WINDOW = 12


def level_from_channel(channel: int) -> int | None:
    """Inverse of accidental_channel(): channel -> accidental level L."""
    if channel == 1:
        return 0
    if channel < 1:
        return None
    if channel % 2 == 0:
        return -(channel // 2)
    return (channel - 1) // 2


def inverse_midi2(n2: int, channel: int) -> tuple[int, int] | None:
    """(N2, channel) -> (nPer, nGen), the invertible MIDI unit.

    L fixes nGen to the 7-wide window [7L-3, 7L+3]. From
    12*nPer + 7*nGen = N2 - 62 + L and 7*7 = 49 = 1 (mod 12), nGen is
    determined mod 12; a 7-wide window can hold at most one member of a
    residue class mod 12, so the solution is unique when it exists.
    """
    level = level_from_channel(channel)
    if level is None:
        return None
    remainder = n2 - RE0_NOTE_NUMBER + level
    target = (7 * remainder) % 12
    candidates = [
        b for b in range(7 * level - 3, 7 * level + 4) if b % 12 == target
    ]
    if len(candidates) != 1:
        return None
    n_gen = candidates[0]
    numerator = remainder - 7 * n_gen
    if numerator % 12:
        return None
    return numerator // 12, n_gen


def midi1_preimages(
    n1: int, window_lo: int, window_hi: int, t_per: int = 0, t_gen: int = 0
) -> list[tuple[int, int]]:
    """Every (nPer, nGen) in the window that the forward map sends to n1.

    Enumerating rather than short-circuiting matters: a claimed non-identity
    must be justified by two or more real preimages, not by tripping a
    width guard.
    """
    remainder = n1 - RE0_NOTE_NUMBER - (12 * t_per + 7 * t_gen)
    return [
        ((remainder - 7 * b) // 12, b)
        for b in range(window_lo, window_hi + 1)
        if (remainder - 7 * b) % 12 == 0
    ]


def inverse_midi1(
    n1: int, window_lo: int, window_hi: int, t_per: int = 0, t_gen: int = 0
) -> tuple[int, int] | None:
    """N1 -> (nPer, nGen), partial: total only on a bounded nGen window.

    The bare note number is lossy, so the inverse must be told the same
    transposition the forward map used, and the window it may search.
    Returns None when the window is wider than the injectivity bound or when
    the preimage is not unique.
    """
    if window_hi - window_lo + 1 > MIDI1_INJECTIVE_WINDOW:
        return None
    solutions = midi1_preimages(n1, window_lo, window_hi, t_per, t_gen)
    if len(solutions) != 1:
        return None
    return solutions[0]


INT32_MIN, INT32_MAX = -(2**31), 2**31 - 1


def inverse_osc(n_per: int, n_gen: int) -> tuple[int, int] | None:
    """OSC carries the lattice pair directly as two int32 arguments.

    The read-back is the identity, but only inside int32: OSC 1.0's `i` tag is
    a 32-bit two's-complement integer, so a value outside that range is not
    representable and the round-trip claim does not hold for it.
    """
    if not (INT32_MIN <= n_per <= INT32_MAX and INT32_MIN <= n_gen <= INT32_MAX):
        return None
    return n_per, n_gen


MAX_CLAIMED_CHANNEL = 5  # owner decision 2026-07-25: bank bound |L| <= 2, so
# channels 1-5 carry natural, flat, sharp, double-flat, double-sharp; 6-16 unclaimed


def round_trip(
    projection: str,
    n_per: int,
    n_gen: int,
    window: tuple[int, int] | None = None,
    transpose: tuple[int, int] = (0, 0),
) -> tuple[bool, Any, str]:
    """Forward then inverse. Returns (is_identity, recovered, why).

    A round-trip claim is only meaningful for a point the projection can
    actually put on a wire, so wire legality is checked here rather than
    assumed. `why` explains a False result so a caller can tell a real
    ambiguity from an unemittable point.
    """
    t_per, t_gen = transpose
    if projection == "midi2_ump":
        n2 = n2_projection(n_per, n_gen)
        channel = accidental_channel(accidental_level(n_gen))
        if not (MIDI_NOTE_MIN <= n2 <= MIDI_NOTE_MAX):
            return False, None, f"N2={n2} is outside {MIDI_NOTE_MIN}-{MIDI_NOTE_MAX}"
        if channel > MAX_CLAIMED_CHANNEL:
            return False, None, f"channel {channel} exceeds the claimed block 1-15"
        recovered = inverse_midi2(n2, channel)
    elif projection == "midi1":
        if window is None:
            return False, None, "a MIDI 1.0 round-trip claim must declare its nGen window"
        lo, hi = window
        n1 = n1_projection(n_per, n_gen, t_per, t_gen)
        if not (MIDI_NOTE_MIN <= n1 <= MIDI_NOTE_MAX):
            return False, None, f"N1={n1} is outside {MIDI_NOTE_MIN}-{MIDI_NOTE_MAX}"
        preimages = midi1_preimages(n1, lo, hi, t_per, t_gen)
        recovered = inverse_midi1(n1, lo, hi, t_per, t_gen)
        if recovered is None:
            why = (
                f"{len(preimages)} preimages in the declared window {list(window)}"
                if len(preimages) != 1
                else f"window {list(window)} is wider than the injectivity bound "
                f"{MIDI1_INJECTIVE_WINDOW}"
            )
            return False, None, why
    elif projection == "osc":
        recovered = inverse_osc(n_per, n_gen)
        if recovered is None:
            return False, None, "lattice coordinate outside int32"
    else:
        return False, None, f"unknown projection {projection!r}"
    identity = recovered == (n_per, n_gen)
    return identity, recovered, "" if identity else f"recovered {recovered!r}"


def tone_diamond_clamped(x: float, y: float) -> tuple[float, float]:
    """Diamond clipping, mirroring ToneDiamond::clamped()."""
    cy = min(max(y, -100.0), 100.0)
    half = abs(cy) * 0.5
    cx = min(max(x, half), 100.0 - half)
    return cx, cy


def tone_diamond_controls(x: float, y: float) -> tuple[float, float]:
    """(lambda, gamma), mirroring ToneDiamond::controls() including clipping."""
    cx, cy = tone_diamond_clamped(x, y)
    lam = min(max((cx - abs(cy) * 0.5) * 0.01, 0.0), 1.0)
    gam = min(max(cy * 0.01, -1.0), 1.0)
    return lam, gam


# --------------------------------------------------------------------------
# Loading with duplicate-key and canonical-format enforcement
# --------------------------------------------------------------------------


class Problems:
    def __init__(self) -> None:
        self.errors: list[str] = []

    def add(self, where: str, message: str) -> None:
        self.errors.append(f"{where}: {message}")

    def __bool__(self) -> bool:
        return bool(self.errors)


def _no_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    seen: set[str] = set()
    for key, _ in pairs:
        if key in seen:
            raise ValueError(f"duplicate JSON key {key!r}")
        seen.add(key)
    return dict(pairs)


def load_collection(
    path: pathlib.Path, problems: Problems, *, check_canonical: bool
) -> list[dict[str, Any]]:
    """Load a {schema_version, rows} collection; return rows (possibly empty)."""
    rel = path.as_posix()
    if not path.exists():
        problems.add(rel, "required file is missing")
        return []
    raw = path.read_text(encoding="utf-8")
    try:
        doc = json.loads(raw, object_pairs_hook=_no_duplicate_keys)
    except ValueError as exc:
        problems.add(rel, f"invalid JSON ({exc})")
        return []
    if not isinstance(doc, dict):
        problems.add(rel, "collection root must be a JSON object")
        return []
    if set(doc) != {"schema_version", "rows"}:
        problems.add(
            rel,
            "collection root must be exactly {schema_version, rows}, got "
            + repr(sorted(doc)),
        )
        return []
    if doc["schema_version"] != SCHEMA_VERSION:
        problems.add(rel, f"schema_version must be {SCHEMA_VERSION!r}")
    rows = doc["rows"]
    if not isinstance(rows, list):
        problems.add(rel, "rows must be a JSON array")
        return []
    for index, row in enumerate(rows):
        if not isinstance(row, dict):
            problems.add(rel, f"rows[{index}] must be a JSON object")
            return []

    canonical = json.dumps(doc, indent=2, ensure_ascii=False, sort_keys=False) + "\n"
    if check_canonical and raw != canonical:
        problems.add(
            rel,
            "non-canonical JSON formatting (require UTF-8, two-space indent, "
            "trailing newline, no re-ordering)",
        )

    ids = [row.get("id") for row in rows]
    duplicates = sorted({i for i in ids if ids.count(i) > 1 and i is not None})
    if duplicates:
        problems.add(rel, f"duplicate row ids {duplicates}")
    present = [i for i in ids if isinstance(i, str)]
    if present != sorted(present):
        problems.add(rel, "rows must be ordered by stable id")
    return rows


# --------------------------------------------------------------------------
# Generic row shape checks
# --------------------------------------------------------------------------


def check_fields(
    rel: str, row: dict[str, Any], required: set[str], problems: Problems
) -> bool:
    row_id = row.get("id", "<no id>")
    actual = set(row)
    missing = sorted(required - actual)
    extra = sorted(actual - required)
    ok = True
    if missing:
        problems.add(rel, f"row {row_id}: missing fields {missing}")
        ok = False
    if extra:
        problems.add(rel, f"row {row_id}: unknown fields {extra}")
        ok = False
    return ok


def check_enum(
    rel: str, row: dict[str, Any], field: str, allowed: set[str], problems: Problems
) -> None:
    value = row.get(field)
    if value not in allowed:
        problems.add(
            rel,
            f"row {row.get('id', '<no id>')}: {field}={value!r} not in {sorted(allowed)}",
        )


def require_nonempty_str(
    rel: str, row: dict[str, Any], field: str, problems: Problems
) -> None:
    value = row.get(field)
    if not isinstance(value, str) or not value.strip():
        problems.add(rel, f"row {row.get('id', '<no id>')}: {field} must be a nonempty string")


def require_bool(rel: str, row: dict[str, Any], field: str, problems: Problems) -> None:
    if not isinstance(row.get(field), bool):
        problems.add(rel, f"row {row.get('id', '<no id>')}: {field} must be a boolean")


def require_str_list(
    rel: str, row: dict[str, Any], field: str, problems: Problems, *, nonempty: bool = False
) -> None:
    value = row.get(field)
    if not isinstance(value, list) or any(not isinstance(v, str) for v in value):
        problems.add(rel, f"row {row.get('id', '<no id>')}: {field} must be a list of strings")
        return
    if nonempty and not value:
        problems.add(rel, f"row {row.get('id', '<no id>')}: {field} must be nonempty")


def walk_strings(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        out: list[str] = []
        for k, v in value.items():
            out.append(k)
            out.extend(walk_strings(v))
        return out
    if isinstance(value, list):
        out = []
        for v in value:
            out.extend(walk_strings(v))
        return out
    return []


# --------------------------------------------------------------------------
# Per-collection validation
# --------------------------------------------------------------------------


def validate_manifest(rows: list[dict[str, Any]], problems: Problems, final: bool) -> None:
    rel = MANIFEST_FILE
    for row in rows:
        if not check_fields(rel, row, MANIFEST_FIELDS, problems):
            continue
        require_nonempty_str(rel, row, "id", problems)
        require_nonempty_str(rel, row, "question", problems)
        check_enum(rel, row, "wave", MANIFEST_WAVE, problems)
        check_enum(rel, row, "status", MANIFEST_STATUS, problems)
        require_bool(rel, row, "load_bearing", problems)
        require_str_list(rel, row, "required_source_kinds", problems, nonempty=True)
        require_str_list(rel, row, "deliverables", problems, nonempty=True)
        for kind in row.get("required_source_kinds", []) or []:
            if kind not in SOURCE_KIND:
                problems.add(rel, f"row {row['id']}: required_source_kinds {kind!r} unknown")
        minimum = row.get("minimum_records")
        if not isinstance(minimum, int) or isinstance(minimum, bool) or minimum < 1:
            problems.add(rel, f"row {row['id']}: minimum_records must be an integer >= 1")
        if row.get("id", "").startswith("A") and row.get("wave") == "gather":
            problems.add(rel, f"row {row['id']}: A-items are inventory-wave items")

    if final:
        have = {row.get("id") for row in rows}
        missing = [i for i in REQUIRED_MANIFEST_IDS if i not in have]
        if missing:
            problems.add(rel, f"final mode: manifest coverage incomplete, missing {missing}")
        for row in rows:
            if row.get("status") != "consolidated":
                problems.add(
                    rel,
                    f"final mode: row {row.get('id')} status={row.get('status')!r} "
                    "(gate-stopping; final mode requires 'consolidated')",
                )


def validate_sources(rows: list[dict[str, Any]], problems: Problems) -> dict[str, dict]:
    rel = DATA_FILES["sources"]
    by_id: dict[str, dict] = {}
    for row in rows:
        if not check_fields(rel, row, SOURCE_FIELDS, problems):
            continue
        for field in ("id", "title", "publisher", "location", "locator", "independence_group"):
            require_nonempty_str(rel, row, field, problems)
        check_enum(rel, row, "source_kind", SOURCE_KIND, problems)
        check_enum(rel, row, "rights_class", RIGHTS_CLASS, problems)
        require_nonempty_str(rel, row, "found_by", problems)
        route = row.get("rights_route")
        if not isinstance(route, list) or any(r not in RIGHTS_ROUTE for r in route):
            problems.add(
                rel,
                f"row {row.get('id')}: rights_route must be a list drawn from "
                f"{sorted(RIGHTS_ROUTE)}",
            )
        if row.get("verified_by") is not None and not isinstance(row.get("verified_by"), str):
            problems.add(rel, f"row {row.get('id')}: verified_by must be a string or null")
        if isinstance(row.get("id"), str):
            by_id[row["id"]] = row
    return by_id


def _alternatives_ok(
    rel: str, row: dict[str, Any], sources: dict[str, dict], problems: Problems
) -> None:
    alts = row.get("alternatives")
    if not isinstance(alts, list):
        problems.add(rel, f"row {row.get('id')}: alternatives must be a list")
        return
    for index, alt in enumerate(alts):
        where = f"row {row.get('id')} alternatives[{index}]"
        if not isinstance(alt, dict) or set(alt) != ALTERNATIVE_FIELDS:
            problems.add(
                rel,
                f"{where}: must be exactly {sorted(ALTERNATIVE_FIELDS)}",
            )
            continue
        if alt.get("status") not in ALTERNATIVE_STATUS:
            problems.add(rel, f"{where}: status not in {sorted(ALTERNATIVE_STATUS)}")
        for field in ("label", "tradeoff", "ratification_test"):
            if not isinstance(alt.get(field), str) or not alt[field].strip():
                problems.add(rel, f"{where}: {field} must be a nonempty string")
        src = alt.get("source")
        if not isinstance(src, list) or not src:
            problems.add(rel, f"{where}: source must be a nonempty list (unsourced alternative)")
            continue
        for sid in src:
            if sid not in sources:
                problems.add(rel, f"{where}: unknown source id {sid!r}")


def validate_records(
    rows: list[dict[str, Any]], sources: dict[str, dict], problems: Problems
) -> dict[str, dict]:
    rel = DATA_FILES["records"]
    by_id: dict[str, dict] = {}
    for row in rows:
        if not check_fields(rel, row, RECORD_FIELDS, problems):
            continue
        rid = row.get("id")
        for field in ("id", "subject", "statement", "units", "valid_range"):
            require_nonempty_str(rel, row, field, problems)
        check_enum(rel, row, "domain", RECORD_DOMAIN, problems)
        check_enum(rel, row, "claim_class", CLAIM_CLASS, problems)
        check_enum(rel, row, "decision_state", DECISION_STATE, problems)
        check_enum(rel, row, "evidence_state", EVIDENCE_STATE, problems)
        check_enum(rel, row, "code_status", CODE_STATUS, problems)
        check_enum(rel, row, "confidence", CONFIDENCE, problems)
        require_bool(rel, row, "load_bearing", problems)
        require_bool(rel, row, "contested", problems)
        require_str_list(rel, row, "source", problems, nonempty=True)
        require_str_list(rel, row, "consumers", problems)
        require_str_list(rel, row, "test_ids", problems)

        claim = row.get("claim_class")
        state = row.get("decision_state")
        if claim in {"observed", "derived", "normative_external"} and state != "n/a":
            problems.add(
                rel, f"row {rid}: claim_class={claim} requires decision_state 'n/a', got {state!r}"
            )
        if claim == "binding_requirement" and state != "binding":
            problems.add(rel, f"row {rid}: binding_requirement requires decision_state 'binding'")
        if claim == "design_recommendation" and state not in {
            "ratified",
            "proposed",
            "decision_pending",
            "rejected",
        }:
            problems.add(
                rel,
                f"row {rid}: design_recommendation requires one of "
                "ratified/proposed/decision_pending/rejected",
            )

        for sid in row.get("source", []) or []:
            if sid not in sources:
                problems.add(rel, f"row {rid}: unknown source id {sid!r}")

        _alternatives_ok(rel, row, sources, problems)

        if row.get("load_bearing") is True:
            cited = [sources[s] for s in (row.get("source") or []) if s in sources]
            if len(cited) < 2:
                problems.add(rel, f"row {rid}: load_bearing requires >=2 sources")
            groups = {s.get("independence_group") for s in cited}
            if len(groups) < 2:
                problems.add(
                    rel,
                    f"row {rid}: load_bearing requires >=2 independence_groups, got "
                    f"{sorted(g for g in groups if g)}",
                )
            found_hands = {s.get("found_by") for s in cited if s.get("found_by")}
            verify_hands = {s.get("verified_by") for s in cited if s.get("verified_by")}
            if not found_hands:
                problems.add(rel, f"row {rid}: load_bearing requires a found_by hand")
            if not verify_hands:
                problems.add(rel, f"row {rid}: load_bearing requires a verified_by hand")
            if found_hands and verify_hands and found_hands == verify_hands:
                problems.add(
                    rel,
                    f"row {rid}: Gather and Verify hands are identical ({sorted(found_hands)}); "
                    "adversarial separation not established",
                )
            if not row.get("consumers"):
                problems.add(rel, f"row {rid}: load_bearing requires >=1 consumer")
            if not row.get("test_ids"):
                problems.add(rel, f"row {rid}: load_bearing requires >=1 test")
            if row.get("domain") in EXTERNAL_WIRE_DOMAINS:
                kinds = {s.get("source_kind") for s in cited}
                if not kinds & {"official_standard", "official_documentation"}:
                    problems.add(
                        rel,
                        f"row {rid}: an external wire-domain load-bearing record needs at least "
                        "one official_standard/official_documentation source (internal observed "
                        "types are never sole evidence for a wire type)",
                    )

        if state == "decision_pending":
            if row.get("contested") is not True:
                problems.add(rel, f"row {rid}: decision_pending requires contested=true")
            alts = row.get("alternatives") or []
            if len(alts) < 2:
                problems.add(
                    rel, f"row {rid}: decision_pending requires >=2 sourced alternatives"
                )
            if not any(
                isinstance(a, dict) and a.get("status") == "preferred" for a in alts
            ):
                problems.add(
                    rel, f"row {rid}: decision_pending requires one 'preferred' alternative"
                )
            if PLACEHOLDER_RE.search(json.dumps(row, ensure_ascii=False)):
                problems.add(
                    rel, f"row {rid}: decision_pending must leave no placeholder text"
                )
            if row.get("valid_range") in {"", "n/a", "unknown"}:
                problems.add(
                    rel, f"row {rid}: decision_pending requires a bounded valid_range"
                )

        text = " ".join(walk_strings({k: v for k, v in row.items() if k != "id"}))
        if DTF0_N1_RE.search(text) and not NEGATION_TOKENS.search(text):
            problems.add(
                rel,
                f"row {rid}: appears to equate a DTf0 2032 index with N1 without an explicit "
                "separation statement (B12)",
            )

        if isinstance(rid, str):
            by_id[rid] = row
    return by_id


def _b9_revision_authorised(records: dict[str, dict]) -> bool:
    for row in records.values():
        if (
            row.get("subject") == "range_edge_revision"
            and row.get("evidence_state") == "verified"
            and row.get("decision_state") == "ratified"
        ):
            return True
    return False


def validate_vectors(
    rows: list[dict[str, Any]],
    sources: dict[str, dict],
    records: dict[str, dict],
    problems: Problems,
) -> dict[str, dict]:
    rel = DATA_FILES["test_vectors"]
    by_id: dict[str, dict] = {}
    clamp_ok = _b9_revision_authorised(records)
    for row in rows:
        if not check_fields(rel, row, VECTOR_FIELDS, problems):
            continue
        vid = row.get("id")
        require_nonempty_str(rel, row, "id", problems)
        require_nonempty_str(rel, row, "description", problems)
        require_nonempty_str(rel, row, "oracle", problems)
        check_enum(rel, row, "kind", VECTOR_KIND, problems)
        check_enum(rel, row, "projection", VECTOR_PROJECTION, problems)
        check_enum(rel, row, "expected_disposition", VECTOR_DISPOSITION, problems)
        require_str_list(rel, row, "behavior_ids", problems, nonempty=True)
        require_str_list(rel, row, "record_ids", problems, nonempty=True)
        require_str_list(rel, row, "source", problems, nonempty=True)

        for sid in row.get("source", []) or []:
            if sid not in sources:
                problems.add(rel, f"row {vid}: unknown source id {sid!r}")
        for rid in row.get("record_ids", []) or []:
            if rid not in records:
                problems.add(rel, f"row {vid}: unknown record id {rid!r}")
        for bid in row.get("behavior_ids", []) or []:
            if bid not in REQUIRED_BEHAVIOR_IDS:
                problems.add(rel, f"row {vid}: unknown behavior id {bid!r}")

        inputs = row.get("inputs")
        expected = row.get("expected")
        if not isinstance(inputs, dict) or not isinstance(expected, dict):
            problems.add(rel, f"row {vid}: inputs and expected must be JSON objects")
            if isinstance(vid, str):
                by_id[vid] = row
            continue

        text = " ".join(walk_strings(row))
        if CLAMP_WRAP_RE.search(text) and not NEGATION_TOKENS.search(text) and not clamp_ok:
            problems.add(
                rel,
                f"row {vid}: clamp/wrap expectation is unauthorised (B9 omission is binding "
                "unless a verified, ratified range_edge_revision record exists)",
            )
        if DTF0_N1_RE.search(text) and row.get("kind") != "falsification":
            problems.add(
                rel,
                f"row {vid}: only a falsification vector may mention the DTf0 index alongside "
                "N1, and it must assert their separation (B12)",
            )
        if "dtf0_index" in expected and "N1" in expected:
            if row.get("kind") != "falsification" or expected.get("namespaces_disjoint") is not True:
                problems.add(
                    rel,
                    f"row {vid}: a vector carrying both dtf0_index and N1 must be kind "
                    "'falsification' with expected.namespaces_disjoint = true (B12)",
                )

        # ---- independent recomputation -------------------------------
        if "nPer" in inputs and "nGen" in inputs:
            n_per, n_gen = inputs["nPer"], inputs["nGen"]
            t_per = inputs.get("transpose_nPer", 0)
            t_gen = inputs.get("transpose_nGen", 0)
            if not all(
                isinstance(v, int) and not isinstance(v, bool)
                for v in (n_per, n_gen, t_per, t_gen)
            ):
                problems.add(rel, f"row {vid}: lattice inputs must be integers")
            else:
                n1 = n1_projection(n_per, n_gen, t_per, t_gen)
                lev = accidental_level(n_gen)
                # N2 is transposition-invariant (D4, D5): transposition rides
                # in reference_tone and never touches the MIDI 2.0 note stream.
                n2 = n2_projection(n_per, n_gen)
                chan = accidental_channel(lev)
                for key, computed in (
                    ("N1", n1),
                    ("L", lev),
                    ("N2", n2),
                    ("channel", chan),
                ):
                    if key in expected and expected[key] != computed:
                        problems.add(
                            rel,
                            f"row {vid}: expected {key}={expected[key]!r} but the oracle "
                            f"recomputes {computed}",
                        )
                in_range = MIDI_NOTE_MIN <= n1 <= MIDI_NOTE_MAX
                disposition = row.get("expected_disposition")
                if not in_range and disposition == "emit" and not clamp_ok:
                    problems.add(
                        rel,
                        f"row {vid}: N1={n1} is outside {MIDI_NOTE_MIN}-{MIDI_NOTE_MAX} but the "
                        "vector expects 'emit'; B9 requires 'omit' (never a substitute pitch)",
                    )
                if in_range and disposition == "omit" and row.get("kind") != "negative":
                    problems.add(
                        rel,
                        f"row {vid}: N1={n1} is inside the legal range but the vector expects "
                        "'omit' without being a negative case",
                    )

        # ---- round-trip invertibility (RT, plan section 8) -----------
        rt = inputs.get("round_trip")
        if rt is not None:
            if rt not in RT_PROJECTIONS:
                problems.add(
                    rel, f"row {vid}: round_trip={rt!r} not in {sorted(RT_PROJECTIONS)}"
                )
            elif not (
                isinstance(inputs.get("nPer"), int) and isinstance(inputs.get("nGen"), int)
            ):
                problems.add(
                    rel, f"row {vid}: a round-trip vector needs integer nPer and nGen"
                )
            else:
                window = None
                declared = inputs.get("round_trip_window")
                if declared is not None:
                    if (
                        not isinstance(declared, list)
                        or len(declared) != 2
                        or not all(isinstance(w, int) for w in declared)
                    ):
                        problems.add(
                            rel,
                            f"row {vid}: round_trip_window must be a two-integer "
                            "[lo, hi] nGen window",
                        )
                    else:
                        window = (declared[0], declared[1])
                is_identity, recovered, why = round_trip(
                    rt,
                    inputs["nPer"],
                    inputs["nGen"],
                    window,
                    (inputs.get("transpose_nPer", 0), inputs.get("transpose_nGen", 0)),
                )
                if rt == "midi1" and window is None:
                    problems.add(
                        rel,
                        f"row {vid}: a MIDI 1.0 round-trip vector MUST declare "
                        "round_trip_window; the bare note number is lossy and an "
                        "undeclared window would default to a degenerate width of 1",
                    )
                claimed = expected.get("round_trip_identity")
                if claimed is None:
                    problems.add(
                        rel,
                        f"row {vid}: a round-trip vector must state "
                        "expected.round_trip_identity",
                    )
                elif claimed is not is_identity:
                    problems.add(
                        rel,
                        f"row {vid}: expected round_trip_identity={claimed!r} but the "
                        f"oracle disagrees for ({inputs['nPer']}, {inputs['nGen']}) via "
                        f"{rt}: {why or recovered!r}",
                    )
                elif claimed is False:
                    # A claimed non-identity must be justified by real ambiguity,
                    # not by tripping the oracle's own width guard.
                    reason = expected.get("round_trip_failure_reason")
                    if reason not in {"ambiguous_preimage", "unemittable", "outside_int32"}:
                        problems.add(
                            rel,
                            f"row {vid}: a claimed non-identity must state "
                            "expected.round_trip_failure_reason as one of "
                            "ambiguous_preimage, unemittable, outside_int32",
                        )
                    elif reason == "ambiguous_preimage":
                        if rt != "midi1" or window is None:
                            problems.add(
                                rel,
                                f"row {vid}: ambiguous_preimage applies only to a "
                                "MIDI 1.0 vector with a declared window",
                            )
                        else:
                            pre = midi1_preimages(
                                n1_projection(
                                    inputs["nPer"],
                                    inputs["nGen"],
                                    inputs.get("transpose_nPer", 0),
                                    inputs.get("transpose_nGen", 0),
                                ),
                                window[0],
                                window[1],
                                inputs.get("transpose_nPer", 0),
                                inputs.get("transpose_nGen", 0),
                            )
                            if len(pre) < 2:
                                problems.add(
                                    rel,
                                    f"row {vid}: claims ambiguous_preimage but the "
                                    f"oracle enumerates only {len(pre)} preimage(s) in "
                                    f"{list(window)}; the claim is not justified by real "
                                    "ambiguity",
                                )
                            elif "round_trip_preimages" in expected:
                                want = expected["round_trip_preimages"]
                                got = sorted([list(x) for x in pre])
                                if sorted(want) != got:
                                    problems.add(
                                        rel,
                                        f"row {vid}: expected round_trip_preimages="
                                        f"{want!r} but the oracle enumerates {got!r}",
                                    )
                if "round_trip_recovered" in expected:
                    want = expected["round_trip_recovered"]
                    got = list(recovered) if isinstance(recovered, tuple) else recovered
                    if want != got:
                        problems.add(
                            rel,
                            f"row {vid}: expected round_trip_recovered={want!r} but the "
                            f"oracle recovers {got!r}",
                        )

        # ---- enharmonic collision: the bare note number is lossy ----
        pair = inputs.get("collision_pair")
        if pair is not None:
            ok_shape = (
                isinstance(pair, list)
                and len(pair) == 2
                and all(
                    isinstance(p, dict)
                    and isinstance(p.get("nPer"), int)
                    and isinstance(p.get("nGen"), int)
                    for p in pair
                )
            )
            if not ok_shape:
                problems.add(
                    rel,
                    f"row {vid}: collision_pair must be two objects each carrying "
                    "integer nPer and nGen",
                )
            else:
                (a1, b1), (a2, b2) = (
                    (pair[0]["nPer"], pair[0]["nGen"]),
                    (pair[1]["nPer"], pair[1]["nGen"]),
                )
                if (a1, b1) == (a2, b2):
                    problems.add(rel, f"row {vid}: collision_pair holds one point twice")
                n1a, n1b = n1_projection(a1, b1), n1_projection(a2, b2)
                if n1a != n1b:
                    problems.add(
                        rel,
                        f"row {vid}: collision_pair does not collide - N1 {n1a} and "
                        f"{n1b} differ, so it proves nothing about lossiness",
                    )
                unit_a = (n2_projection(a1, b1), accidental_channel(accidental_level(b1)))
                unit_b = (n2_projection(a2, b2), accidental_channel(accidental_level(b2)))
                pre = midi1_preimages(n1a, MELO_NGEN_MIN, MELO_NGEN_MAX)
                if len(pre) < 2:
                    problems.add(
                        rel,
                        f"row {vid}: the oracle enumerates only {len(pre)} in-scope "
                        f"preimage(s) of N1={n1a}, so the pair does not demonstrate "
                        "lossiness of the bare note number",
                    )
                if unit_a == unit_b:
                    problems.add(
                        rel,
                        f"row {vid}: (note_number, channel) fails to disambiguate the "
                        f"collision - both points give {unit_a}",
                    )
                if "shared_N1" in expected and expected["shared_N1"] != n1a:
                    problems.add(
                        rel,
                        f"row {vid}: expected shared_N1={expected['shared_N1']!r} but "
                        f"the oracle recomputes {n1a}",
                    )
                if expected.get("bare_note_round_trip_identity") is not False:
                    problems.add(
                        rel,
                        f"row {vid}: an enharmonic-collision vector must assert "
                        "expected.bare_note_round_trip_identity = false",
                    )
                if expected.get("note_channel_round_trip_identity") is not True:
                    problems.add(
                        rel,
                        f"row {vid}: an enharmonic-collision vector must assert "
                        "expected.note_channel_round_trip_identity = true",
                    )

        # ---- diagnostics must come from the closed set ---------------
        for key in ("diagnostic", "code"):
            named = expected.get(key)
            if isinstance(named, str) and named not in DIAGNOSTIC_CODES:
                problems.add(
                    rel,
                    f"row {vid}: diagnostic {named!r} is not in the closed set "
                    f"{sorted(DIAGNOSTIC_CODES)}",
                )

        # ---- no wire -> 2032-index shortcut (B12) --------------------
        if "dtf0_index" in expected:
            if row.get("kind") != "falsification":
                problems.add(
                    rel,
                    f"row {vid}: only a falsification vector may carry a dtf0_index",
                )
            if not ("nPer" in inputs or "cases" in inputs):
                problems.add(
                    rel,
                    f"row {vid}: a vector carrying a dtf0_index must pivot through the "
                    "lattice - it must declare nPer/nGen (or a cases list), never reach "
                    "a 2032 index from a wire quantity directly (B12)",
                )
            wire_only = {"N1", "N2", "channel", "address", "type_tags"} & set(inputs)
            if wire_only and "nPer" not in inputs and "cases" not in inputs:
                problems.add(
                    rel,
                    f"row {vid}: wire inputs {sorted(wire_only)} paired with a "
                    "dtf0_index and no lattice pivot is exactly the forbidden "
                    "wire -> 2032-index shortcut (B12)",
                )

        # ---- OSC type-tag / argument cross-check ---------------------
        # Added after the independent Markdown review caught a type-tag
        # string that did not match its own argument list.
        tags = inputs.get("type_tags")
        args = inputs.get("args")
        if isinstance(tags, str):
            if not set(tags) <= set("ifsbt"):
                bad = sorted(set(tags) - set("ifsbt"))
                if row.get("kind") not in {"negative", "falsification"}:
                    problems.add(
                        rel,
                        f"row {vid}: type tag string {tags!r} uses non-required OSC 1.0 tags "
                        f"{bad}; only a negative or falsification vector may do so",
                    )
            if isinstance(args, list):
                if len(tags) != len(args):
                    problems.add(
                        rel,
                        f"row {vid}: type tag string {tags!r} has {len(tags)} tags but "
                        f"{len(args)} arguments",
                    )
                else:
                    for index, (tag, arg) in enumerate(zip(tags, args)):
                        ok = True
                        if tag == "i":
                            ok = isinstance(arg, int) and not isinstance(arg, bool)
                        elif tag in {"f", "d"}:
                            ok = isinstance(arg, float)
                        elif tag in {"s", "t"}:
                            ok = isinstance(arg, str)
                        if not ok:
                            problems.add(
                                rel,
                                f"row {vid}: type tag {tag!r} at position {index} does not "
                                f"match argument {arg!r}",
                            )

        if "tone_diamond_x" in inputs and "tone_diamond_y" in inputs:
            x, y = inputs["tone_diamond_x"], inputs["tone_diamond_y"]
            if not all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in (x, y)):
                problems.add(rel, f"row {vid}: tone-diamond inputs must be numbers")
            else:
                lam, gam = tone_diamond_controls(float(x), float(y))
                for key, computed in (("lambda", lam), ("gamma", gam)):
                    if key in expected:
                        want = expected[key]
                        if not isinstance(want, (int, float)) or isinstance(want, bool):
                            problems.add(rel, f"row {vid}: expected.{key} must be a number")
                        elif abs(float(want) - computed) > 1e-9:
                            problems.add(
                                rel,
                                f"row {vid}: expected {key}={want!r} but the oracle recomputes "
                                f"{computed!r}",
                            )

        if isinstance(vid, str):
            by_id[vid] = row
    return by_id


def validate_behaviors(
    rows: list[dict[str, Any]],
    sources: dict[str, dict],
    records: dict[str, dict],
    vectors: dict[str, dict],
    problems: Problems,
    final: bool,
) -> dict[str, dict]:
    rel = DATA_FILES["behavior_contract_map"]
    by_id: dict[str, dict] = {}
    for row in rows:
        if not check_fields(rel, row, BEHAVIOR_FIELDS, problems):
            continue
        bid = row.get("id")
        require_nonempty_str(rel, row, "behavior", problems)
        check_enum(rel, row, "status", BEHAVIOR_STATUS, problems)
        require_str_list(rel, row, "projections", problems, nonempty=True)
        require_str_list(rel, row, "requirement_ids", problems, nonempty=True)
        require_str_list(rel, row, "record_ids", problems, nonempty=True)
        require_str_list(rel, row, "contract_symbols", problems, nonempty=True)
        require_str_list(rel, row, "test_vector_ids", problems, nonempty=True)
        require_str_list(rel, row, "source", problems, nonempty=True)

        if bid not in REQUIRED_BEHAVIOR_IDS:
            problems.add(rel, f"row {bid}: not one of the twelve fixed behavior ids")
        for proj in row.get("projections", []) or []:
            if proj not in VECTOR_PROJECTION | {"not_applicable"}:
                problems.add(rel, f"row {bid}: unknown projection {proj!r}")
        for sym in row.get("contract_symbols", []) or []:
            if sym not in CONTRACT_SYMBOLS:
                problems.add(rel, f"row {bid}: unknown contract symbol {sym!r}")
        for rid in row.get("record_ids", []) or []:
            if rid not in records:
                problems.add(rel, f"row {bid}: unknown record id {rid!r}")
        for vid in row.get("test_vector_ids", []) or []:
            if vid not in vectors:
                problems.add(rel, f"row {bid}: unknown test-vector id {vid!r}")
        for sid in row.get("source", []) or []:
            if sid not in sources:
                problems.add(rel, f"row {bid}: unknown source id {sid!r}")

        covered = [vectors[v] for v in (row.get("test_vector_ids") or []) if v in vectors]
        kinds = {v.get("kind") for v in covered}
        if covered:
            if "positive" not in kinds:
                problems.add(rel, f"row {bid}: needs >=1 positive vector")
            if not kinds & {"boundary", "negative", "falsification"}:
                problems.add(
                    rel, f"row {bid}: needs >=1 boundary/negative/falsification vector"
                )
        if isinstance(bid, str):
            by_id[bid] = row

    if final:
        have = set(by_id)
        missing = [b for b in REQUIRED_BEHAVIOR_IDS if b not in have]
        if missing:
            problems.add(rel, f"final mode: missing behaviors {missing}")
        for bid, row in by_id.items():
            if row.get("status") != "verified":
                problems.add(
                    rel,
                    f"final mode: behavior {bid} status={row.get('status')!r} "
                    "(final mode requires 'verified')",
                )
        used_symbols = {s for row in by_id.values() for s in (row.get("contract_symbols") or [])}
        orphan_symbols = sorted(CONTRACT_SYMBOLS - used_symbols)
        if orphan_symbols:
            problems.add(rel, f"final mode: orphan contract symbols {orphan_symbols}")
    return by_id


def validate_implementation_contract(
    rows: list[dict[str, Any]],
    sources: dict[str, dict[str, Any]],
    problems: Problems,
) -> dict[str, dict[str, Any]]:
    """Validate the generated implementation surface independently."""
    rel = DATA_FILES["implementation_contract"]
    by_id: dict[str, dict[str, Any]] = {}
    names_by_kind: dict[str, set[str]] = {kind: set() for kind in IMPLEMENTATION_CONTRACT_KIND}
    enum_values: dict[str, set[str]] = {}

    for row in rows:
        if not check_fields(rel, row, IMPLEMENTATION_CONTRACT_FIELDS, problems):
            continue
        row_id = row.get("id")
        kind = row.get("kind")
        name = row.get("name")
        owner = row.get("owner")
        values = row.get("values")
        fields = row.get("fields")
        source_ids = row.get("source")
        if not isinstance(row_id, str) or not row_id:
            problems.add(rel, "implementation-contract id must be a nonempty string")
            continue
        if kind not in IMPLEMENTATION_CONTRACT_KIND:
            problems.add(rel, f"row {row_id}: invalid kind {kind!r}")
            continue
        if not isinstance(name, str) or not name:
            problems.add(rel, f"row {row_id}: name must be a nonempty string")
            continue
        if name in names_by_kind[kind]:
            problems.add(rel, f"row {row_id}: duplicate {kind} name {name!r}")
        names_by_kind[kind].add(name)
        if not isinstance(owner, str) or not owner:
            problems.add(rel, f"row {row_id}: owner must be a nonempty string")
        if not isinstance(row.get("statement"), str) or not row["statement"]:
            problems.add(rel, f"row {row_id}: statement must be a nonempty string")
        if not isinstance(source_ids, list) or not source_ids:
            problems.add(rel, f"row {row_id}: source must be a nonempty array")
        else:
            for source_id in source_ids:
                if source_id not in sources:
                    problems.add(rel, f"row {row_id}: unknown source id {source_id!r}")
        if not isinstance(values, list) or not all(isinstance(value, str) for value in values):
            problems.add(rel, f"row {row_id}: values must be an array of strings")
            values = []
        if not isinstance(fields, list):
            problems.add(rel, f"row {row_id}: fields must be an array")
            fields = []
        if kind == "enum":
            if not values or fields:
                problems.add(rel, f"row {row_id}: enum requires values and no fields")
            if len(values) != len(set(values)):
                problems.add(rel, f"row {row_id}: enum values must be unique")
            enum_values[name] = set(values)
        elif kind == "structure":
            if values or not fields:
                problems.add(rel, f"row {row_id}: structure requires fields and no values")
            field_names: list[str] = []
            for index, contract_field in enumerate(fields):
                if not isinstance(contract_field, dict):
                    problems.add(rel, f"row {row_id}: fields[{index}] must be an object")
                    continue
                actual = set(contract_field)
                if actual != IMPLEMENTATION_FIELD_FIELDS:
                    problems.add(
                        rel,
                        f"row {row_id}: fields[{index}] must contain exactly "
                        f"{sorted(IMPLEMENTATION_FIELD_FIELDS)}, got {sorted(actual)}",
                    )
                    continue
                field_name = contract_field.get("name")
                field_names.append(field_name)
                for text_key in ("name", "type", "units", "meaning"):
                    if not isinstance(contract_field.get(text_key), str) or not contract_field[text_key]:
                        problems.add(
                            rel,
                            f"row {row_id}: fields[{index}].{text_key} must be a nonempty string",
                        )
                if not isinstance(contract_field.get("required"), bool):
                    problems.add(rel, f"row {row_id}: fields[{index}].required must be boolean")
            if len(field_names) != len(set(field_names)):
                problems.add(rel, f"row {row_id}: structure field names must be unique")
        elif values or fields:
            problems.add(rel, f"row {row_id}: invariant has neither values nor fields")
        by_id[row_id] = row

    if names_by_kind["structure"] != CONTRACT_SYMBOLS:
        problems.add(
            rel,
            "structure names must exactly match the frozen contract symbols; "
            f"missing={sorted(CONTRACT_SYMBOLS - names_by_kind['structure'])}, "
            f"extra={sorted(names_by_kind['structure'] - CONTRACT_SYMBOLS)}",
        )
    expected_enums = {
        "ReceiverCategoryKind": RECEIVER_CATEGORIES,
        "CapabilityKnowledge": {"Confirmed", "Unknown"},
        "OutputModeName": OUTPUT_MODES,
        "SchedulerLane": {"LifeCycle", "Continuous", "Configuration"},
        "LegacyMidi1BasicPolicy": {"PolyphonicQuantized", "MonophonicResidualBend"},
    }
    for enum_name, expected in expected_enums.items():
        if enum_values.get(enum_name) != expected:
            problems.add(
                rel,
                f"enum {enum_name} must be exactly {sorted(expected)}, got "
                f"{sorted(enum_values.get(enum_name, set()))}",
            )
    all_names = [row.get("name") for row in rows if isinstance(row.get("name"), str)]
    duplicate_names = sorted({name for name in all_names if all_names.count(name) > 1})
    if duplicate_names:
        problems.add(
            rel,
            "contract names must be unique across structures, enums, and invariants; "
            f"duplicates={duplicate_names}",
        )
    obsolete = {
        "RealTimeExportEvent",
        "Midi1Projection",
        "Midi2UmpProjection",
        "OscProjection",
        "ProfileNegotiation",
        "ExportTiming",
        "RangeEdgePolicy",
    }
    stale = sorted(obsolete & names_by_kind["structure"])
    if stale:
        problems.add(rel, f"obsolete projection-only structures remain: {stale}")
    return by_id


# --------------------------------------------------------------------------
# Final-mode cross-cutting gates
# --------------------------------------------------------------------------


def validate_final_extras(
    records: dict[str, dict],
    vectors: dict[str, dict],
    behaviors: dict[str, dict],
    problems: Problems,
) -> None:
    rel = "final-mode"

    for row in records.values():
        unknown_consumers = sorted(set(row.get("consumers") or []) - CONTRACT_SYMBOLS)
        if unknown_consumers:
            problems.add(
                rel,
                f"record {row['id']} cites stale or unknown contract consumers: {unknown_consumers}",
            )

    verified_vectors = [
        v
        for v in vectors.values()
        if all(records.get(r, {}).get("evidence_state") == "verified" for r in v.get("record_ids") or [])
        and (v.get("record_ids") or [])
    ]
    if len(verified_vectors) < MIN_FINAL_VECTORS:
        problems.add(
            rel,
            f"only {len(verified_vectors)} verified vectors; >= {MIN_FINAL_VECTORS} required",
        )

    subjects = {row.get("subject") for row in records.values()}
    for subject in sorted(B2_SUBJECTS):
        if subject not in subjects:
            problems.add(rel, f"B2 area {subject!r} has no canonical record")
            continue
        rows = [r for r in records.values() if r.get("subject") == subject]
        for row in rows:
            if row.get("decision_state") in {"n/a", "rejected"} and row.get(
                "claim_class"
            ) == "design_recommendation":
                problems.add(rel, f"B2 area {subject!r}: record {row['id']} is not ratifiable")
            if row.get("evidence_state") not in {"verified", "contested"}:
                problems.add(
                    rel,
                    f"B2 area {subject!r}: record {row['id']} evidence_state="
                    f"{row.get('evidence_state')!r} (needs verified or contested)",
                )

    cited_requirements = {
        r for b in behaviors.values() for r in b.get("requirement_ids") or []
    }
    rte = sorted(r for r in cited_requirements if r.startswith("RTE-"))
    if not rte:
        problems.add(
            rel,
            "no RTE- requirement id appears in any behavior's requirement_ids; the "
            "umbrella specification's requirement index would be unresolvable against "
            "the canonical data",
        )

    referenced_records = {r for b in behaviors.values() for r in b.get("record_ids") or []}
    referenced_records |= {r for v in vectors.values() for r in v.get("record_ids") or []}
    orphans = sorted(
        rid
        for rid, row in records.items()
        if row.get("load_bearing") is True and rid not in referenced_records
    )
    if orphans:
        problems.add(rel, f"orphan load-bearing records (no behavior/vector consumer): {orphans}")

    blob = json.dumps(
        {"records": records, "vectors": vectors, "behaviors": behaviors}, ensure_ascii=False
    )
    hits = sorted(set(m.group(0) for m in PLACEHOLDER_RE.finditer(blob)))
    if hits:
        problems.add(rel, f"placeholder text present in canonical data: {hits}")

    # Round-trip-invertibility coverage: one RT vector per wire projection,
    # plus at least one enharmonic-collision vector (plan section 8, DoD).
    rt_seen = {
        v["inputs"]["round_trip"]
        for v in vectors.values()
        if isinstance(v.get("inputs"), dict)
        and v["inputs"].get("round_trip") in RT_PROJECTIONS
        and v.get("expected", {}).get("round_trip_identity") is True
    }
    # A MIDI 1.0 RT claim is only meaningful with a declared window.
    for v in vectors.values():
        if (
            isinstance(v.get("inputs"), dict)
            and v["inputs"].get("round_trip") == "midi1"
            and v["inputs"].get("round_trip_window") is None
        ):
            problems.add(rel, f"vector {v['id']}: MIDI 1.0 RT without a declared window")
    missing_rt = sorted(RT_PROJECTIONS - rt_seen)
    if missing_rt:
        problems.add(
            rel,
            f"no passing round-trip-invertibility vector for {missing_rt}; RT must be "
            "vector-proven for MIDI 1.0, MIDI 2.0-UMP and OSC",
        )
    collisions = [
        v
        for v in vectors.values()
        if isinstance(v.get("inputs"), dict) and "collision_pair" in v["inputs"]
    ]
    if not collisions:
        problems.add(
            rel,
            "no enharmonic-collision vector; the DoD requires one proving that "
            "(note_number, channel) - not the bare note number - is the invertible unit",
        )

    range_rows = [r for r in records.values() if r.get("subject") == "range_edge_policy"]
    if range_rows:
        for row in range_rows:
            statement = str(row.get("statement", ""))
            if CLAMP_WRAP_RE.search(statement) and not NEGATION_TOKENS.search(statement):
                problems.add(
                    rel,
                    f"record {row['id']}: range-edge statement permits clamp/wrap (B9 violation)",
                )
            if "omit" not in statement.lower() and not _b9_revision_authorised(records):
                problems.add(
                    rel, f"record {row['id']}: range-edge policy must state omission (B9)"
                )


# --------------------------------------------------------------------------
# Entry point
# --------------------------------------------------------------------------


def run(root: pathlib.Path, mode: str) -> tuple[int, list[str], str]:
    final = mode == "final"
    problems = Problems()

    manifest_rows = load_collection(root / MANIFEST_FILE, problems, check_canonical=final)
    source_rows = load_collection(root / DATA_FILES["sources"], problems, check_canonical=final)
    record_rows = load_collection(root / DATA_FILES["records"], problems, check_canonical=final)
    vector_rows = load_collection(
        root / DATA_FILES["test_vectors"], problems, check_canonical=final
    )
    behavior_rows = load_collection(
        root / DATA_FILES["behavior_contract_map"], problems, check_canonical=final
    )
    implementation_contract_rows = load_collection(
        root / DATA_FILES["implementation_contract"], problems, check_canonical=final
    )

    validate_manifest(manifest_rows, problems, final)
    sources = validate_sources(source_rows, problems)
    records = validate_records(record_rows, sources, problems)
    vectors = validate_vectors(vector_rows, sources, records, problems)
    behaviors = validate_behaviors(behavior_rows, sources, records, vectors, problems, final)
    validate_implementation_contract(implementation_contract_rows, sources, problems)

    if final:
        validate_final_extras(records, vectors, behaviors, problems)

    summary = (
        f"{len(manifest_rows)} manifest, {len(source_rows)} sources, "
        f"{len(record_rows)} records, {len(vector_rows)} vectors, "
        f"{len(behavior_rows)} behaviors, "
        f"{len(implementation_contract_rows)} implementation-contract rows"
    )
    return (1 if problems else 0), problems.errors, summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("incremental", "final"), required=True)
    parser.add_argument(
        "--root",
        default=str(DEFAULT_ROOT),
        help="canonical-data root (default: Specs/RealTimeExport)",
    )
    args = parser.parse_args(argv)

    root = pathlib.Path(args.root)
    code, errors, summary = run(root, args.mode)
    for error in errors:
        print(f"ERROR {error}", file=sys.stderr)
    if code:
        print(f"FAIL [{args.mode}] {root}: {summary}; {len(errors)} problem(s)")
    else:
        print(f"OK [{args.mode}] {root}: {summary}")
    return code


if __name__ == "__main__":
    raise SystemExit(main())
