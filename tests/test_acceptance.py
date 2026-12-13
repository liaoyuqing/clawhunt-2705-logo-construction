#!/usr/bin/env python3
"""Acceptance tests: wrap tools/check.py and assert the measured values.

    python -m unittest discover -s tests -v
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, *args],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


class Acceptance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.proc = run("tools/check.py")
        cls.report = json.loads((ROOT / "docs" / "checks" / "report.json").read_text(encoding="utf-8"))
        cls.rows = {row["check"]: row for row in cls.report["rows"]}

    def test_checker_exits_zero(self):
        self.assertEqual(self.proc.returncode, 0, self.proc.stdout + self.proc.stderr)
        self.assertTrue(self.report["passed"])
        self.assertEqual(self.report["failed"], 0)

    def test_three_frames(self):
        row = self.rows["page 01 has 3 construction frames"]
        self.assertTrue(row["ok"])
        self.assertIn("01", row["detail"])
        self.assertIn("03", row["detail"])

    def test_pdf_pages(self):
        row = self.rows["construct.pdf renders 5 pages (cover+3+params)"]
        self.assertTrue(row["ok"])
        self.assertIn("pages=5", row["detail"])

    def test_dimension_count_and_syntax(self):
        self.assertTrue(self.rows["every dimension is X-multiple or mm/px value"]["ok"])
        self.assertIn("dims=21", self.rows["every dimension is X-multiple or mm/px value"]["detail"])

    def test_hard_edged_pngs(self):
        for size in (16, 24, 32):
            row = self.rows["small-%d@1x.png is 1-bit hard-edged (no blend)" % size]
            self.assertTrue(row["ok"], row)
            self.assertIn("alpha=[255]", row["detail"])

    def test_token_references(self):
        row = self.rows["painted shapes reference the design tokens"]
        self.assertTrue(row["ok"], row)
        self.assertGreaterEqual(int(row["detail"].split("refs=")[1].split()[0]), 80)

    def test_rebuild_is_deterministic(self):
        target = ROOT / "logo" / "master-mark.svg"
        before = hashlib.sha256(target.read_bytes()).hexdigest()
        proc = run("tools/build.py")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        after = hashlib.sha256(target.read_bytes()).hexdigest()
        self.assertEqual(before, after)
        again = run("tools/check.py")
        self.assertEqual(again.returncode, 0, again.stdout + again.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)