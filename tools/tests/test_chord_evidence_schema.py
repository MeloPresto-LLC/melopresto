# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
import json
from pathlib import Path
import pytest
from jsonschema import Draft202012Validator, ValidationError
from tools.tims_to_melo.stream_rows import rows, write

ROOT = Path(__file__).resolve().parents[2]


def test_kernel_transport_schema_accepts_fixture_and_rejects_coordinate_type_drift():
    schema = json.loads((ROOT / 'Specs/schemas/chord-evidence-v1.schema.json').read_text())
    validator = Draft202012Validator(schema)
    validator.check_schema(schema)
    proof = json.loads((ROOT / 'Libraries/melo/crates/melo-api/tests/fixtures/chord-evidence.json').read_text())
    validator.validate(proof)
    proof['observation']['notes'][0]['n_gen'] = 'Re'
    with pytest.raises(ValidationError):
        validator.validate(proof)


def test_streamed_partition_crosses_buffer_boundaries_and_refuses_truncation(tmp_path):
    source = tmp_path / 'rows.json'
    expected = [{'ordinal':i, 'source':'é,]"' * 18000} for i in range(3)]
    write(source, iter(expected))
    assert list(rows(source)) == expected
    source.write_text(source.read_text()[:-3])
    with pytest.raises((ValueError, json.JSONDecodeError)):
        list(rows(source))


def test_kernel_transport_accepts_harmonic_timeline_and_rejects_mixed_claim():
    schema = json.loads((ROOT / 'Specs/schemas/chord-evidence-v1.schema.json').read_text())
    validator = Draft202012Validator(schema)
    proof = json.loads((ROOT / 'Libraries/melo/crates/melo-api/tests/fixtures/harmonic-evidence.json').read_text())
    validator.validate(proof)
    proof['observation'] = proof['observations'][0]['observation']
    with pytest.raises(ValidationError):
        validator.validate(proof)
