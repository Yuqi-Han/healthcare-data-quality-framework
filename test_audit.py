import unittest
from audit import source, mask, compare, policy, batch, review
from formats import roundtrip, FORMATS


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.c = policy()
        self.s = source()
        self.t = mask(self.s, self.c)

    def test_formatted(self):
        for f in FORMATS:
            with self.subTest(f=f):
                self.assertEqual(roundtrip(f, self.t), self.t)

    def test_no_signoff(self):
        self.c["scope"]["approval"] = "pending"
        with self.assertRaises(ValueError):
            mask(self.s, self.c)

    def test_metadata_drift(self):
        self.s[0]["note"] = "extra"
        with self.assertRaises(ValueError):
            mask(self.s, self.c)

    def test_disabled_mask(self):
        self.c["member_id"]["action"] = "keep"
        with self.assertRaises(ValueError):
            mask(self.s, self.c)

    def test_missing_row(self):
        with self.assertRaises(ValueError):
            compare(self.s, self.t[1:], self.c)

    def test_duplicate_key(self):
        self.t[0]["record_id"] = self.t[1]["record_id"]
        with self.assertRaises(ValueError):
            compare(self.s, self.t, self.c)

    def test_overflow(self):
        self.s[0]["surname"] = "A" * 15
        with self.assertRaises(ValueError):
            roundtrip("Fixed", self.s)

    def test_cross_row(self):
        self.assertEqual(
            batch(self.c, "refresh")[1],
            [("CSV", "R0010", "HIGH_MATCH", 80, "member_id|email", "member_id|email")],
        )

    def test_low_risk_still_held(self):
        self.assertEqual([f[3] for f in batch(self.c, "incident")[1]], [15, 35, 0, 5])

    def test_recovery(self):
        for stage in ("replay", "recovery"):
            self.assertFalse(batch(self.c, stage)[1])

    def test_queue(self):
        self.assertEqual(
            [r[3] for r in review()], ["confirmed", "false_positive", "pending"]
        )

    def test_reordering(self):
        self.assertFalse(compare(self.s, self.t[::-1], self.c))

    def test_normalization(self):
        self.t[2]["email"] = self.s[1]["email"].upper()
        self.assertEqual(compare(self.s, self.t, self.c)[0][2], 35)

    def test_business_field_only(self):
        self.t[0]["plan"] = "BASIC"
        self.assertEqual(
            compare(self.s, self.t, self.c), [("R0001", "CHECKOUT", 0, "", "plan")]
        )
