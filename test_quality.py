import unittest
from collections import Counter
from encounters import validate, sample, RULES, valid_date


class QualityTests(unittest.TestCase):
    def test_dirty_batch(self):
        findings = validate(*sample())
        self.assertEqual(len(findings), 31)
        self.assertEqual(len({f[0] for f in findings}), 30)
        counts = Counter(f[2] for f in findings)
        self.assertEqual(counts, {**dict.fromkeys(RULES, 1), "DQ02": 2, "DQ04": 21})

    def test_clean(self):
        self.assertEqual(validate(*sample(True)), [])

    def test_dates(self):
        self.assertTrue(valid_date("2024-02-29"))
        for d in ["2025-02-29", None, "20250101", "2025-1-1"]:
            self.assertFalse(valid_date(d))

    def test_multiple_findings(self):
        self.assertEqual(
            [f[2] for f in validate(*sample()) if f[0] == 3], ["DQ02", "DQ03"]
        )

    def test_null_ids_are_not_duplicates(self):
        row = [None, "P1", "2025-01-01", None, "open"]
        self.assertEqual([i[2] for i in validate(["P1"], [row, row])], ["DQ01", "DQ01"])

    def test_empty_input(self):
        with self.assertRaises(ValueError):
            validate(["P1"], [])

    def test_manual_repair_preserves_other_findings(self):
        patients, rows = sample()
        rows[3][1] = "P003"
        self.assertEqual(len(validate(patients, rows)), 30)
