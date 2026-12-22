from pathlib import Path
import tempfile
import unittest

from audit import compare, mask, policy, review, source
from delivery import checkout, fixture


class ReturnTests(unittest.TestCase):
    def setUp(self):
        self.cfg = policy()
        self.files = fixture("replay", self.cfg)

    def check(self):
        return checkout(self.files, self.cfg)

    def test_manual_review_precedes_receipt(self):
        result = self.check()
        token = result.fingerprint
        self.assertEqual(len(result.samples), 9)
        self.assertEqual(result.handoff(receipt=token), "REVIEW_REQUIRED")
        self.assertEqual(result.handoff(token), "AWAITING_RECEIPT")
        self.assertEqual(result.handoff(token, token), "ACKNOWLEDGED")

    def test_same_details_different_bytes_need_review(self):
        token = self.check().fingerprint
        self.files["east.psv"] = self.files["east.psv"].replace(b"\n", b"\r\n")
        self.assertEqual(self.check().handoff(token, token), "REVIEW_REQUIRED")

    def test_policy_change_invalidates_review(self):
        token = self.check().fingerprint
        self.cfg["scope"]["version"] = "3.1"
        self.assertEqual(self.check().handoff(token, token), "REVIEW_REQUIRED")

    def test_empty_and_bad_trailer_reported_together(self):
        result = checkout(fixture("incident", self.cfg), self.cfg)
        self.assertEqual(
            [f.problem for f in result.findings],
            ["Empty file", "Control totals differ", "V&V incomplete"],
        )
        self.assertEqual(
            result.handoff(result.fingerprint, result.fingerprint), "BLOCKED"
        )

    def test_missing_and_extra_cannot_cancel(self):
        self.files["extra.psv"] = self.files.pop("west.psv")
        problems = [f.problem for f in self.check().findings]
        self.assertIn("Missing file", problems)
        self.assertIn("Unexpected file", problems)

    def test_malformed_input_stays_out_of_evidence(self):
        for payload in (
            b"private",
            b"\xff",
            b"H\nD\nT",
            self.files["east.psv"].replace(b"D|", b"D|extra|"),
        ):
            with self.subTest(size=len(payload)):
                self.files["east.psv"] = payload
                result = self.check()
                self.assertEqual(result.findings[0].problem, "Invalid layout")
                self.assertNotIn("private", str(result))

    def test_offsetting_errors_keep_the_total(self):
        self.files["west.psv"] = (
            self.files["west.psv"]
            .replace(b"|11900\n", b"|11899\n", 1)
            .replace(b"|8250\n", b"|8251\n", 1)
        )
        self.assertEqual(
            [f.problem for f in self.check().findings], ["Premium changed"]
        )

    def test_duplicate_with_same_row_count(self):
        self.files["east.psv"] = self.files["east.psv"].replace(b"R0002", b"R0001")
        self.assertEqual(self.check().findings[0].problem, "Key mismatch")

    def test_trailer_excludes_header_and_footer(self):
        self.files["east.psv"] = self.files["east.psv"].replace(b"T|40|", b"T|42|")
        self.assertEqual(self.check().findings[0].problem, "Control totals differ")

    def test_cross_file_copy_outside_spot_check(self):
        result = checkout(fixture("refresh", self.cfg), self.cfg)
        self.assertNotIn("R0010", [r[2] for r in result.samples])
        self.assertEqual(result.findings[0].problem, "R0010 · RESIDUAL (35)")
        self.assertNotIn("source91", str(result))

    def test_separate_sources_do_not_inflate_score(self):
        rows = source()
        target = mask(rows, self.cfg)
        target[0]["member_id"] = rows[5]["member_id"]
        target[0]["email"] = rows[10]["email"]
        self.assertEqual(
            compare(rows, target, self.cfg)[0][1:4], ("RESIDUAL", 45, "member_id|email")
        )

    def test_shared_surname_counted_once(self):
        rows = source()
        rows[1]["surname"] = rows[0]["surname"]
        target = mask(rows, self.cfg)
        target[3]["surname"] = rows[1]["surname"]
        self.assertEqual(compare(rows, target, self.cfg)[0][2], 15)

    def test_unflagged_artifact_cannot_be_closed(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "decisions.csv"
            path.write_text("artifact_id,decision,reason\nA04,confirmed,Demo\n")
            with self.assertRaisesRegex(ValueError, "unflagged"):
                review(path)
