"""Tests for the runner selection, the progress lines, and the result write.

Usage:
    python3 -m unittest discover -s tools/rebuild/tests
"""
from __future__ import annotations

import contextlib
import io
import json
import queue
import subprocess
import sys
import tempfile
import threading
import unittest
from collections.abc import Callable
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import harness  # noqa: E402
import run  # noqa: E402
import store  # noqa: E402


class RunTestCase(unittest.TestCase):
    """A test case with a temporary store and no Docker and no DOSBox-X."""

    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.saved_functions = store.FUNCTIONS_DIR
        self.saved_modules = store.MODULES_DIR
        self.saved_log = run.LOG_DIR
        self.saved_rebuild = store.REBUILD_DIR
        self.saved_work = store.WORK_DIR
        self.saved_tools = store.TOOLS_DIR
        store.FUNCTIONS_DIR = self.root / "functions"
        store.MODULES_DIR = self.root / "modules"
        run.LOG_DIR = self.root / "logs"
        store.REBUILD_DIR = self.root / "rebuild"
        store.WORK_DIR = self.root / "work"
        store.TOOLS_DIR = self.root / "tools"
        self.original = self.root / "STARTH.EXE"
        self.original.write_bytes(b"ORIGINAL")
        store.REBUILD_DIR.mkdir(parents=True, exist_ok=True)
        store.WORK_DIR.mkdir(parents=True, exist_ok=True)
        (store.TOOLS_DIR / "rebuild").mkdir(parents=True, exist_ok=True)
        for name in ("chk.asm", "stack.asm", "cstart.c"):
            (store.REBUILD_DIR / name).write_bytes(f"shared {name}".encode())
        (store.REBUILD_DIR / "free.c").write_bytes(b"int free_(void *p) { return 0; }")
        for name in store.TOOL_FILES:
            (store.TOOLS_DIR / name).write_bytes(f"tool {name}".encode())
        (store.WORK_DIR / "free.exe").write_bytes(b"EXE")
        (store.WORK_DIR / "free.map").write_bytes(b"MAP")

    def tearDown(self) -> None:
        store.FUNCTIONS_DIR = self.saved_functions
        store.MODULES_DIR = self.saved_modules
        run.LOG_DIR = self.saved_log
        store.REBUILD_DIR = self.saved_rebuild
        store.WORK_DIR = self.saved_work
        store.TOOLS_DIR = self.saved_tools
        with run.MODULE_LOCKS_GUARD:
            run.MODULE_LOCKS.clear()
        while True:
            try:
                run.VOLUME_POOL.get_nowait()
            except queue.Empty:
                break
        self.temporary.cleanup()

    def write_record(self, address: int, record: dict) -> Path:
        path = store.record_path(address)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
        return path

    def write_module(self, name: str, record: dict) -> Path:
        path = store.module_path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n")
        return path

    def record(self, address: str, **overrides: object) -> dict:
        base: dict = {
            "address": address,
            "status": "unknown",
            "checks": [],
            "evidence": [],
            "notes": [],
        }
        base.update(overrides)
        return base

    def module(self, name: str = "free", **overrides: object) -> dict:
        base: dict = {
            "name": name,
            "exe": f"{name}.exe",
            "map": f"{name}.map",
            "sources": [{"file": "free.c", "compiler": "wcc386"}],
            "run": {
                "command": f"{name}.exe > {name}_out.txt",
                "output": f"{name}_out.txt",
                "expect": ["A"],
                "timeout": 180,
            },
        }
        base.update(overrides)
        return base

    def select(
        self,
        records: list[dict],
        modules: dict[str, dict] | None = None,
        stale_fn: Callable[[dict], bool] | None = None,
        **overrides: object,
    ) -> tuple[list[dict], list[dict]]:
        arguments: dict = {
            "function": None,
            "name": None,
            "module": None,
            "status": None,
            "stale": False,
            "next_count": None,
            "all_records": False,
        }
        arguments.update(overrides)
        return run.select_records(
            records, modules or {}, stale_fn, **arguments
        )

    def test_progress_line_pass(self) -> None:
        self.assertEqual(
            run.progress_line(
                13, 642, "0x300ec free", "PASS", "instructions 3/3, bytes 6/9"
            ),
            "[13/642] 0x300ec free: PASS (instructions 3/3, bytes 6/9)",
        )

    def test_progress_line_unnamed(self) -> None:
        self.assertEqual(
            run.progress_line(16, 642, "0x15570 (unnamed)", "SKIP", "no name"),
            "[16/642] 0x15570 (unnamed): SKIP (no name)",
        )

    def test_progress_line_no_checks(self) -> None:
        self.assertEqual(
            run.progress_line(
                17, 642, "0x2ecf8 list_create", "SKIP", "no checks declared"
            ),
            "[17/642] 0x2ecf8 list_create: SKIP (no checks declared)",
        )

    def test_progress_line_runtime_skipped(self) -> None:
        self.assertEqual(
            run.progress_line(
                18, 642, "0x300ec free", "SKIP", "the runtime is skipped"
            ),
            "[18/642] 0x300ec free: SKIP (the runtime is skipped)",
        )

    def test_progress_line_module_row(self) -> None:
        self.assertEqual(
            run.progress_line(1, 1, "driver", "PASS", "behavior"),
            "[1/1] driver: PASS (behavior)",
        )

    def test_progress_line_fail(self) -> None:
        checks = {
            "identity": {
                "verdict": "fail",
                "detail": "the instruction sequences differ",
                "instructions_equal": 22,
                "instructions_total": 22,
                "bytes_equal": 42,
                "bytes_total": 52,
            },
        }
        verdict = run.record_verdict(checks)
        detail = run.record_detail({"name": "bios_video", "checks": ["identity"]}, checks)
        self.assertEqual(verdict, "FAIL")
        self.assertEqual(detail, "instructions 22/22, bytes 42/52")
        self.assertEqual(
            run.progress_line(4, 10, "0x108e4 bios_video", verdict, detail),
            "[4/10] 0x108e4 bios_video: FAIL (instructions 22/22, bytes 42/52)",
        )

    def test_summary(self) -> None:
        self.assertEqual(
            run.summarize(["PASS", "PASS", "FAIL", "SKIP"]),
            "4 records: 2 pass, 1 fail, 1 skip",
        )
        self.assertEqual(run.summarize([]), "0 records: 0 pass, 0 fail, 0 skip")

    def test_diff_verdict_pass(self) -> None:
        for verdict in (
            "the modules are byte-identical",
            "the instruction sequences match; the differing operands are the link-time addresses",
            "the modules hold the same instructions in a different order",
        ):
            text = f"byte compare: 6 of 9 bytes equal, 3 different\nverdict: {verdict}\n"
            self.assertEqual(run.diff_verdict(text), verdict)

    def test_diff_verdict_fail(self) -> None:
        for verdict in (
            "the instruction sequences differ",
            "the rebuilt module holds one instruction the original does not: mov esp,ebp",
            "the original holds one instruction the rebuilt module does not: mov esp,ebp",
            "the instruction counts differ, 15 and 14",
        ):
            text = (
                "rebuilt:  shutmod.exe at 0x10000 (54 bytes, 15 instructions)\n"
                f"verdict: {verdict}\n"
            )
            self.assertEqual(run.diff_verdict(text), verdict)

    def test_parse_identity(self) -> None:
        text = (
            "original: STARTH.EXE at 0x300ec (9 bytes, 3 instructions)\n"
            "rebuilt:  free.exe at 0x10000 (9 bytes, 3 instructions)\n"
            "\n"
            "byte compare: 6 of 9 bytes equal, 3 different\n"
            "\n"
            "instruction compare: 3 of 3 instructions equal, 0 opcodes different,"
            " 0 operands different\n"
            "verdict: the instruction sequences match; the differing operands are"
            " the link-time addresses\n"
        )
        self.assertEqual(
            run.parse_identity(text),
            {
                "instructions_equal": 3,
                "instructions_total": 3,
                "bytes_equal": 6,
                "bytes_total": 9,
            },
        )

    def test_parse_identity_count_mismatch(self) -> None:
        text = (
            "original: STARTH.EXE at 0x128ac (52 bytes, 14 instructions)\n"
            "rebuilt:  shutmod.exe at 0x10000 (54 bytes, 15 instructions)\n"
            "\n"
            "byte compare: 44 of 52 bytes equal, 8 different\n"
            "byte count differs: 52 and 54\n"
            "\n"
            "verdict: the instruction counts differ, 14 and 15\n"
        )
        counts = run.parse_identity(text)
        self.assertEqual(counts["bytes_equal"], 44)
        self.assertEqual(counts["bytes_total"], 52)
        self.assertNotIn("instructions_total", counts)

    def test_parse_evidence(self) -> None:
        prefix = harness.EVIDENCE_PREFIX
        text = prefix + '{"a":1}\n' + prefix + '{"b":2}\n'
        self.assertEqual(run.parse_evidence(text), {"b": 2})
        self.assertEqual(run.parse_evidence("no evidence here"), {})
        self.assertEqual(run.parse_evidence(prefix + "{broken"), {})

    def test_harness_evidence_reaches_the_check(self) -> None:
        record = self.record(
            "0x300ec",
            name="free",
            status="named",
            module="free",
            checks=["build"],
        )
        self.write_record(196844, record)
        self.write_module("free", self.module())
        evidence = {
            "backend": "dosker",
            "image": "freedos:1.3",
            "image_digest": "sha256:" + "a" * 64,
            "engine": "qemu",
            "agent_version": "0.1.5",
            "exit_code": 0,
            "duration_s": 1.5,
            "output_sha256": "sha256:" + "b" * 64,
        }
        passing = ("pass", harness.evidence_line(evidence) + "\n")
        arguments = [
            "run.py",
            "run",
            "--function",
            "0x300ec",
            "--original",
            str(self.original),
        ]
        with mock.patch.object(run, "run_build", return_value=passing):
            with mock.patch.object(sys, "argv", arguments):
                with contextlib.redirect_stdout(io.StringIO()):
                    code = run.main()
        self.assertEqual(code, 0)
        stored = store.load_record(196844)
        check = stored["result"]["checks"]["build"]
        self.assertEqual(check["verdict"], "pass")
        for key, value in evidence.items():
            self.assertEqual(check[key], value)

    def test_missing_evidence_fails_a_build(self) -> None:
        record = self.record(
            "0x300ec",
            name="free",
            status="named",
            module="free",
            checks=["build"],
        )
        self.write_record(196844, record)
        self.write_module("free", self.module())
        passing = ("pass", "the module builds\n")
        arguments = [
            "run.py",
            "run",
            "--function",
            "0x300ec",
            "--no-write",
            "--original",
            str(self.original),
        ]
        output = io.StringIO()
        with mock.patch.object(run, "run_build", return_value=passing):
            with mock.patch.object(sys, "argv", arguments):
                with contextlib.redirect_stdout(output):
                    code = run.main()
        self.assertEqual(code, 1)
        self.assertIn("FAIL", output.getvalue())

    def test_failure_detail_ignores_the_evidence_line(self) -> None:
        text = (
            harness.evidence_line({"backend": "dosker"})
            + "\n"
            + "evidence: image freedos:1.3 sha256:"
            + "a" * 64
            + " engine qemu exit 1\n"
            + "the module build failed\n"
        )
        self.assertEqual(
            run._detail("fail", text, run.BUILD_DETAIL),
            "the module build failed",
        )

    def test_evidence_reaches_the_log(self) -> None:
        record = self.record(
            "0x300ec",
            name="free",
            status="named",
            module="free",
            checks=["build"],
        )
        self.write_record(196844, record)
        self.write_module("free", self.module())
        output_text = (
            harness.evidence_line({"backend": "dosker"})
            + "\n"
            + "evidence: image freedos:1.3 sha256:"
            + "a" * 64
            + " engine qemu exit 0\n"
        )
        passing = ("pass", output_text)
        arguments = [
            "run.py",
            "run",
            "--function",
            "0x300ec",
            "--no-write",
            "--original",
            str(self.original),
        ]
        with mock.patch.object(run, "run_build", return_value=passing):
            with mock.patch.object(sys, "argv", arguments):
                with contextlib.redirect_stdout(io.StringIO()):
                    code = run.main()
        self.assertEqual(code, 0)
        logs = list(run.LOG_DIR.glob("*.log"))
        self.assertEqual(len(logs), 1)
        content = logs[0].read_text()
        self.assertIn(harness.EVIDENCE_PREFIX, content)
        self.assertIn("evidence: image freedos:1.3", content)

    def test_next_selection_smallest_size(self) -> None:
        records = [
            self.record("0x300f0", name="free", status="named", size=12),
            self.record("0x300f4", name="big", status="named", size=50),
            self.record("0x300f8", name="no_size", status="named"),
            self.record("0x300fc", name="small", status="named", size=3),
            self.record("0x30100", name="tie", status="named", size=12),
        ]
        selected = run.next_selection(records, 3)
        self.assertEqual(
            [record["address"] for record in selected],
            ["0x300fc", "0x300f0", "0x30100"],
        )
        selected = run.next_selection(records, 5)
        self.assertEqual(
            [record["address"] for record in selected],
            ["0x300fc", "0x300f0", "0x30100", "0x300f4", "0x300f8"],
        )

    def test_next_selection_skips_other_status(self) -> None:
        records = [
            self.record("0x300f0", name="unknown", status="unknown", size=1),
            self.record("0x300f4", name="rebuilt", status="rebuilt", size=2),
            self.record("0x300f8", name="named", status="named", size=3),
        ]
        selected = run.next_selection(records, 3)
        self.assertEqual([record["address"] for record in selected], ["0x300f8"])

    def test_select_by_address_and_name(self) -> None:
        records = [
            self.record("0x300ec", name="free", status="named"),
            self.record("0x300f0", name="free2", status="named"),
        ]
        selected, rows = self.select(records, function=196844)
        self.assertEqual([record["address"] for record in selected], ["0x300ec"])
        self.assertEqual(rows, [])
        selected, rows = self.select(records, name="free")
        self.assertEqual([record["address"] for record in selected], ["0x300ec"])
        self.assertEqual(rows, [])

    def test_select_status_and_stale(self) -> None:
        stale = "sha256:" + "2" * 64
        records = [
            self.record(
                "0x300ec",
                name="free",
                status="named",
                module="free",
                result={"fingerprint": "sha256:" + "1" * 64},
            ),
            self.record(
                "0x300f0",
                name="current",
                status="rebuilt",
                module="free",
                result={"fingerprint": stale},
            ),
        ]
        modules = {"free": self.module()}
        stale_fn = lambda record: store.is_stale(record, stale)
        selected, rows = self.select(records, modules, stale_fn, status="named")
        self.assertEqual([record["address"] for record in selected], ["0x300ec"])
        self.assertEqual(rows, [])
        selected, rows = self.select(records, modules, stale_fn, stale=True)
        self.assertEqual([record["address"] for record in selected], ["0x300ec"])
        self.assertEqual(rows, [])

    def test_select_module_function_records(self) -> None:
        records = [
            self.record("0x300ec", name="free", module="free"),
            self.record("0x8c150", name="memcpy", module="memcpy"),
        ]
        modules = {"free": self.module(), "driver": self.module("driver")}
        selected, rows = self.select(records, modules, module="free")
        self.assertEqual([record["address"] for record in selected], ["0x300ec"])
        self.assertEqual(rows, [])

    def test_select_module_row(self) -> None:
        records = [self.record("0x300ec", name="free", module="free")]
        modules = {
            "free": self.module(),
            "driver": self.module("driver", checks=["behavior"], status="named"),
        }
        selected, rows = self.select(records, modules, module="driver")
        self.assertEqual(selected, [])
        self.assertEqual([row["name"] for row in rows], ["driver"])

    def test_select_empty_is_a_message(self) -> None:
        arguments = ["run.py", "run", "--name", "ghost"]
        output = io.StringIO()
        with mock.patch.object(sys, "argv", arguments):
            with contextlib.redirect_stdout(output):
                code = run.main()
        self.assertEqual(code, 0)
        self.assertIn("no records selected", output.getvalue())

    def test_verdict_fail_exits_1(self) -> None:
        record = self.record(
            "0x300ec",
            name="free",
            status="named",
            module="free",
            symbol="free_",
            checks=["identity"],
        )
        self.write_record(196844, record)
        self.write_module("free", self.module())
        failing = ("fail", {"verdict": "fail", "detail": "the instruction sequences differ"})
        arguments = ["run.py", "run", "--function", "0x300ec"]
        with mock.patch.object(run, "run_identity", return_value=failing):
            with mock.patch.object(sys, "argv", arguments):
                with contextlib.redirect_stdout(io.StringIO()):
                    code = run.main()
        self.assertEqual(code, 1)
        stored = store.load_record(196844)
        self.assertEqual(stored["status"], "rebuilt")
        self.assertEqual(
            stored["result"]["checks"]["identity"]["verdict"], "fail"
        )

    def test_skipped_check_writes_no_result(self) -> None:
        record = self.record(
            "0x300ec",
            name="free",
            status="named",
            module="free",
            symbol="free_",
            checks=["identity", "behavior"],
        )
        path = self.write_record(196844, record)
        self.write_module("free", self.module())
        before = path.read_text()
        failing = (
            "fail",
            {"verdict": "fail", "detail": "the instruction sequences differ"},
        )
        arguments = [
            "run.py",
            "run",
            "--function",
            "0x300ec",
            "--skip-runtime",
        ]
        with mock.patch.object(run, "run_identity", return_value=failing):
            with mock.patch.object(sys, "argv", arguments):
                with contextlib.redirect_stdout(io.StringIO()):
                    code = run.main()
        self.assertEqual(code, 1)
        self.assertEqual(path.read_text(), before)

    def test_skip_unchanged_skips_the_checks(self) -> None:
        module = self.module()
        record = self.record(
            "0x300ec",
            name="free",
            status="verified",
            module="free",
            symbol="free_",
            checks=["build", "identity", "behavior"],
        )
        record["result"] = {
            "date": "2026-10-27",
            "command": "python3 tools/rebuild/run.py run --function 0x300ec",
            "tool": "run.py",
            "source_digest": store.source_digest(module),
            "fingerprint": store.compute_fingerprint(
                record, module, original=self.original
            ),
            "checks": {"build": {"verdict": "pass", "detail": "the module builds"}},
        }
        self.write_record(196844, record)
        self.write_module("free", module)
        arguments = [
            "run.py",
            "run",
            "--function",
            "0x300ec",
            "--skip-unchanged",
            "--original",
            str(self.original),
        ]
        output = io.StringIO()
        with mock.patch.object(
            run, "run_build", side_effect=AssertionError("must not build")
        ):
            with mock.patch.object(
                run, "run_identity", side_effect=AssertionError("must not diff")
            ):
                with mock.patch.object(
                    run, "run_behavior", side_effect=AssertionError("must not run")
                ):
                    with mock.patch.object(sys, "argv", arguments):
                        with contextlib.redirect_stdout(output):
                            code = run.main()
        self.assertEqual(code, 0)
        self.assertIn(
            "PASS (the inputs are unchanged since the previous run)",
            output.getvalue(),
        )

    def test_skip_unchanged_runs_a_changed_record(self) -> None:
        module = self.module()
        record = self.record(
            "0x300ec",
            name="free",
            status="rebuilt",
            module="free",
            symbol="free_",
            checks=["identity"],
        )
        record["result"] = {
            "date": "2026-10-27",
            "command": "python3 tools/rebuild/run.py run --function 0x300ec",
            "tool": "run.py",
            "source_digest": "sha256:" + "0" * 64,
            "fingerprint": "sha256:" + "0" * 64,
            "checks": {
                "identity": {
                    "verdict": "pass",
                    "detail": "the modules are byte-identical",
                }
            },
        }
        self.write_record(196844, record)
        self.write_module("free", module)
        passing = (
            "pass",
            {
                "verdict": "pass",
                "detail": "the modules are byte-identical",
                "instructions_equal": 3,
                "instructions_total": 3,
                "bytes_equal": 6,
                "bytes_total": 9,
            },
        )
        arguments = [
            "run.py",
            "run",
            "--function",
            "0x300ec",
            "--skip-unchanged",
            "--original",
            str(self.original),
        ]
        output = io.StringIO()
        with mock.patch.object(run, "run_identity", return_value=passing):
            with mock.patch.object(sys, "argv", arguments):
                with contextlib.redirect_stdout(output):
                    code = run.main()
        self.assertEqual(code, 0)
        self.assertIn("PASS (instructions 3/3, bytes 6/9)", output.getvalue())

    def test_skip_unchanged_runs_a_record_without_result(self) -> None:
        record = self.record(
            "0x300ec",
            name="free",
            status="named",
            module="free",
            symbol="free_",
            checks=["identity"],
        )
        self.write_record(196844, record)
        self.write_module("free", self.module())
        passing = (
            "pass",
            {
                "verdict": "pass",
                "detail": "the modules are byte-identical",
                "instructions_equal": 3,
                "instructions_total": 3,
                "bytes_equal": 6,
                "bytes_total": 9,
            },
        )
        arguments = [
            "run.py",
            "run",
            "--function",
            "0x300ec",
            "--skip-unchanged",
            "--original",
            str(self.original),
        ]
        output = io.StringIO()
        with mock.patch.object(run, "run_identity", return_value=passing):
            with mock.patch.object(sys, "argv", arguments):
                with contextlib.redirect_stdout(output):
                    code = run.main()
        self.assertEqual(code, 0)
        self.assertIn("PASS (instructions 3/3, bytes 6/9)", output.getvalue())

    def test_jobs_must_be_positive(self) -> None:
        arguments = [
            "run.py",
            "run",
            "--function",
            "0x300ec",
            "--jobs",
            "0",
        ]
        output = io.StringIO()
        with mock.patch.object(sys, "argv", arguments):
            with contextlib.redirect_stderr(output):
                code = run.main()
        self.assertEqual(code, 2)
        self.assertIn("--jobs must be at least 1", output.getvalue())

    def test_jobs_with_show_is_rejected(self) -> None:
        arguments = [
            "run.py",
            "run",
            "--function",
            "0x300ec",
            "--jobs",
            "2",
            "--show",
        ]
        output = io.StringIO()
        with mock.patch.object(sys, "argv", arguments):
            with contextlib.redirect_stderr(output):
                code = run.main()
        self.assertEqual(code, 2)
        self.assertIn("--show needs --jobs 1", output.getvalue())

    def test_jobs_needs_the_dosker_backend(self) -> None:
        arguments = [
            "run.py",
            "run",
            "--function",
            "0x300ec",
            "--jobs",
            "2",
            "--backend",
            "legacy",
        ]
        output = io.StringIO()
        with mock.patch.object(sys, "argv", arguments):
            with contextlib.redirect_stderr(output):
                code = run.main()
        self.assertEqual(code, 2)
        self.assertIn("--jobs above 1 needs --backend dosker", output.getvalue())

    def test_module_lock_is_shared(self) -> None:
        first = run._module_lock("exit")
        second = run._module_lock("exit")
        third = run._module_lock("free")
        self.assertIs(first, second)
        self.assertIsNot(first, third)

    def test_failed_entry_returns_the_volume(self) -> None:
        run.VOLUME_POOL.put("v0")
        record = self.record("0x300ec", module="free", checks=["build"])
        with mock.patch.object(
            run, "_run_record", side_effect=RuntimeError("boom")
        ):
            result = run._run_entry(1, record, None, {}, mock.Mock())
        self.assertEqual(result[2], "FAIL")
        self.assertIs(result[4], False)
        self.assertEqual(run.VOLUME_POOL.get_nowait(), "v0")
        self.assertFalse(run.MODULE_LOCKS["free"].locked())

    def test_entry_holds_the_module_lock_during_the_record(self) -> None:
        locked: list[bool] = []
        record = self.record("0x300ec", module="free", checks=["build"])

        def observe(*_args: object) -> tuple[dict[str, dict], str, str, bool]:
            locked.append(run.MODULE_LOCKS["free"].locked())
            return {}, "PASS", "ok", False

        with mock.patch.object(run, "_run_record", side_effect=observe):
            run._run_entry(1, record, None, {}, mock.Mock())
        self.assertEqual(locked, [True])
        self.assertFalse(run.MODULE_LOCKS["free"].locked())

    def test_jobs_needs_toolchain_volumes(self) -> None:
        arguments = [
            "run.py",
            "run",
            "--function",
            "0x300ec",
            "--jobs",
            "2",
        ]
        output = io.StringIO()
        with mock.patch.object(sys, "argv", arguments):
            with contextlib.redirect_stderr(output):
                code = run.main()
        self.assertEqual(code, 2)
        self.assertIn(
            "--jobs above 1 needs --toolchain-volumes", output.getvalue()
        )

    def test_worker_volume_reaches_the_build_only(self) -> None:
        saved_args = list(run.HARNESS_ARGS)
        run.HARNESS_ARGS[:] = ["--backend", "dosker"]
        run.WORKER.toolchain_volume = "v1"
        completed = mock.Mock(returncode=0, stdout="", stderr="")
        try:
            with mock.patch.object(
                run.subprocess, "run", return_value=completed
            ) as started:
                run._harness("build", self.module(), False)
            build_args = started.call_args[0][0]
            self.assertIn("--toolchain-volume", build_args)
            self.assertIn("v1", build_args)
            with mock.patch.object(
                run.subprocess, "run", return_value=completed
            ) as started:
                run._harness("run", self.module(), False)
            run_args = started.call_args[0][0]
            self.assertNotIn("v1", run_args)
        finally:
            run.HARNESS_ARGS[:] = saved_args
            run.WORKER.toolchain_volume = None

    def test_jobs_runs_records_in_parallel(self) -> None:
        barrier = threading.Barrier(2)

        def worker(
            record: dict,
            row: dict | None,
            modules: dict[str, dict],
            arguments: object,
            log_lines: list[str],
        ) -> tuple[dict[str, dict], str, str, bool]:
            barrier.wait(timeout=5)
            log_lines.append(f"worked {record['address']}")
            return (
                {"identity": {"verdict": "pass", "detail": "ok"}},
                "PASS",
                "ok",
                False,
            )

        for address, name in (("0x300ec", "free"), ("0x300f8", "entry")):
            record = self.record(
                address,
                name=name,
                status="named",
                module=name,
                symbol=f"{name}_",
                checks=["identity"],
            )
            self.write_record(int(address, 16), record)
            self.write_module(name, self.module(name))
        arguments = [
            "run.py",
            "run",
            "--all",
            "--jobs",
            "2",
            "--toolchain-volumes",
            "v0,v1",
            "--no-write",
        ]
        output = io.StringIO()
        with mock.patch.object(run, "_run_record", side_effect=worker):
            with mock.patch.object(sys, "argv", arguments):
                with contextlib.redirect_stdout(output):
                    code = run.main()
        self.assertEqual(code, 0)
        self.assertFalse(barrier.broken)
        self.assertEqual(output.getvalue().count("PASS (ok)"), 2)

    def test_missing_original_exits_2(self) -> None:
        record = self.record(
            "0x300ec",
            name="free",
            status="named",
            module="free",
            symbol="free_",
            checks=["identity"],
        )
        self.write_record(196844, record)
        self.write_module("free", self.module())
        missing = self.root / "missing" / "STARTH.EXE"
        arguments = [
            "run.py",
            "run",
            "--function",
            "0x300ec",
            "--no-write",
            "--original",
            str(missing),
        ]
        output = io.StringIO()
        errors = io.StringIO()
        with mock.patch.object(sys, "argv", arguments):
            with contextlib.redirect_stdout(output):
                with contextlib.redirect_stderr(errors):
                    code = run.main()
        self.assertEqual(code, 2)
        self.assertIn("is missing", errors.getvalue())
        self.assertNotIn("FAIL", output.getvalue())

    def test_identity_accepted_default_and_strict(self) -> None:
        identical = "the modules are byte-identical"
        link_time = (
            "the instruction sequences match; the differing operands are the "
            "link-time addresses"
        )
        reordered = "the modules hold the same instructions in a different order"
        for verdict in (identical, link_time):
            self.assertTrue(run.identity_accepted(verdict, True))
            self.assertTrue(run.identity_accepted(verdict, False))
        self.assertTrue(run.identity_accepted(reordered, False))
        self.assertFalse(run.identity_accepted(reordered, True))

    def identity_stdout(self, verdict: str) -> str:
        return (
            "byte compare: 6 of 9 bytes equal, 3 different\n"
            "instruction compare: 3 of 3 instructions equal, "
            "0 opcodes different, 0 operands different\n"
            f"verdict: {verdict}\n"
        )

    def test_compatibility_module_is_skipped(self) -> None:
        record = {
            "address": "0x1",
            "name": "formatter",
            "module": "formatter",
            "checks": ["identity"],
        }
        checks, verdict, detail, write = run._run_record(
            record, None, {}, mock.Mock(), []
        )
        self.assertEqual(checks, {})
        self.assertEqual(verdict, "SKIP")
        self.assertIn("compatibility", detail)
        self.assertFalse(write)

    def test_strict_identity_rejects_a_reordered_sequence(self) -> None:
        reordered = "the modules hold the same instructions in a different order"
        completed = subprocess.CompletedProcess(
            [], 0, self.identity_stdout(reordered), ""
        )
        record = {"address": "0x300ec", "symbol": "free_"}
        module = {"exe": "free.exe", "map": "free.map"}
        with mock.patch.object(run.subprocess, "run", return_value=completed):
            default_verdict, _ = run.run_identity(
                record, module, self.original
            )
            strict_verdict, strict_check = run.run_identity(
                record, module, self.original, strict=True
            )
        self.assertEqual(default_verdict, "pass")
        self.assertEqual(strict_verdict, "fail")
        self.assertEqual(strict_check["verdict"], "fail")

    def test_strict_identity_accepts_link_time_operands(self) -> None:
        link_time = (
            "the instruction sequences match; the differing operands are the "
            "link-time addresses"
        )
        completed = subprocess.CompletedProcess(
            [], 0, self.identity_stdout(link_time), ""
        )
        record = {"address": "0x300ec", "symbol": "free_"}
        module = {"exe": "free.exe", "map": "free.map"}
        with mock.patch.object(run.subprocess, "run", return_value=completed):
            verdict, _ = run.run_identity(
                record, module, self.original, strict=True
            )
        self.assertEqual(verdict, "pass")

    def test_recheck_record_forces_a_fresh_run(self) -> None:
        module = self.module()
        record = self.record(
            "0x300ec",
            name="free",
            status="verified",
            module="free",
            symbol="free_",
            checks=["identity"],
        )
        record["result"] = {
            "date": "2026-10-27",
            "command": "python3 tools/rebuild/run.py run --function 0x300ec",
            "tool": "run.py",
            "source_digest": store.source_digest(module),
            "fingerprint": store.compute_fingerprint(
                record, module, original=self.original
            ),
            "checks": {
                "identity": {
                    "verdict": "pass",
                    "detail": "the modules are byte-identical",
                }
            },
        }
        self.write_record(196844, record)
        self.write_module("free", module)
        passing = (
            "pass",
            {"verdict": "pass", "detail": "the modules are byte-identical"},
        )
        arguments = [
            "run.py",
            "run",
            "--recheck-record",
            "0x300ec",
            "--skip-unchanged",
            "--original",
            str(self.original),
        ]
        output = io.StringIO()
        with mock.patch.object(
            run, "run_identity", return_value=passing
        ) as identity:
            with mock.patch.object(sys, "argv", arguments):
                with contextlib.redirect_stdout(output):
                    code = run.main()
        self.assertEqual(code, 0)
        identity.assert_called_once()
        self.assertIn("[1/1] 0x300ec free: PASS", output.getvalue())

    def test_behavior_only_record_needs_no_original(self) -> None:
        self.write_module(
            "driver",
            self.module("driver", checks=["behavior"], status="named"),
        )
        missing = self.root / "missing" / "STARTH.EXE"
        passing = (
            "pass",
            harness.evidence_line({"backend": "dosker"}) + "\n",
        )
        arguments = [
            "run.py",
            "run",
            "--module",
            "driver",
            "--no-write",
            "--original",
            str(missing),
        ]
        output = io.StringIO()
        with mock.patch.object(run, "run_behavior", return_value=passing):
            with mock.patch.object(sys, "argv", arguments):
                with contextlib.redirect_stdout(output):
                    code = run.main()
        self.assertEqual(code, 0)
        self.assertIn("[1/1] driver: PASS (behavior)", output.getvalue())


if __name__ == "__main__":
    unittest.main()
