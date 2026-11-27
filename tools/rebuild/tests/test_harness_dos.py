"""Tests for the period toolchain build script builders.

Usage:
    python3 -m unittest discover -s tools/rebuild/tests
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import dosker  # noqa: E402
import dosker_setup  # noqa: E402
import harness_dos  # noqa: E402


class HarnessDosTestCase(unittest.TestCase):
    """The pure functions of the period toolchain, with no DOSBox-X."""

    def module(self, **overrides: object) -> dict:
        base: dict = {
            "name": "free",
            "exe": "free.exe",
            "map": "free.map",
            "sources": [
                {"file": "free.c", "compiler": "wcc386"},
                {"file": "free_main.c", "compiler": "wcc386"},
            ],
        }
        base.update(overrides)
        return base

    def test_compile_line_wcc386(self) -> None:
        line = harness_dos.compile_line({"file": "free.c", "compiler": "wcc386"}, 0)
        self.assertEqual(
            line,
            "wcc386 -bt=dos -s -zq -i=C:\\WATCOM\\H -fo=D:\\O0.OBJ S0.C",
        )

    def test_compile_line_wasm_holds_no_stack_flag(self) -> None:
        line = harness_dos.compile_line({"file": "memcpy.asm", "compiler": "wasm"}, 1)
        self.assertEqual(line, "wasm -bt=dos -zq -fp3 -fo=D:\\O1.OBJ S1.ASM")

    def test_compile_line_source_flags(self) -> None:
        line = harness_dos.compile_line(
            {
                "file": "list_destroy.c",
                "compiler": "wcc386",
                "flags": ["-of+", "-od"],
            },
            0,
        )
        self.assertEqual(
            line,
            "wcc386 -bt=dos -s -zq -i=C:\\WATCOM\\H -of+ -od -fo=D:\\O0.OBJ S0.C",
        )

    def test_compile_line_period_flags_override(self) -> None:
        line = harness_dos.compile_line(
            {
                "file": "list_destroy.c",
                "compiler": "wcc386",
                "flags": ["-of+", "-od"],
                "period_flags": ["-od"],
            },
            0,
        )
        self.assertEqual(
            line,
            "wcc386 -bt=dos -s -zq -i=C:\\WATCOM\\H -od -fo=D:\\O0.OBJ S0.C",
        )

    def test_link_rsp_standard_libs(self) -> None:
        text = harness_dos.link_rsp(self.module(), 2)
        self.assertEqual(
            text.splitlines(),
            [
                "system dos4g",
                "option quiet",
                "option map=D:\\M.MAP",
                "name free.exe",
                "file O0.OBJ",
                "file O1.OBJ",
            ],
        )

    def test_link_rsp_driver_holds_no_map(self) -> None:
        module = self.module(name="driver", exe="driver.exe")
        module.pop("map")
        text = harness_dos.link_rsp(module, 1)
        lines = text.splitlines()
        self.assertNotIn("option map=", lines)
        self.assertIn("name driver.exe", lines)
        self.assertIn("file O0.OBJ", lines)

    def test_conf_text(self) -> None:
        text = harness_dos.conf_text(self.module(), 2)
        self.assertIn("[dos]\nlfn = true", text)
        self.assertIn(f"mount C {harness_dos.TOOLCHAIN_DIR}", text)
        self.assertIn(f"mount D {harness_dos.WORK_DIR}", text)
        self.assertIn("PATH=C:\\WATCOM\\BIN;C:\\WATCOM\\BINB", text)
        self.assertIn("set WATCOM=C:\\WATCOM", text)
        self.assertIn("wcc386 -bt=dos -s -zq -i=C:\\WATCOM\\H -fo=D:\\O0.OBJ"
                      " S0.C >> D:\\dos_build.log", text)
        self.assertIn("C:\\WATCOM\\BIN\\WLINK @D:\\dos_link.rsp"
                      " >> D:\\dos_build.log", text)
        self.assertTrue(text.endswith("exit\n"))

    def test_dosker_compile_line_wcc386(self) -> None:
        line = harness_dos.dosker_compile_line(
            {"file": "free.c", "compiler": "wcc386"}, 0
        )
        self.assertEqual(
            line,
            "wcc386 -bt=dos -s -zq -i=D:\\WATCOM\\H"
            " -fo=C:\\WORK\\O0.OBJ C:\\WORK\\S0.C",
        )

    def test_dosker_compile_line_wasm_holds_no_include(self) -> None:
        line = harness_dos.dosker_compile_line(
            {"file": "memcpy.asm", "compiler": "wasm"}, 1
        )
        self.assertEqual(
            line,
            "wasm -bt=dos -zq -fp3 -fo=C:\\WORK\\O1.OBJ C:\\WORK\\S1.ASM",
        )

    def test_dosker_compile_line_period_flags_override(self) -> None:
        line = harness_dos.dosker_compile_line(
            {
                "file": "list_destroy.c",
                "compiler": "wcc386",
                "flags": ["-of+", "-od"],
                "period_flags": ["-od"],
            },
            0,
        )
        self.assertEqual(
            line,
            "wcc386 -bt=dos -s -zq -i=D:\\WATCOM\\H"
            " -od -fo=C:\\WORK\\O0.OBJ C:\\WORK\\S0.C",
        )

    def test_dosker_link_rsp_standard_libs(self) -> None:
        text = harness_dos.dosker_link_rsp(self.module(), 2)
        self.assertEqual(
            text.splitlines(),
            [
                "system dos4g",
                "option quiet",
                "option map=C:\\WORK\\M.MAP",
                "name C:\\WORK\\free.exe",
                "file C:\\WORK\\O0.OBJ",
                "file C:\\WORK\\O1.OBJ",
            ],
        )

    def test_dosker_link_rsp_driver_holds_no_map(self) -> None:
        module = self.module(
            name="driver",
            exe="driver.exe",
            sources=[{"file": "driver.c", "compiler": "wcc386"}],
        )
        module.pop("map")
        lines = harness_dos.dosker_link_rsp(module, 1).splitlines()
        self.assertFalse(any(line.startswith("option map=") for line in lines))
        self.assertIn("name C:\\WORK\\driver.exe", lines)
        self.assertIn("file C:\\WORK\\O0.OBJ", lines)

    def test_dosker_build_batch_sets_the_period_environment(self) -> None:
        text = harness_dos.dosker_build_batch(self.module())
        lines = text.splitlines()
        self.assertEqual(lines[0], "@ECHO OFF")
        self.assertEqual(lines[1], "SET WATCOM=D:\\WATCOM")
        self.assertEqual(lines[2], "SET PATH=D:\\WATCOM\\BIN;D:\\WATCOM\\BINB")
        self.assertEqual(lines[3], "CD C:\\WORK")
        self.assertEqual(
            lines[4],
            "wcc386 -bt=dos -s -zq -i=D:\\WATCOM\\H"
            " -fo=C:\\WORK\\O0.OBJ C:\\WORK\\S0.C",
        )
        self.assertEqual(
            lines[5],
            "wcc386 -bt=dos -s -zq -i=D:\\WATCOM\\H"
            " -fo=C:\\WORK\\O1.OBJ C:\\WORK\\S1.C",
        )
        self.assertEqual(
            lines[6], "D:\\WATCOM\\BIN\\WLINK.EXE @C:\\WORK\\LINK.RSP"
        )
        self.assertTrue(text.endswith("\r\n"))
        self.assertEqual(text.replace("\r\n", "").count("\n"), 0)

    def test_dosker_stage_name_is_unique(self) -> None:
        first = harness_dos.dosker_stage_name("player_car_cornering_update")
        second = harness_dos.dosker_stage_name("player_car_cornering_update_2")
        self.assertNotEqual(first, second)
        self.assertTrue(first.startswith("period-"))
        self.assertTrue(second.startswith("period-"))

    def test_dosker_container_name_is_flat_and_unique(self) -> None:
        first = harness_dos.container_name(
            "screamer-10a-build", "player_car_cornering_update", 24
        )
        second = harness_dos.container_name(
            "screamer-10a-build", "player_car_cornering_update_2", 24
        )
        self.assertNotEqual(first, second)
        self.assertNotIn("_", first)
        self.assertNotIn("_", second)

    def test_dosker_volume_name_matches_setup(self) -> None:
        self.assertEqual(
            harness_dos.DOSKER_TOOLCHAIN10_VOLUME,
            dosker_setup.TOOLCHAIN10_VOLUME,
        )

    def test_remove_stale_artifacts(self) -> None:
        with tempfile.TemporaryDirectory() as name:
            work = Path(name)
            for file_name in ("free.exe", "free.map", harness_dos.MAP_NAME):
                (work / file_name).write_text("stale")
            (work / "unrelated.txt").write_text("keep")
            with mock.patch.object(harness_dos, "WORK_DIR", work):
                harness_dos.remove_stale_artifacts(
                    {"name": "free", "exe": "free.exe", "map": "free.map"}
                )
            self.assertFalse((work / "free.exe").exists())
            self.assertFalse((work / "free.map").exists())
            self.assertFalse((work / harness_dos.MAP_NAME).exists())
            self.assertTrue((work / "unrelated.txt").exists())


DOSKER_FAKE = """#!/usr/bin/env python3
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
if args[:2] == ["volume", "ls"]:
    print("NAME SIZE")
    for volume in os.environ.get("FAKE_VOLUMES", "").split():
        print(volume + " 256M")
    sys.exit(0)
