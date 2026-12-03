"""Tests for the rebuild harness script builders.

Usage:
    python3 -m unittest discover -s tools/rebuild/tests
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import dosker  # noqa: E402
import harness  # noqa: E402


class HarnessTestCase(unittest.TestCase):
    """The pure functions of the harness, with no Docker and no DOSBox-X."""

    def module(self, **overrides: object) -> dict:
        base: dict = {
            "name": "free",
            "exe": "free.exe",
            "map": "free.map",
            "sources": [
                {"file": "free.c", "compiler": "wcc386"},
                {"file": "free_main.c", "compiler": "wcc386"},
            ],
            "run": {
                "command": "free.exe > free_out.txt",
                "output": "free_out.txt",
                "expect": ["NULL", "DONE", "FREE", "AFTR"],
                "timeout": 180,
            },
        }
        base.update(overrides)
        return base

    def write_recipe(self, directory: str, **overrides: object) -> Path:
        path = Path(directory) / "recipe.json"
        path.write_text(json.dumps(self.module(**overrides)))
        return path

    def test_load_recipe_reads_the_record(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = self.write_recipe(directory)
            self.assertEqual(harness.load_recipe("free", path), self.module())

    def test_load_recipe_rejects_a_name_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = self.write_recipe(directory, name="other")
            with self.assertRaises(ValueError):
                harness.load_recipe("free", path)

    def test_parse_arguments_accepts_a_recipe(self) -> None:
        arguments = [
            "harness.py",
            "build",
            "--module",
            "free",
            "--recipe",
            "recipe.json",
        ]
        with mock.patch.object(sys, "argv", arguments):
            parsed = harness.parse_arguments()
        self.assertEqual(parsed.recipe, Path("recipe.json"))

    def test_main_passes_the_recipe_to_build(self) -> None:
        arguments = [
            "harness.py",
            "build",
            "--module",
            "free",
            "--recipe",
            "recipe.json",
        ]
        with mock.patch.object(sys, "argv", arguments):
            with mock.patch.object(harness, "command_build", return_value=0) as build:
                code = harness.main()
        self.assertEqual(code, 0)
        build.assert_called_once()
        called_name, called_args = build.call_args.args
        self.assertEqual(called_name, "free")
        self.assertEqual(called_args.recipe, Path("recipe.json"))

    def test_constants(self) -> None:
        self.assertEqual(
            harness.IMAGE,
            "arlaneenalra/watcom-docker@sha256:"
            "16e4845ddd0df7bc877b45d103aacf66bc48aaab6d1c61d6bcaa9c1274f06a65",
        )
        self.assertEqual(
            harness.SHARED_SOURCES, ("chk.asm", "stack.asm", "cstart.c")
        )
        self.assertEqual(harness.DOSBOX, "dosbox-x")
        self.assertEqual(harness.WORK_DIR, harness.REPOSITORY_ROOT / "work/rebuild")
        self.assertEqual(harness.DOSKER_IMAGE, "freedos:1.3")
        self.assertEqual(harness.DOSKER_TOOLCHAIN_DRIVE, "D:")
        self.assertEqual(harness.DOSKER_TOOLCHAIN_ROOT, "D:\\WATCOM")
        self.assertEqual(
            harness.EXTENDER_201, harness.REPOSITORY_ROOT / "work/dosker/DOS4GW.EXE"
        )
        self.assertEqual(harness.RUN_IMAGE, "screamer-run:1")

    def test_build_script_free(self) -> None:
        script = harness.build_script(self.module())
        self.assertEqual(
            script.splitlines(),
            [
                "wasm -bt=dos -zq -zcm=watcom -fo=/w/chk.obj chk.asm",
                "wasm -bt=dos -zq -zcm=watcom -fo=/w/stack.obj stack.asm",
                "wcc386 -bt=dos -s -zq -fo=/w/cstart.obj cstart.c",
                "wcc386 -bt=dos -s -zq -fo=/w/free.obj free.c",
                "wcc386 -bt=dos -s -zq -fo=/w/free_main.obj free_main.c",
                "wlink system dos4g option quiet option nodefaultlibs"
                " option start=_cstart_ option map=/w/free.map name free.exe"
                " file free.obj,free_main.obj,chk.obj,cstart.obj,stack.obj",
            ],
        )

    def test_build_script_driver_holds_no_map(self) -> None:
        module = self.module(
            name="driver",
            exe="driver.exe",
            sources=[{"file": "driver.c", "compiler": "wcc386"}],
        )
        module.pop("map")
        script = harness.build_script(module)
        lines = script.splitlines()
        self.assertEqual(lines[-1].count("option map="), 0)
        self.assertIn(
            "name driver.exe file driver.obj,chk.obj,cstart.obj,stack.obj",
            lines[-1],
        )
        self.assertEqual(len(lines), 5)

    def test_build_script_ignores_period_flags(self) -> None:
        module = self.module(
            name="list_destroy",
            exe="ldmod.exe",
            map="list_destroy.map",
            sources=[
                {
                    "file": "list_destroy.c",
                    "compiler": "wcc386",
                    "flags": ["-of+", "-od"],
                    "period_flags": ["-od"],
                },
            ],
        )
        lines = harness.build_script(module).splitlines()
        self.assertIn(
            "wcc386 -bt=dos -s -zq -of+ -od -fo=/w/list_destroy.obj"
            " list_destroy.c",
            lines,
        )

    def test_build_script_source_flags(self) -> None:
        module = self.module(
            name="list_destroy",
            exe="ldmod.exe",
            map="list_destroy.map",
            sources=[
                {"file": "memcpy.asm", "compiler": "wasm"},
                {
                    "file": "list_destroy.c",
                    "compiler": "wcc386",
                    "flags": ["-of+", "-od"],
                },
            ],
        )
        lines = harness.build_script(module).splitlines()
        self.assertIn(
            "wasm -bt=dos -zq -zcm=watcom -fo=/w/memcpy.obj memcpy.asm",
            lines,
        )
        self.assertIn(
            "wcc386 -bt=dos -s -zq -of+ -od -fo=/w/list_destroy.obj"
            " list_destroy.c",
            lines,
        )
        self.assertEqual(
            lines[-1],
            "wlink system dos4g option quiet option nodefaultlibs"
            " option start=_cstart_ option map=/w/list_destroy.map"
            " name ldmod.exe file"
            " memcpy.obj,list_destroy.obj,chk.obj,cstart.obj,stack.obj",
        )

    def test_dosker_build_batch_free(self) -> None:
        lines = harness.dosker_build_batch(self.module()).splitlines()
        self.assertEqual(lines[0], "@ECHO OFF")
        self.assertIn("SET WATCOM=D:\\WATCOM", lines)
        self.assertIn("IF NOT EXIST C:\\TMP\\NUL MD C:\\TMP >NUL", lines)
        self.assertIn(
            "WCC386 -bt=dos -s -zq -fo=C:\\WORK\\CSTART.OBJ "
            "C:\\WORK\\CSTART.C",
            lines,
        )
        self.assertIn(
            "WASM -bt=dos -zq -zcm=watcom -fo=C:\\WORK\\CHK.OBJ "
            "C:\\WORK\\CHK.ASM",
            lines,
        )
        self.assertIn(
            "wcc386 -bt=dos -s -zq -fo=C:\\WORK\\O0.OBJ C:\\WORK\\S0.C",
            lines,
        )
        self.assertIn(
            "wcc386 -bt=dos -s -zq -fo=C:\\WORK\\O1.OBJ C:\\WORK\\S1.C",
            lines,
        )
        self.assertEqual(lines[-1], "WLINK @C:\\WORK\\LINK.RSP")

    def test_dosker_link_rsp_free(self) -> None:
        lines = harness.dosker_link_rsp(self.module()).splitlines()
        self.assertEqual(lines[:4], [
            "system dos4g",
            "option quiet",
            "option nodefaultlibs",
            "option start=_cstart_",
        ])
        self.assertIn("option map=C:\\WORK\\FREE.MAP", lines)
        self.assertIn("name C:\\WORK\\free.exe", lines)
        self.assertIn(
            "file C:\\WORK\\O0.OBJ,C:\\WORK\\O1.OBJ,"
            "C:\\WORK\\CHK.OBJ,C:\\WORK\\CSTART.OBJ,"
            "C:\\WORK\\STACK.OBJ",
            lines,
        )

    def test_dosker_link_rsp_driver_holds_no_map(self) -> None:
        module = self.module(
            name="driver",
            exe="driver.exe",
            sources=[{"file": "driver.c", "compiler": "wcc386"}],
        )
        module.pop("map")
        lines = harness.dosker_link_rsp(module).splitlines()
        self.assertFalse(any(line.startswith("option map=") for line in lines))
        self.assertIn(
            "file C:\\WORK\\O0.OBJ,C:\\WORK\\CHK.OBJ,"
            "C:\\WORK\\CSTART.OBJ,C:\\WORK\\STACK.OBJ",
            lines,
        )

    def test_dosker_source_names_are_8_3(self) -> None:
        self.assertEqual(
            harness.dosker_source_name(0, {"file": "free.c", "compiler": "wcc386"}),
            "S0.C",
        )
        self.assertEqual(
            harness.dosker_source_name(1, {"file": "chk.asm", "compiler": "wasm"}),
            "S1.ASM",
        )
        self.assertEqual(harness.dosker_object_name(2), "O2.OBJ")

    def test_container_name_is_unique(self) -> None:
        first = harness.container_name(
            "screamer-build", "player_car_cornering_update", 24
        )
        second = harness.container_name(
            "screamer-build", "player_car_suspension_update", 24
        )
        self.assertNotEqual(first, second)
        self.assertTrue(first.startswith("screamer-build-"))

    def test_stage_name_is_unique(self) -> None:
        first = harness.dosker_stage_name("player_car_cornering_update")
        second = harness.dosker_stage_name("player_car_suspension_update")
        self.assertNotEqual(first, second)

    def test_free_port(self) -> None:
        port = harness.free_port()
        self.assertIsInstance(port, int)
        self.assertGreaterEqual(port, 1)
        self.assertLessEqual(port, 65535)

    def test_run_script_text(self) -> None:
        self.assertEqual(
            harness.run_script_text(),
            "break\nclear\nexec RUN\nsleep 10\nbreak\nscreen\nstop\n",
        )

    def test_conf_text(self) -> None:
        text = harness.conf_text(self.module(), 9881)
        self.assertEqual(
            text,
            "[dosbox]\n"
            "mcp_server=9881\n"
            "memsize=32\n"
            "machine=svga_s3\n"
            "\n"
            "[autoexec]\n"
            f'mount D "{harness.WORK_DIR}"\n'
            "D:\n"
            "free.exe > free_out.txt\n",
        )

    def test_missing_lines_accepts_a_complete_line(self) -> None:
        text = "NULL\nDONE\nFREE\nAFTR\n"
        self.assertEqual(
            harness.missing_lines(["NULL", "DONE", "FREE", "AFTR"], text), []
        )

    def test_missing_lines_requires_a_complete_line(self) -> None:
        expect = [
            "W 20 0F",
            "W 40 3F",
            "W 60 01",
            "W 80 3E",
            "W E0 0F",
            "W 23 3F",
            "W 43 01",
            "W C0 01",
        ]
        text = (
            "boot bytes 0f 6d tW 20 0F\n"
            "W 40 3F\n"
            "W 60 01\n"
            "W 80 3E\n"
            "W E0 0F\n"
            "W 23 3F\n"
            "W 43 01\n"
            "W C0 01\n"
        )
        self.assertEqual(harness.missing_lines(expect, text), ["W 20 0F"])

    def test_clear_output_removes_a_stale_file(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "out.txt"
            path.write_text("stale\n")
            harness.clear_output(path)
            self.assertFalse(path.exists())

    def test_clear_output_accepts_a_missing_file(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            harness.clear_output(Path(directory) / "out.txt")

    def test_evidence_line(self) -> None:
        line = harness.evidence_line({"b": 2, "a": 1})
        self.assertTrue(line.startswith(harness.EVIDENCE_PREFIX))
        self.assertEqual(line, harness.EVIDENCE_PREFIX + '{"a":1,"b":2}')
        payload = json.loads(line[len(harness.EVIDENCE_PREFIX) :])
        self.assertEqual(list(payload), ["a", "b"])

    def test_text_digest(self) -> None:
        self.assertEqual(
            harness.text_digest("hello"),
            "sha256:2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824",
        )

    def test_missing_lines_rejects_crash_dump(self) -> None:
        expect = ["R", "R", "R", "D"]
        text = (
            "DOS/4G error (2001): exception 0Dh (general protection fault)"
            " at 1A0:00000001\n"
            "SS        A8 DS       200 ES       200 FS         0 GS        20\n"
            "CR0: PG:0 ET:1 TS:0 EM:0 MP:0 PE:1   CR2: 0 CR3: 0\n"
            "Crash address (unrelocated) = 3:00000001\n"
        )
        self.assertEqual(harness.missing_lines(expect, text), ["R", "R", "R", "D"])




DOSKER_RUN_FAKE = """#!/usr/bin/env python3
import json
import os
import sys

