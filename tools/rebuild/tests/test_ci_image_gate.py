"""Tests for the whole-image gate helper.

Usage:
    python3 -m unittest discover -s tools/rebuild/tests -p 'test_ci_image_gate.py'
"""
from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import ci_image_gate  # noqa: E402


class VerdictTestCase(unittest.TestCase):
    def test_known_gap_for_unmodeled(self) -> None:
        self.assertEqual(ci_image_gate.verdict(1, "unmodeled"), "known-gap")

    def test_false_pass_for_an_identical_compare(self) -> None:
        self.assertEqual(ci_image_gate.verdict(0, "unmodeled"), "false-pass")

    def test_false_pass_for_an_identical_coverage(self) -> None:
        self.assertEqual(ci_image_gate.verdict(1, "identical"), "false-pass")

    def test_error_for_a_different_coverage(self) -> None:
        self.assertEqual(ci_image_gate.verdict(1, "different"), "error")

    def test_error_for_an_absent_coverage(self) -> None:
        self.assertEqual(ci_image_gate.verdict(1, "absent"), "error")

    def test_error_for_an_unexpected_compare_code(self) -> None:
        self.assertEqual(ci_image_gate.verdict(2, "unmodeled"), "error")

    def test_error_for_an_unknown_coverage_verdict(self) -> None:
        self.assertEqual(ci_image_gate.verdict(1, "other"), "error")


class MainTestCase(unittest.TestCase):
    def write_coverage(self, directory: str, verdict: str) -> Path:
        path = Path(directory) / "image_coverage.json"
        path.write_text(json.dumps({"verdict": verdict}) + "\n")
        return path

    def test_main_reads_the_coverage_record(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = self.write_coverage(directory, "unmodeled")
            code = ci_image_gate.main(
                ["--compare-code", "1", "--coverage", str(path)]
            )
            self.assertEqual(code, 0)

    def test_main_returns_one_for_a_false_pass(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = self.write_coverage(directory, "identical")
            with contextlib.redirect_stderr(io.StringIO()):
                code = ci_image_gate.main(["--coverage", str(path)])
            self.assertEqual(code, 1)

    def test_main_returns_one_for_a_missing_coverage_record(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "absent.json"
            with contextlib.redirect_stderr(io.StringIO()):
                code = ci_image_gate.main(["--coverage", str(path)])
            self.assertEqual(code, 1)


if __name__ == "__main__":
    unittest.main()
