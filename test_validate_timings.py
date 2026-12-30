#!/usr/bin/env python3
"""Checks for the timing validator. Run with: python3 -m unittest -v"""

import copy
import json
import unittest
from pathlib import Path

from validate_timings import coverage, validate

EXAMPLE = json.loads((Path(__file__).parent / "data" / "example-timing.json").read_text(encoding="utf-8"))


def broken(mutate):
    document = copy.deepcopy(EXAMPLE)
    mutate(document)
    return validate(document)


class ValidatorTests(unittest.TestCase):
    def test_the_shipped_example_is_valid(self):
        report = validate(EXAMPLE)
        self.assertTrue(report.ok, [str(p) for p in report.problems])
        self.assertEqual(3, report.segments)

    def test_coverage_counts_verses_and_spans(self):
        self.assertEqual({"reader": "example-reader", "surah": 36, "verses": 1, "segments": 3, "duration_ms": 2400}, coverage(EXAMPLE))

    def test_missing_schema_is_rejected(self):
        self.assertFalse(broken(lambda d: d.pop("schema")).ok)

    def test_surah_outside_the_book_is_rejected(self):
        self.assertFalse(broken(lambda d: d.update(surah=115)).ok)

    def test_unreviewed_verse_is_rejected(self):
        self.assertFalse(broken(lambda d: d["ayahs"]["36:1"].update(listeningReviewed=False)).ok)

    def test_missing_provenance_is_rejected(self):
        self.assertFalse(broken(lambda d: d["ayahs"]["36:1"].update(provenance="   ")).ok)

    def test_a_short_digest_is_rejected(self):
        self.assertFalse(broken(lambda d: d["ayahs"]["36:1"].update(sha256="abc")).ok)

    def test_overlapping_segments_are_rejected(self):
        def overlap(d):
            d["ayahs"]["36:1"]["segments"] = [[0, 1, 0, 900], [1, 2, 600, 1400], [2, 3, 1400, 2400]]
        self.assertFalse(broken(overlap).ok)

    def test_a_backwards_segment_is_rejected(self):
        def backwards(d):
            d["ayahs"]["36:1"]["segments"] = [[0, 1, 0, 600], [1, 2, 700, 700], [2, 3, 700, 2400]]
        self.assertFalse(broken(backwards).ok)

    def test_verses_out_of_order_are_rejected(self):
        def misnumbered(d):
            d["ayahs"]["36:1"]["segments"] = [[1, 1, 0, 600], [0, 2, 600, 1400], [2, 3, 1400, 2400]]
        self.assertFalse(broken(misnumbered).ok)

    def test_a_verse_too_short_to_be_spoken_is_rejected(self):
        def tiny(d):
            d["ayahs"]["36:1"]["segments"] = [[0, 1, 0, 100], [1, 2, 100, 200], [2, 3, 200, 250]]
        self.assertFalse(broken(tiny).ok)

    def test_strict_mode_wants_the_word_count(self):
        document = copy.deepcopy(EXAMPLE)
        document["ayahs"]["36:1"].pop("wordCount")
        self.assertTrue(validate(document).ok)
        self.assertFalse(validate(document, strict=True).ok)


if __name__ == "__main__":
    unittest.main()