args = sys.argv[1:]
log = os.environ.get("FAKE_DOSKER_LOG")
if log:
    with open(log, "a", encoding="utf-8") as stream:
        stream.write(json.dumps({"args": args}) + "\\n")
if args == ["--version"]:
    print("dosker 0.1.5")
    sys.exit(0)
if args == ["images"]:
    print("REFERENCE DIGEST")
    print("freedos:1.3 sha256:" + "a" * 64)
    print("screamer-run:1 sha256:" + "b" * 64)
    sys.exit(0)
if args[:2] == ["volume", "ls"]:
    print("NAME SIZE")
    print("screamer-watcom-v2-tools 256M")
    sys.exit(0)
if args and args[0] == "run":
    failures = int(os.environ.get("FAKE_RUN_FAILS", "0"))
    attempts = 0
    state = os.environ.get("FAKE_RUN_STATE")
    if state:
        try:
            with open(state, encoding="utf-8") as stream:
                attempts = int(stream.read().strip() or "0")
        except (OSError, ValueError):
            attempts = 0
        attempts += 1
        with open(state, "w", encoding="utf-8") as stream:
            stream.write(str(attempts))
    if failures and attempts and attempts <= failures:
        sys.stderr.write(os.environ.get("FAKE_RUN_MESSAGE", "run failed"))
        sys.stderr.write("\\n")
        sys.exit(1)
    sys.exit(0)
