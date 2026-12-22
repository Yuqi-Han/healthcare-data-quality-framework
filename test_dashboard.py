from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

import run
from audit import mask, policy, source
from dashboard import PAGES


class DashboardTests(unittest.TestCase):
    def test_stable_tokens_after_reordering(self):
        rows = source()
        self.assertEqual(mask(rows, policy()), mask(rows[::-1], policy())[::-1])

    def test_empty_source(self):
        with self.assertRaises(ValueError):
            mask([], policy())

    def test_release_cycle(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(run, "ROOT", Path(tmp)):
            results = [run.run(s) for s in run.STAGES]
            self.assertEqual(results, ["HOLD", "PASS", "HOLD", "PASS"])
            page = (Path(tmp) / "reports/refresh/dashboard.html").read_text(
                encoding="utf8"
            )
            self.assertIn("HIGH_MATCH", page)
            self.assertNotIn("source25@example.invalid", page)
            self.assertNotIn("M00025", page)

    def test_report_links(self):
        root = Path(__file__).resolve().parent / "reports"
        for stage in PAGES:
            page = root / stage / "dashboard.html"
            text = page.read_text(encoding="utf8")
            self.assertNotIn("{{", text)
            self.assertIn('<span class="kw">SELECT</span>', text)
            for target in re.findall('href="([^"]+)"', text):
                self.assertTrue((page.parent / target).is_file(), target)
