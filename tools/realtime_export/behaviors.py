# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""The behaviour-to-contract map (plan section 8): twelve behaviours, twelve symbols.

Test-vector lists are derived from the vectors themselves so the two cannot drift.
"""

from __future__ import annotations


def B(bid, behavior, projs, reqs, recs, syms, vecs, src, notes):
    return {"id": bid, "behavior": behavior, "projections": projs, "requirement_ids": reqs,
            "record_ids": recs, "contract_symbols": syms, "test_vector_ids": vecs,
            "source": src, "status": "verified", "notes": notes}

DEC = "SRC-DEC-D1-D10"; CP = "SRC-COMPUTED-PROJ"; CJ = "SRC-COMPUTED-JKARRAY"
M1 = "SRC-MIDI1-DETAILED"; UMP = "SRC-UMP-1-1-2"; PROF = "SRC-CI-PROFILES-1-1"
PE = "SRC-CI-PE-1-2"; CI = "SRC-MIDICI-1-2"; O10 = "SRC-OSC-1-0"; JS = "SRC-MELOSCHEMA"
KJ = "SRC-KERNEL-MELOSOUND"; KA = "SRC-KERNEL-API"; KT = "SRC-KERNEL-DTTUNING"
MPE = "SRC-MPE-10"; MTS = "SRC-MTS"; R2119 = "SRC-RFC2119"


_BEHAVIORS = [
 B("BHV-01","Preserve the signed rank-2 lattice identity in one shared event model, so that every projection derives from the same identity rather than from another projection.",
   ["shared","cross_projection"],["B1", "B5", "B12", "D3", "RTE-001", "RTE-002", "RTE-007", "RTE-022", "RTE-023"],
   ["REC-A01-01","REC-A01-02","REC-A01-03","REC-A01-04","REC-A02-04","REC-A05-03","REC-A05-04","REC-A09-01","REC-A09-04","REC-A06-01","REC-E10-01","REC-E10-02"],
   ["LatticePoint","VoiceId","ExportEvent"],[],[DEC,KA,CJ],
   "The identity is the event. Note numbers, channels and OSC arguments are all derived views of it."),
 B("BHV-02","Compute the MIDI 1.0 note number N1, run the note lifecycle, and apply transposition by renumbering because MIDI 1.0 has no anchor.",
   ["midi1"],["B1", "B5", "B9", "D1", "D3", "RTE-007", "RTE-013", "RTE-010", "RTE-024", "RTE-025"],
   ["REC-A02-01","REC-A02-02","REC-A02-03","REC-A02-04","REC-A02-05","REC-A02-06","REC-B01-01","REC-B01-02","REC-B01-04","REC-B02-01"],
   ["ExportEvent","SoundingPitch","CompatibilityReport"],[],[DEC,M1,CP],
   "The protocol-neutral event carries final pitch; the MIDI codec later records every quantization or omission in the compatibility report."),
 B("BHV-03","Compute the accidental level L, the nominal N2, the channel spelling, the extended-bank bound and the overflow behaviour on MIDI 2.0.",
   ["midi2_ump"],["B1", "B5", "D5", "RTE-014", "RTE-015", "RTE-010", "RTE-024", "RTE-025"],
   ["REC-A03-01","REC-A03-02","REC-A03-03","REC-A03-04","REC-A02-05","REC-A02-06","REC-B01-04","REC-C01-01","REC-C01-02","REC-C02-01"],
   ["LatticePoint","ExportEvent","OutputMode","ExportDiagnostic"],[],[DEC,UMP,PROF],
   "N2 is subject to the same 7-bit note-number gate as N1, so MIDI 2.0 does not escape the range edge."),
 B("BHV-04","Represent the exact live Dynamic-Tonality frame and derive the Tone-Diamond controls, including the clip that precedes derivation.",
   ["shared","midi1","midi2_ump","osc"],["B1", "B5", "B10", "D6", "RTE-003", "RTE-004", "RTE-015", "RTE-016", "RTE-019"],
   ["REC-A04-01","REC-A04-02","REC-A04-03","REC-A04-04","REC-A04-05","REC-A05-01","REC-A05-02","REC-A06-01","REC-A06-02","REC-B03-01","REC-C03-02","REC-C03-04","REC-D01-01","REC-D02-02","REC-E03-01","REC-E04-01"],
   ["DtDefinition","DtTuning","DtSnapshot","TemperamentFingerprint"],[],[DEC,KJ,KT],
   "Exact monzo-based identity and current numeric tuning are distinct structures that commit together as one revision."),
 B("BHV-05","Apply Movable-Re0 transposition so that lattice identities stay invariant and only the reference frame moves.",
   ["shared","midi1","midi2_ump","osc"],["B1", "B5", "D4", "RTE-005", "RTE-024"],
   ["REC-A02-03","REC-A01-01","REC-A09-02"],
   ["DtTuning","SoundingPitch"],[],[DEC,M1,CP],
   "On MIDI 2.0 transposition never touches the note stream; on MIDI 1.0 it is baked into the note numbers of notes struck afterwards."),
 B("BHV-06","Carry optional raw per-note and per-device expression without prescribing any musical effect.",
   ["shared","midi1","midi2_ump","osc"],["B1", "B5", "D2", "RTE-006"],
   ["REC-A07-01","REC-A07-02"],
   ["ExpressionSnapshot","LegacyControlMap","CompatibilityReport"],[],[DEC,MPE],
   "The four existing motion semantics are snapshotted once and each legacy destination is an explicit data mapping with a corresponding report result."),
 B("BHV-07","Serialise and validate the versioned OSC grammar, which is specified inside this contract rather than in a separate document.",
   ["osc"],["B1", "B2", "B5", "D9", "RTE-018", "RTE-019", "RTE-020", "RTE-012", "RTE-024"],
   ["REC-A09-03","REC-A02-05","REC-A02-06","REC-D01-01","REC-D01-02","REC-D01-03","REC-D01-04","REC-D01-05","REC-D01-06","REC-D02-01","REC-D02-02","REC-D04-01","REC-D05-01"],
   ["DtSnapshot","ExportEvent","OutputMode","ExportDiagnostic"],[],[O10,JS,CP],
   "Native OSC carries one complete versioned state structure; legacy OSC uses direct receiver addresses from a validated control map."),
 B("BHV-08","Negotiate the MeloPresto Profile and the Property-Exchange state, and fall back cleanly when the Profile is absent.",
   ["midi2_ump"],["B1", "B2", "B5", "D1", "D8", "RTE-015", "RTE-016", "RTE-017"],
   ["REC-C02-01","REC-C03-01","REC-C03-02","REC-C03-03","REC-C03-04","REC-C04-01","REC-C06-01","REC-E09-01","REC-A03-03","REC-B02-01","REC-A08-02"],
   ["CapabilityStatus","OutputCapabilities","OutputMode","CompatibilityReport"],[],[PROF,CI,PE],
   "Discovery facts retain confirmed or unknown knowledge and individual provenance before deterministic mode selection."),
 B("BHV-09","Apply timestamps, update triggers, coalescing, ordering and rate limits across all three projections.",
   ["shared","midi1","midi2_ump","osc"],["B1", "B5", "D7", "RTE-008", "RTE-009"],
   ["REC-A08-01","REC-A08-03","REC-A08-04","REC-B01-03","REC-B03-01","REC-C03-03","REC-C03-04","REC-D01-03","REC-D04-01","REC-B03-02","REC-E03-01"],
   ["SchedulerPolicy","ExportState","ExportDiagnostic"],[],[UMP,O10,M1],
   "Three bounded lanes prevent continuous or configuration traffic from starving matched note releases."),
 B("BHV-10","Initialise, snapshot, join, recover and handle stale state.",
   ["shared","midi2_ump","osc"],["B1", "B5", "D7", "D8", "RTE-008", "RTE-011"],
   ["REC-A08-01","REC-A08-02","REC-A04-04","REC-C04-01","REC-D01-04","REC-D04-01","REC-C03-04","REC-A08-04"],
   ["ExportState"],[],[CI,O10,DEC],
   "MIDI-CI Process Inquiry cannot be relied on, so the Profile defines its own snapshot request."),
 B("BHV-11","Omit invalid and out-of-range notes and expose defined diagnostics, without ever emitting a wrong pitch.",
   ["shared","midi1","midi2_ump","osc"],["B1", "B2", "B9", "RTE-010", "RTE-012", "RTE-024"],
   ["REC-B04-01","REC-A02-02","REC-A02-05","REC-A03-04","REC-C01-02","REC-D01-05","REC-A05-03","REC-A05-04","REC-B01-02","REC-B01-04"],
   ["ExportDiagnostic","CompatibilityReport"],[],[M1,MTS,CP],
   "Omission, never a clamp and never a wrap. Nothing is emitted at either end of the note, so no tracking state is required."),
 B("BHV-12","Preserve lifecycle semantics across all three projections and state the non-equivalences explicitly rather than smoothing them over.",
   ["shared","midi1","midi2_ump","osc","cross_projection"],["B1", "B4", "B5", "B12", "RTE-021", "RTE-023", "RTE-024", "RTE-025"],
   ["REC-A01-03","REC-A01-04","REC-A02-04","REC-A02-05","REC-A02-06","REC-A05-03","REC-A05-04","REC-A09-03","REC-E09-01","REC-E10-01","REC-E10-02","REC-D05-01","REC-A02-02","REC-A03-02","REC-B01-04"],
   ["LatticePoint","VoiceId","SoundingPitch","DtDefinition","DtTuning","DtSnapshot",
    "TemperamentFingerprint","ExportEvent","ExpressionSnapshot","SchedulerPolicy","ExportDiagnostic",
    "ReceiverCategory","CapabilityStatus","OutputCapabilities","OutputMode","LegacyControlMap",
    "CompatibilityReport","ExportState"],
   [],[DEC,R2119,CP],
   "Named non-equivalences: MIDI 1.0 comma-folds distinct lattice points while MIDI 2.0 does not, so its round-trip is total only on a 12-wide nGen window while MIDI 2.0 and OSC are total; MIDI 1.0 carries no DT frame at all; only OSC can express an absolute apply instant with a standard type; and at (2, +6) N1 is illegal while N2 is legal. The invertible MIDI unit is (note_number, channel), never the bare note number."),
]


def build_behaviors(vectors: list[dict]) -> list[dict]:
    """Attach each behaviour's vectors by scanning the vector set."""
    def vecs_for(bid: str) -> list[str]:
        return sorted(v["id"] for v in vectors if bid in v["behavior_ids"])

    rows = []
    for row in _BEHAVIORS:
        row = dict(row)
        row["test_vector_ids"] = vecs_for(row["id"])
        rows.append(row)
    return rows
