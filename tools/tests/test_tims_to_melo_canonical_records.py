# SPDX-FileCopyrightText: 2026 Jim Plamondon
# SPDX-License-Identifier: Apache-2.0
"""Canonical-row mechanics have one shared authority."""

from tools.tims_to_melo import canonical_records


def test_shared_record_helpers_live_only_in_canonical_records() -> None:
    from tools.tims_to_melo import convert_dcml

    for name in (
        "canonical_name_digest",
        "_write_json",
        "_replace_corpus_rows",
        "_normalizer_fields",
        "canonical_structure_fields",
        "attach_adjudications",
    ):
        assert hasattr(canonical_records, name), name
        assert not hasattr(convert_dcml, name), name
