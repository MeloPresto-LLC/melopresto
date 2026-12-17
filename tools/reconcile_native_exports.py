#!/usr/bin/env python3
# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Regenerate stale native exports and receipts against their original source."""

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

from lxml import etree

from tools.musicxml_to_melo.native_batch import _convert, _snapshot
from tools.musicxml_to_melo.preanalyzed_satb import _validate


def reconcile(batch_root, output_root, score, schema_root, work_ids):
    summary = json.loads((batch_root / "native-batch-summary.json").read_text())
    selected = set(work_ids)
    assert len(selected) == len(work_ids), "duplicate work selection"
    assert selected <= {row["work_id"] for row in summary["receipts"]}, "unknown work"
    repaired = []
    for index, row in enumerate(summary["receipts"]):
        work = row["work_id"]
        if work not in selected:
            continue
        source = Path(row["source"])
        native = batch_root / work / (work + ".mscz")
        delivered = batch_root / work / (work + ".roundtrip.musicxml")
        target = output_root / work / delivered.name
        before_hash = hashlib.sha256(native.read_bytes()).hexdigest()
        _convert(score, native, target)
        assert hashlib.sha256(native.read_bytes()).hexdigest() == before_hash, "native source changed"
        expected, old, actual = _snapshot(source), _snapshot(delivered), _snapshot(target)
        assert all(old[key] == actual[key] for key in old if key != "states"), "unexpected non-state change"
        semantic = {key: expected[key] == actual[key] for key in expected}
        assert all(semantic.values()), f"source/native mismatch: {work}: {semantic}"
        # Preserve the delivered engraving and metadata. Refresh only the
        # stale ambit values from the actual native exporter, then require
        # the complete snapshot to equal that export and the source.
        retained = etree.parse(str(delivered))
        exported = etree.parse(str(target))
        selector = '//*[local-name()="tonic-ambit"]'
        old_ambits, fresh_ambits = retained.xpath(selector), exported.xpath(selector)
        assert len(old_ambits) == len(fresh_ambits), "ambit event count changed"
        for old_ambit, fresh_ambit in zip(old_ambits, fresh_ambits):
            old_ambit.text = fresh_ambit.text
        retained.write(str(target), encoding="utf-8", xml_declaration=True)
        assert _snapshot(target) == actual, "other state differences need diagnosis"
        validation = _validate(target, schema_root)
        assert all(check["passed"] for check in validation.values()), f"invalid export: {work}"
        updated = {**row, "status": "passed", "semantic_roundtrip": semantic, "validation": validation,
                   "reconciliation": {"generator": "tools.reconcile_native_exports", "native_sha256": before_hash,
                                      "export_sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
                                      "previous_differences": [key for key in old if old[key] != actual[key]]}}
        (target.parent / "native-receipt.json").write_text(json.dumps(updated, indent=2) + "\n")
        summary["receipts"][index] = updated
        repaired.append(work)
        print(work, "source/native/export parity passed", flush=True)
    summary["status_counts"] = dict(Counter(row["status"] for row in summary["receipts"]))
    summary["reconciliation"] = {"generator": "tools.reconcile_native_exports", "score": str(score), "repaired_works": repaired}
    (output_root / "native-batch-summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("batch-root", "output-root", "score", "schema-root"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--work-id", action="append", required=True)
    args = parser.parse_args()
    reconcile(args.batch_root, args.output_root, args.score, args.schema_root, args.work_id)


if __name__ == "__main__":
    main()