if args and args[0] == "run":
    sys.exit(0)
if args and args[0] == "cp" and len(args) >= 3:
    if ":" in args[1]:
        with open(args[2], "wb") as stream:
            stream.write(b"MZfake")
    sys.exit(0)
if args and args[0] == "exec":
    if "BUILD.BAT" in args[-1]:
        code = int(os.environ.get("FAKE_BUILD_CODE", "0"))
        print("BUILD OK" if code == 0 else "BUILD FAILED")
        sys.exit(code)
    sys.exit(0)
sys.exit(0)
"""


class DoskerBackendTestCase(unittest.TestCase):
    """The period build through the Dosker client, with a fake CLI."""

    def module(self, **overrides: object) -> dict:
        base: dict = {
            "name": "free",
            "exe": "free.exe",
            "map": "free.map",
            "sources": [
                {"file": "free.c", "compiler": "wcc386"},
                {"file": "free_main.c", "compiler": "wcc386"},
            ],
        }
        base.update(overrides)
        return base

    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        self.root = Path(self.directory.name)
        self.binary = self.root / "dosker"
        self.binary.write_text(DOSKER_FAKE)
        self.binary.chmod(0o755)
        self.log = self.root / "calls.jsonl"
        os.environ["FAKE_DOSKER_LOG"] = str(self.log)
        os.environ["FAKE_VOLUMES"] = harness_dos.DOSKER_TOOLCHAIN10_VOLUME
        self.saved_rebuild = harness_dos.REBUILD_DIR
        self.saved_work = harness_dos.WORK_DIR
        self.saved_stage = harness_dos.DOSKER_STAGE
        self.saved_toolchain = harness_dos.TOOLCHAIN_DIR
        harness_dos.REBUILD_DIR = self.root / "rebuild"
        harness_dos.REBUILD_DIR.mkdir()
        for source in ("free.c", "free_main.c", "driver.c"):
            (harness_dos.REBUILD_DIR / source).write_text("int value;\n")
        harness_dos.WORK_DIR = self.root / "work/rebuild"
        harness_dos.DOSKER_STAGE = self.root / "work/dosker/stage"
        harness_dos.TOOLCHAIN_DIR = self.root / "missing/watcom10"
        self.arguments = SimpleNamespace(
            dosker=str(self.binary),
            data_root=self.root / "root",
            timeout=60,
            backend="dosker",
        )

    def tearDown(self) -> None:
        harness_dos.REBUILD_DIR = self.saved_rebuild
        harness_dos.WORK_DIR = self.saved_work
        harness_dos.DOSKER_STAGE = self.saved_stage
        harness_dos.TOOLCHAIN_DIR = self.saved_toolchain
        for key in ("FAKE_DOSKER_LOG", "FAKE_VOLUMES", "FAKE_BUILD_CODE"):
            os.environ.pop(key, None)
        self.directory.cleanup()

    def calls(self) -> list[dict]:
        return [
            json.loads(line)
            for line in self.log.read_text().splitlines()
            if line.strip()
        ]

    def copy_out_guests(self) -> list[str]:
        return [
            call["args"][1].split(":", 1)[1]
            for call in self.calls()
            if call["args"][0] == "cp" and ":" in call["args"][1]
        ]

    def build(self, module: dict) -> tuple[int, str]:
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = harness_dos.build_dosker(module, self.arguments)
        return code, output.getvalue()

    def test_build_dosker_copies_the_artifacts(self) -> None:
        code, output = self.build(self.module())
        self.assertEqual(code, 0)
        self.assertTrue((harness_dos.WORK_DIR / "free.exe").is_file())
        self.assertTrue((harness_dos.WORK_DIR / "free.map").is_file())
        guests = self.copy_out_guests()
        self.assertIn("C:\\WORK\\FREE.EXE", guests)
        self.assertIn("C:\\WORK\\M.MAP", guests)
        self.assertIn("built free:", output)

    def test_build_dosker_holds_no_map_for_a_map_less_module(self) -> None:
        module = self.module(
            name="driver",
            exe="driver.exe",
            sources=[{"file": "driver.c", "compiler": "wcc386"}],
        )
        module.pop("map")
        code, _ = self.build(module)
        self.assertEqual(code, 0)
        guests = self.copy_out_guests()
        self.assertIn("C:\\WORK\\DRIVER.EXE", guests)
        self.assertNotIn("C:\\WORK\\M.MAP", guests)
        self.assertFalse((harness_dos.WORK_DIR / "driver.map").exists())

    def test_build_dosker_uses_the_period_volume_read_only(self) -> None:
        self.build(self.module())
        runs = [
            call["args"] for call in self.calls() if call["args"][0] == "run"
        ]
        arguments = runs[-1]
        self.assertIn("screamer-watcom10-tools:D::ro", arguments)
        self.assertIn("--engine", arguments)
        self.assertEqual(arguments[arguments.index("--engine") + 1], "qemu")
        self.assertEqual(arguments[-1], "freedos:1.3")

    def test_build_dosker_ignores_the_host_toolchain(self) -> None:
        self.assertFalse(harness_dos.TOOLCHAIN_DIR.exists())
        code, _ = self.build(self.module())
        self.assertEqual(code, 0)

    def test_build_dosker_missing_volume(self) -> None:
        os.environ["FAKE_VOLUMES"] = ""
        with self.assertRaises(dosker.DoskerMissing) as context:
            self.build(self.module())
        self.assertIn("screamer-watcom10-tools", str(context.exception))

    def test_build_dosker_missing_binary(self) -> None:
        self.arguments.dosker = str(self.root / "missing/dosker")
        with self.assertRaises(dosker.DoskerMissing):
            self.build(self.module())

    def test_build_dosker_failed_batch(self) -> None:
        os.environ["FAKE_BUILD_CODE"] = "1"
        with self.assertRaises(ValueError) as context:
            self.build(self.module())
        self.assertIn("BUILD FAILED", str(context.exception))

    def test_dosker_backend_selects_the_dosker_path(self) -> None:
        module = self.module()
        arguments = SimpleNamespace(
            backend="dosker",
            dosker=str(self.binary),
            data_root=self.root / "root",
            timeout=60,
        )
        with mock.patch.object(
            harness_dos.store, "load_module", return_value=module
        ), mock.patch.object(
            harness_dos, "build_dosker", return_value=0
        ) as fake_build, mock.patch.object(
            harness_dos.shutil, "which", return_value=None
        ):
            code = harness_dos.command_build("free", arguments)
        self.assertEqual(code, 0)
        fake_build.assert_called_once_with(module, arguments)

    def test_legacy_backend_keeps_the_dosbox_path(self) -> None:
        arguments = SimpleNamespace(backend="legacy", timeout=60)
        with mock.patch.object(
            harness_dos.store, "load_module", return_value=self.module()
        ), mock.patch.object(
            harness_dos, "build_dosker"
        ) as fake_build, mock.patch.object(
            harness_dos.shutil, "which", return_value=None
        ), contextlib.redirect_stdout(io.StringIO()):
            code = harness_dos.command_build("free", arguments)
        self.assertEqual(code, 3)
        fake_build.assert_not_called()

    def test_dosker_backend_is_not_the_default(self) -> None:
        with mock.patch.object(
            sys, "argv", ["harness_dos.py", "build", "--module", "free"]
        ):
            arguments = harness_dos.parse_arguments()
        self.assertEqual(arguments.backend, "legacy")
        self.assertEqual(arguments.dosker, "dosker")
        self.assertEqual(
            arguments.data_root,
            harness_dos.REPOSITORY_ROOT / "work/dosker/root",
        )

    def assert_main_returns(self, error: Exception, code: int) -> None:
        arguments = [
            "harness_dos.py",
            "build",
            "--module",
            "free",
            "--backend",
            "dosker",
        ]
        with mock.patch.object(sys, "argv", arguments), mock.patch.object(
            harness_dos.store, "load_module", return_value=self.module()
        ), mock.patch.object(
            harness_dos, "build_dosker", side_effect=error
        ), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(harness_dos.main(), code)

    def test_missing_environment_returns_three(self) -> None:
        self.assert_main_returns(dosker.DoskerMissing("missing"), 3)

    def test_dosker_failure_returns_two(self) -> None:
        self.assert_main_returns(dosker.DoskerError("failed"), 2)

    def test_build_failure_returns_two(self) -> None:
        self.assert_main_returns(ValueError("failed"), 2)


if __name__ == "__main__":
    unittest.main()
