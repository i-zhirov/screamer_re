"""Tests for the record-run parity measurement.

Usage:
    python3 -m unittest discover -s tools/rebuild/tests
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
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import measure_run_parity  # noqa: E402


class RatioTestCase(unittest.TestCase):
    def test_ratio_is_the_dosker_seconds_over_the_docker_seconds(self) -> None:
        self.assertEqual(measure_run_parity.ratio(600.0, 900.0), 1.5)

    def test_ratio_rejects_a_non_positive_baseline(self) -> None:
        with self.assertRaises(ValueError):
            measure_run_parity.ratio(0.0, 10.0)
        with self.assertRaises(ValueError):
            measure_run_parity.ratio(-1.0, 10.0)


class VerdictTestCase(unittest.TestCase):
    def test_verdict_passes_at_the_limit(self) -> None:
        self.assertEqual(measure_run_parity.verdict(600.0, 1200.0), "pass")

    def test_verdict_fails_above_the_limit(self) -> None:
        self.assertEqual(measure_run_parity.verdict(600.0, 1200.1), "fail")

    def test_verdict_accepts_a_custom_limit(self) -> None:
        self.assertEqual(measure_run_parity.verdict(600.0, 900.0, limit=1.5), "pass")


class RecordTestCase(unittest.TestCase):
    def test_record_holds_the_measured_fields(self) -> None:
        entry = measure_run_parity.record(
            "linux-x86_64", "run", "qemu-test", 600.0, 900.0
        )
        self.assertEqual(entry["host"], "linux-x86_64")
        self.assertEqual(entry["command"], "run")
        self.assertEqual(entry["qemu"], "qemu-test")
        self.assertEqual(entry["docker_s"], 600.0)
        self.assertEqual(entry["dosker_s"], 900.0)
        self.assertEqual(entry["ratio"], 1.5)
        self.assertEqual(entry["verdict"], "pass")


class MainTestCase(unittest.TestCase):
    def arguments(self, path: Path, docker: str = "600", dosker: str = "900") -> list[str]:
        return [
            "--docker-seconds",
            docker,
            "--dosker-seconds",
            dosker,
            "--host",
            "linux-x86_64",
            "--command",
            "run",
            "--qemu",
            "qemu-test",
            "--out",
            str(path),
        ]

    def test_main_writes_the_record(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nested" / "parity.json"
            code = measure_run_parity.main(self.arguments(path))
            self.assertEqual(code, 0)
            self.assertTrue(path.exists())
            self.assertEqual(
                json.loads(path.read_text()),
                {
                    "host": "linux-x86_64",
                    "command": "run",
                    "qemu": "qemu-test",
                    "docker_s": 600.0,
                    "dosker_s": 900.0,
                    "ratio": 1.5,
                    "verdict": "pass",
                },
            )

    def test_main_prints_the_measured_values(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "parity.json"
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                measure_run_parity.main(self.arguments(path))
            printed = output.getvalue()
            self.assertIn("parity: pass ratio 1.5", printed)
            self.assertNotIn("<function", printed)

    def test_main_returns_one_for_a_failed_ratio(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "parity.json"
            code = measure_run_parity.main(self.arguments(path, "600", "1201"))
            self.assertEqual(code, 1)
            self.assertEqual(json.loads(path.read_text())["verdict"], "fail")

    def test_main_returns_two_for_a_non_positive_baseline(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "parity.json"
            with contextlib.redirect_stderr(io.StringIO()):
                code = measure_run_parity.main(self.arguments(path, "0", "10"))
            self.assertEqual(code, 2)
            self.assertFalse(path.exists())


if __name__ == "__main__":
    unittest.main()