if args and args[0] == "exec":
    if args[-1].lower() == "free.exe":
        print("NULL\\nDONE\\nFREE\\nAFTR")
    if args[-1].upper().endswith("BUILD.BAT"):
        print("BUILD OK")
    sys.exit(int(os.environ.get("FAKE_EXEC_CODE", "0")))
sys.exit(0)
"""


class DoskerRunTestCase(unittest.TestCase):
    """The Dosker behavior run with a fake client and a fake extender."""

    def module(self) -> dict:
        return {
            "name": "free",
            "exe": "free.exe",
            "run": {
                "output": "free_out.txt",
                "expect": ["NULL", "DONE", "FREE", "AFTR"],
                "timeout": 10,
            },
        }

    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        self.binary = self.root / "dosker"
        self.binary.write_text(DOSKER_RUN_FAKE)
        self.binary.chmod(0o755)
        self.log = self.root / "calls.jsonl"
        os.environ["FAKE_DOSKER_LOG"] = str(self.log)
        self.previous_extender = harness.EXTENDER_201
        self.previous_work = harness.WORK_DIR
        harness.EXTENDER_201 = self.root / "DOS4GW.EXE"
        harness.EXTENDER_201.write_bytes(b"MZ")
        harness.WORK_DIR = self.root / "rebuild"
        harness.WORK_DIR.mkdir()
        (harness.WORK_DIR / "free.exe").write_bytes(b"MZ")
        self.arguments = SimpleNamespace(
            dosker=str(self.binary),
            data_root=self.root / "root",
            toolchain_volume="screamer-watcom-v2-tools",
            backend="dosker",
        )

    def tearDown(self) -> None:
        harness.EXTENDER_201 = self.previous_extender
        harness.WORK_DIR = self.previous_work
        os.environ.pop("FAKE_DOSKER_LOG", None)
        os.environ.pop("FAKE_EXEC_CODE", None)
        os.environ.pop("FAKE_RUN_FAILS", None)
        os.environ.pop("FAKE_RUN_STATE", None)
        os.environ.pop("FAKE_RUN_MESSAGE", None)
        self.directory.cleanup()

    def calls(self) -> list[dict]:
        return [
            json.loads(line)
            for line in self.log.read_text().splitlines()
            if line.strip()
        ]

    def assert_container_removed(self, name: str) -> None:
        calls = [
            json.loads(line)["args"]
            for line in self.log.read_text().splitlines()
            if line.strip()
        ]
        self.assertIn(["stop", name], calls)
        self.assertIn(["rm", name], calls)

    def test_run_writes_the_guest_output(self) -> None:
        module = self.module()
        with contextlib.redirect_stdout(io.StringIO()):
            code = harness.run_dosker(
                "free", module, module["run"], False, self.arguments
            )
        self.assertEqual(code, 0)
        out = (self.root / "rebuild/free_out.txt").read_text()
        for marker in ("NULL", "DONE", "FREE", "AFTR"):
            self.assertIn(marker, out)
        copied = [call["args"] for call in self.calls() if call["args"][0] == "cp"]
        guest = [args[2].split(":", 1)[1] for args in copied]
        self.assertIn("C:\\FREE.EXE", guest)
        self.assertNotIn("C:\\RUN\\FREE.EXE", guest)
        self.assertIn("C:\\DOS4GW.EXE", guest)
        execs = [call["args"] for call in self.calls() if call["args"][0] == "exec"]
        self.assertEqual(execs[-1][-1], "free.exe")
        self.assertIn("C:\\", execs[-1])
        runs = [call["args"] for call in self.calls() if call["args"][0] == "run"]
        self.assertIn("screamer-run:1", runs[-1])

    def test_run_prints_evidence(self) -> None:
        module = self.module()
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = harness.run_dosker(
                "free", module, module["run"], False, self.arguments
            )
        self.assertEqual(code, 0)
        text = output.getvalue()
        prefix = harness.EVIDENCE_PREFIX
        lines = [
            line for line in text.splitlines() if line.startswith(prefix)
        ]
        self.assertEqual(len(lines), 1)
        evidence = json.loads(lines[-1][len(prefix) :])
        self.assertEqual(evidence["backend"], "dosker")
        self.assertEqual(evidence["image"], "screamer-run:1")
        self.assertEqual(evidence["image_digest"], "sha256:" + "b" * 64)
        self.assertEqual(evidence["engine"], "qemu")
        self.assertEqual(evidence["agent_version"], "0.1.5")
        self.assertEqual(evidence["exit_code"], 0)
        self.assertGreaterEqual(evidence["duration_s"], 0)
        self.assertEqual(
            evidence["output_sha256"],
            harness.text_digest("NULL\nDONE\nFREE\nAFTR\n"),
        )
        self.assertEqual(
            evidence["extender_digest"],
            harness.file_digest(harness.EXTENDER_201),
        )
        self.assertIn(
            "evidence: image screamer-run:1 sha256:" + "b" * 64
            + " engine qemu exit 0",
            text,
        )
        commands = [
            line for line in text.splitlines()
            if line.startswith("evidence: command ")
        ]
        self.assertEqual(len(commands), 1)
        self.assertIn("run -d --name", commands[0])
        self.assertIn("--engine qemu", commands[0])
        self.assertTrue(commands[0].endswith("screamer-run:1"))

    def test_run_removes_the_container(self) -> None:
        module = self.module()
        with contextlib.redirect_stdout(io.StringIO()):
            code = harness.run_dosker(
                "free", module, module["run"], False, self.arguments
            )
        self.assertEqual(code, 0)
        self.assert_container_removed(
            harness.container_name("screamer-run", "free", 20)
        )

    def test_run_removes_the_container_after_a_failed_exec(self) -> None:
        os.environ["FAKE_EXEC_CODE"] = "124"
        module = self.module()
        with contextlib.redirect_stdout(io.StringIO()):
            with contextlib.redirect_stderr(io.StringIO()):
                code = harness.run_dosker(
                    "free", module, module["run"], False, self.arguments
                )
        self.assertEqual(code, 1)
        self.assert_container_removed(
            harness.container_name("screamer-run", "free", 20)
        )

    def test_run_removes_the_container_after_a_failed_start(self) -> None:
        os.environ["FAKE_RUN_FAILS"] = "1"
        os.environ["FAKE_RUN_STATE"] = str(self.root / "run_state")
        os.environ["FAKE_RUN_MESSAGE"] = "permission denied"
        module = self.module()
        with contextlib.redirect_stdout(io.StringIO()):
            with contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(dosker.DoskerError):
                    harness.run_dosker(
                        "free", module, module["run"], False, self.arguments
                    )
        self.assert_container_removed(
            harness.container_name("screamer-run", "free", 20)
        )


class DoskerBuildTestCase(unittest.TestCase):
    """The Dosker build with a fake client and a temporary staging tree."""

    def module(self) -> dict:
        return {
            "name": "free",
            "exe": "free.exe",
            "map": "free.map",
            "sources": [{"file": "free.c", "compiler": "wcc386"}],
        }

    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        self.binary = self.root / "dosker"
        self.binary.write_text(DOSKER_RUN_FAKE)
        self.binary.chmod(0o755)
        self.log = self.root / "calls.jsonl"
        os.environ["FAKE_DOSKER_LOG"] = str(self.log)
        self.saved_rebuild = harness.REBUILD_DIR
        self.saved_work = harness.WORK_DIR
        self.saved_stage = harness.DOSKER_STAGE
        harness.REBUILD_DIR = self.root / "rebuild"
        harness.REBUILD_DIR.mkdir()
        for name in harness.SHARED_SOURCES:
            (harness.REBUILD_DIR / name).write_bytes(f"shared {name}".encode())
        (harness.REBUILD_DIR / "free.c").write_bytes(
            b"int free_(void) { return 0; }"
        )
        harness.WORK_DIR = self.root / "work"
        harness.DOSKER_STAGE = self.root / "stage"
        self.arguments = SimpleNamespace(
            dosker=str(self.binary),
            data_root=self.root / "root",
            toolchain_volume="screamer-watcom-v2-tools",
            backend="dosker",
        )

    def tearDown(self) -> None:
        harness.REBUILD_DIR = self.saved_rebuild
        harness.WORK_DIR = self.saved_work
        harness.DOSKER_STAGE = self.saved_stage
        os.environ.pop("FAKE_DOSKER_LOG", None)
        os.environ.pop("FAKE_EXEC_CODE", None)
        os.environ.pop("FAKE_RUN_FAILS", None)
        os.environ.pop("FAKE_RUN_STATE", None)
        os.environ.pop("FAKE_RUN_MESSAGE", None)
        self.directory.cleanup()

    def assert_container_removed(self, name: str) -> None:
        calls = [
            json.loads(line)["args"]
            for line in self.log.read_text().splitlines()
            if line.strip()
        ]
        self.assertIn(["stop", name], calls)
        self.assertIn(["rm", name], calls)

    def test_build_removes_the_container(self) -> None:
        with contextlib.redirect_stdout(io.StringIO()):
            code = harness.build_dosker(self.module(), self.arguments)
        self.assertEqual(code, 0)
        self.assert_container_removed(
            harness.container_name("screamer-build", "free", 24)
        )

    def test_build_removes_the_container_after_a_failed_exec(self) -> None:
        os.environ["FAKE_EXEC_CODE"] = "7"
        with contextlib.redirect_stdout(io.StringIO()):
            with contextlib.redirect_stderr(io.StringIO()):
                code = harness.build_dosker(self.module(), self.arguments)
        self.assertEqual(code, 1)
        self.assert_container_removed(
            harness.container_name("screamer-build", "free", 24)
        )

    def test_build_removes_the_container_after_a_failed_start(self) -> None:
        os.environ["FAKE_RUN_FAILS"] = "1"
        os.environ["FAKE_RUN_STATE"] = str(self.root / "run_state")
        os.environ["FAKE_RUN_MESSAGE"] = "permission denied"
        with contextlib.redirect_stdout(io.StringIO()):
            with contextlib.redirect_stderr(io.StringIO()):
                with self.assertRaises(dosker.DoskerError):
                    harness.build_dosker(self.module(), self.arguments)
        self.assert_container_removed(
            harness.container_name("screamer-build", "free", 24)
        )

    def test_build_dosker_prints_evidence(self) -> None:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = harness.build_dosker(self.module(), self.arguments)
        self.assertEqual(code, 0)
        text = output.getvalue()
        prefix = harness.EVIDENCE_PREFIX
        lines = [
            line for line in text.splitlines() if line.startswith(prefix)
        ]
        self.assertEqual(len(lines), 1)
        evidence = json.loads(lines[-1][len(prefix) :])
        self.assertEqual(evidence["backend"], "dosker")
        self.assertEqual(evidence["image"], "freedos:1.3")
        self.assertEqual(evidence["image_digest"], "sha256:" + "a" * 64)
        self.assertEqual(evidence["engine"], "qemu")
        self.assertEqual(evidence["agent_version"], "0.1.5")
        self.assertEqual(evidence["exit_code"], 0)
        self.assertGreaterEqual(evidence["duration_s"], 0)
        self.assertEqual(
            evidence["output_sha256"], harness.text_digest("BUILD OK\n")
        )
        self.assertNotIn("extender_digest", evidence)
        self.assertIn(
            "evidence: image freedos:1.3 sha256:" + "a" * 64
            + " engine qemu exit 0",
            text,
        )
        commands = [
            line for line in text.splitlines()
            if line.startswith("evidence: command ")
        ]
        self.assertEqual(len(commands), 1)
        self.assertIn("run -d --name", commands[0])
        self.assertIn("--engine qemu", commands[0])
        self.assertTrue(commands[0].endswith("freedos:1.3"))
        self.assertIn("built free:", text)


class LegacyEvidenceTestCase(unittest.TestCase):
    """The legacy build and run print evidence with no Docker and no DOSBox-X."""

    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        self.saved_rebuild = harness.REBUILD_DIR
        self.saved_work = harness.WORK_DIR
        self.saved_extender = harness.EXTENDER
        harness.REBUILD_DIR = self.root / "rebuild"
        harness.REBUILD_DIR.mkdir()
        for name in harness.SHARED_SOURCES:
            (harness.REBUILD_DIR / name).write_bytes(f"shared {name}".encode())
        (harness.REBUILD_DIR / "free.c").write_bytes(
            b"int free_(void) { return 0; }"
        )
        (harness.REBUILD_DIR / "free_main.c").write_bytes(b"int main(void) { return 0; }")
        harness.WORK_DIR = self.root / "work"
        harness.WORK_DIR.mkdir()
        harness.EXTENDER = self.root / "shipped" / "DOS4GW.EXE"
        self.arguments = SimpleNamespace(backend="legacy")

    def tearDown(self) -> None:
        harness.REBUILD_DIR = self.saved_rebuild
        harness.WORK_DIR = self.saved_work
        harness.EXTENDER = self.saved_extender
        self.directory.cleanup()

    def evidence(self, text: str) -> dict:
        prefix = harness.EVIDENCE_PREFIX
        lines = [
            line for line in text.splitlines() if line.startswith(prefix)
        ]
        self.assertEqual(len(lines), 1)
        return json.loads(lines[-1][len(prefix) :])

    def test_legacy_build_prints_evidence(self) -> None:
        completed = harness.subprocess.CompletedProcess([], 0, "OUT\n", "ERR\n")
        output = io.StringIO()
        with mock.patch.object(
            harness.shutil, "which", return_value="/usr/bin/docker"
        ):
            with mock.patch.object(
                harness.subprocess, "run", return_value=completed
            ):
                with contextlib.redirect_stdout(output):
                    code = harness.command_build("free", self.arguments)
        self.assertEqual(code, 0)
        text = output.getvalue()
        evidence = self.evidence(text)
        digest = harness.IMAGE.split("@", 1)[1]
        self.assertEqual(evidence["backend"], "legacy")
        self.assertEqual(evidence["image"], harness.IMAGE)
        self.assertEqual(evidence["image_digest"], digest)
        self.assertEqual(evidence["engine"], "docker")
        self.assertEqual(evidence["agent_version"], "none")
        self.assertEqual(evidence["exit_code"], 0)
        self.assertGreaterEqual(evidence["duration_s"], 0)
        self.assertEqual(
            evidence["output_sha256"], harness.text_digest("OUT\nERR\n")
        )
        self.assertIn(
            f"evidence: image {harness.IMAGE} {digest} engine docker exit 0",
            text,
        )
        self.assertIn("evidence: command docker run", text)
        self.assertIn("built free:", text)

    def test_legacy_run_prints_evidence(self) -> None:
        extender = harness.WORK_DIR / "DOS4GW.EXE"
        extender.write_bytes(b"MZextender")
        (harness.WORK_DIR / "free_out.txt").write_text("NULL\nDONE\nFREE\nAFTR\n")
        completed = harness.subprocess.CompletedProcess([], 0, "", "")
        output = io.StringIO()

        def write_output(*_args, **_kwargs):
            (harness.WORK_DIR / "free_out.txt").write_text("NULL\nDONE\nFREE\nAFTR\n")
            return completed

        with mock.patch.object(
            harness.shutil, "which", return_value="/usr/bin/dosbox-x"
        ):
            with mock.patch.object(
                harness.subprocess, "run", side_effect=write_output
            ):
                with contextlib.redirect_stdout(output):
                    code = harness.command_run("free", False, self.arguments)
        self.assertEqual(code, 0)
        text = output.getvalue()
        evidence = self.evidence(text)
        self.assertEqual(evidence["backend"], "legacy")
        self.assertEqual(evidence["image"], "none")
        self.assertEqual(evidence["image_digest"], "none")
        self.assertEqual(evidence["engine"], "dosbox-x")
        self.assertEqual(evidence["agent_version"], "none")
        self.assertEqual(evidence["exit_code"], 0)
        self.assertGreaterEqual(evidence["duration_s"], 0)
        self.assertEqual(
            evidence["output_sha256"],
            harness.text_digest("NULL\nDONE\nFREE\nAFTR\n"),
        )
        self.assertEqual(
            evidence["extender_digest"], harness.file_digest(extender)
        )
        self.assertIn(
            "evidence: image none none engine dosbox-x exit 0", text
        )
        commands = [
            line for line in text.splitlines()
            if line.startswith("evidence: command ")
        ]
        self.assertEqual(len(commands), 1)
        self.assertIn("dosboxx_control.py", commands[0])
        self.assertIn("--launch dosbox-x -nogui -conf run_free.conf", commands[0])


class EnsureExtenderTestCase(unittest.TestCase):
    """The legacy behavior run prefers the DOS/4G 2.01a extender."""

    def test_prefers_the_2_01a(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            work = root / "work"
            work.mkdir()
            shipped = root / "shipped" / "DOS4GW.EXE"
            shipped.parent.mkdir()
            shipped.write_bytes(b"1.95")
            latest = root / "store" / "DOS4GW.EXE"
            latest.parent.mkdir()
            latest.write_bytes(b"2.01a")
            with mock.patch.object(harness, "WORK_DIR", work):
                with mock.patch.object(harness, "EXTENDER", shipped):
                    with mock.patch.object(harness, "EXTENDER_201", latest):
                        harness.ensure_extender()
            self.assertEqual((work / "DOS4GW.EXE").read_bytes(), b"2.01a")

    def test_falls_back_to_the_shipped_extender(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            work = root / "work"
            work.mkdir()
            shipped = root / "shipped" / "DOS4GW.EXE"
            shipped.parent.mkdir()
            shipped.write_bytes(b"1.95")
            latest = root / "store" / "DOS4GW.EXE"
            with mock.patch.object(harness, "WORK_DIR", work):
                with mock.patch.object(harness, "EXTENDER", shipped):
                    with mock.patch.object(harness, "EXTENDER_201", latest):
                        harness.ensure_extender()
            self.assertEqual((work / "DOS4GW.EXE").read_bytes(), b"1.95")


if __name__ == "__main__":
    unittest.main()
