"""Tests for the rebuild store records, their validation, and their digests.

Usage:
    python3 -m unittest discover -s tools/rebuild/tests
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import re
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import dosker  # noqa: E402
import schema  # noqa: E402
import store  # noqa: E402


class FakeImage:
    """The seed reads only the object table of the image."""

    def object_at(self, address: int) -> None:
        return None


class PrologueImage:
    """A byte image that answers the entry probes of the non-entry test."""

    def __init__(self, data: bytes, code: range) -> None:
        self.data = data
        self.code = code

    def read(self, address: int, count: int) -> bytes:
        return bytes(self.data[address : address + count])

    def object_at(self, target: int) -> object | None:
        return object() if target in self.code else None


class StoreTestCase(unittest.TestCase):
    """A test case with a temporary store and a temporary evidence root."""

    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.saved_functions = store.FUNCTIONS_DIR
        self.saved_modules = store.MODULES_DIR
        store.FUNCTIONS_DIR = self.root / "functions"
        store.MODULES_DIR = self.root / "modules"

    def tearDown(self) -> None:
        store.sync_extents()
        store.FUNCTIONS_DIR = self.saved_functions
        store.MODULES_DIR = self.saved_modules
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

    def record(self, **overrides: object) -> dict:
        base = {
            "address": "0x300ec",
            "provenance": "game",
            "status": "unknown",
            "checks": [],
            "evidence": [],
            "notes": [],
        }
        base.update(overrides)
        return base

    def library(self, **overrides: object) -> dict:
        """A library entry with the five keys and valid digests."""
        base = {
            "file": "CLIB3R.LIB",
            "sha256": "sha256:" + "a" * 64,
            "module": "malloc",
            "symbol": "_malloc",
            "object_sha256": "sha256:" + "b" * 64,
        }
        base.update(overrides)
        return base

    def result(self, checks: dict[str, tuple[str, str]]) -> dict:
        return {
            "date": "2026-10-26",
            "command": "python3 tools/rebuild/run.py run --function 0x300ec",
            "tool": "run.py",
            "source_digest": "sha256:" + "0" * 64,
            "fingerprint": "sha256:" + "0" * 64,
            "checks": {
                name: {"verdict": verdict, "detail": detail}
                for name, (verdict, detail) in checks.items()
            },
        }

    def full_record(self) -> dict:
        """A function record that holds every field of the schema."""
        record = self.record(
            object_offset="0x200ec",
            size=12,
            name="free",
            role="Release a block.",
            confidence="observed",
            section="Program functions",
            module="free",
            symbol="free_",
            count=3,
            implementation="assembly",
            provenance="library",
            library=self.library(),
        )
        record["result"] = self.result({"build": ("pass", "the module builds")})
        return record

    def module_record(self, **overrides: object) -> dict:
        base: dict = {
            "name": "free",
            "exe": "free.exe",
            "sources": [{"file": "free.c", "compiler": "wcc386"}],
        }
        base.update(overrides)
        return base

    def full_module(self) -> dict:
        """A module record that holds every field of the schema."""
        module = self.module_record(
            map="free.map",
            run={
                "command": "free.exe > free_out.txt",
                "output": "free_out.txt",
                "expect": ["DONE"],
            },
            toolchain="watcom10",
            status="named",
            checks=["build"],
        )
        module["result"] = self.result({"build": ("pass", "the module builds")})
        return module

    def schema(self, name: str) -> dict:
        return json.loads((store.CONTRACTS_DIR / name).read_text())

    def check_result(self, **overrides: object) -> dict:
        result: dict = {
            "verdict": "pass",
            "detail": "the module builds",
            "backend": "dosker",
            "image": "freedos:1.3",
            "image_digest": "sha256:" + "a" * 64,
            "engine": "qemu",
            "agent_version": "0.1.5",
            "exit_code": 0,
            "duration_s": 1.25,
            "output_sha256": "sha256:" + "b" * 64,
            "extender_digest": "sha256:" + "c" * 64,
        }
        result.update(overrides)
        return result

    def validate_check_result(self, value: dict) -> list[str]:
        check_schema = self.schema("record.schema.json")["$defs"]["check_result"]
        return schema.validate(
            value, check_schema, base_dir=store.CONTRACTS_DIR
        )

    def fingerprint_env(
        self,
    ) -> tuple[Path, Path, Path, Path, dict, dict]:
        """A rebuild tree, a record, and a module for the fingerprint tests."""
        rebuild = self.root / "rebuild"
        work = self.root / "work"
        tools = self.root / "tools"
        original = self.root / "STARTH.EXE"
        rebuild.mkdir(parents=True, exist_ok=True)
        work.mkdir(parents=True, exist_ok=True)
        (tools / "rebuild").mkdir(parents=True, exist_ok=True)
        for name in ("chk.asm", "stack.asm", "cstart.c"):
            (rebuild / name).write_bytes(f"shared {name}".encode())
        (rebuild / "free.c").write_bytes(b"int free_(void *p) { return 0; }")
        for name in store.TOOL_FILES:
            (tools / name).write_bytes(f"tool {name}".encode())
        (work / "free.exe").write_bytes(b"EXE")
        (work / "free.map").write_bytes(b"MAP")
        original.write_bytes(b"ORIGINAL")
        module = {
            "name": "free",
            "exe": "free.exe",
            "map": "free.map",
            "sources": [{"file": "free.c", "compiler": "wcc386"}],
        }
        record = self.record(
            name="free",
            module="free",
            symbol="free_",
            count=3,
            checks=["build", "identity"],
        )
        return rebuild, work, tools, original, record, module

    def fingerprint_of(
        self,
        rebuild: Path,
        work: Path,
        tools: Path,
        original: Path,
        record: dict,
        module: dict | None,
        mode: dict | None = None,
        *,
        library: dict | None = None,
    ) -> str:
        return store.compute_fingerprint(
            record,
            module,
            library=library,
            rebuild_dir=rebuild,
            work_dir=work,
            tools_dir=tools,
            original=original,
            mode=mode,
        )

    def test_run_mode_holds_the_three_fields(self) -> None:
        run = store.run_mode(False, False)
        self.assertFalse(run["strict"])
        self.assertEqual(run["toolchain"], "v2")
        self.assertEqual(run["runtime"], "run")
        self.assertEqual(store.run_mode(False, True)["runtime"], "skip")

    def test_run_mode_takes_the_toolchain(self) -> None:
        self.assertEqual(
            store.run_mode(True, False, "watcom10")["toolchain"], "watcom10"
        )
        self.assertEqual(store.run_mode(True, False)["toolchain"], "v2")

    def test_module_toolchain_defaults_to_v2(self) -> None:
        self.assertEqual(store.module_toolchain({"name": "free"}), "v2")

    def test_module_toolchain_reads_the_field(self) -> None:
        module = {"name": "free", "toolchain": "watcom10"}
        self.assertEqual(store.module_toolchain(module), "watcom10")

    def test_save_module_writes_through_the_store(self) -> None:
        module = self.module_record()
        store.save_module(module)
        self.assertEqual(store.load_module("free"), module)
        text = store.module_path("free").read_text()
        self.assertEqual(text, json.dumps(module, indent=2, sort_keys=True) + "\n")

    def test_load_module_file_reads_a_module(self) -> None:
        module = self.module_record()
        path = self.root / "recipe.json"
        path.write_text(json.dumps(module))
        self.assertEqual(store.load_module_file(path), module)

    def test_load_module_file_rejects_a_missing_file(self) -> None:
        path = self.root / "missing.json"
        with self.assertRaises(ValueError) as context:
            store.load_module_file(path)
        self.assertIn(str(path), str(context.exception))

    def test_advance_status_build_passes(self) -> None:
        self.assertEqual(
            store.advance_status(["build"], {"build": "pass"}, False), "rebuilt"
        )

    def test_advance_status_identity_fails(self) -> None:
        verdicts = {"build": "pass", "identity": "fail"}
        self.assertEqual(
            store.advance_status(["build", "identity"], verdicts, True), "rebuilt"
        )

    def test_advance_status_behavior_fails(self) -> None:
        verdicts = {"build": "pass", "identity": "pass", "behavior": "fail"}
        checks = ["build", "identity", "behavior"]
        self.assertEqual(
            store.advance_status(checks, verdicts, True), "matching"
        )

    def test_advance_status_identity_only(self) -> None:
        self.assertEqual(
            store.advance_status(["identity"], {"identity": "pass"}, True),
            "verified",
        )

    def test_advance_status_all_pass(self) -> None:
        checks = ["build", "identity", "behavior"]
        verdicts = {name: "pass" for name in checks}
        self.assertEqual(
            store.advance_status(checks, verdicts, True), "verified"
        )

    def test_advance_status_behavior_only(self) -> None:
        self.assertEqual(
            store.advance_status(["behavior"], {"behavior": "pass"}, True),
            "verified",
        )

    def test_advance_status_skip(self) -> None:
        verdicts = {"build": "pass", "identity": "skip"}
        self.assertIsNone(
            store.advance_status(["build", "identity"], verdicts, True)
        )

    def test_advance_status_build_fails_demotes_a_named_record(self) -> None:
        verdicts = {"build": "fail", "identity": "pass"}
        self.assertEqual(
            store.advance_status(["build", "identity"], verdicts, True), "named"
        )

    def test_advance_status_build_fails_demotes_an_unnamed_record(self) -> None:
        verdicts = {"build": "fail", "identity": "pass"}
        self.assertEqual(
            store.advance_status(["build", "identity"], verdicts, False),
            "unknown",
        )

    def test_advance_status_behavior_fails_without_identity_demotes_a_named_record(
        self,
    ) -> None:
        self.assertEqual(
            store.advance_status(["behavior"], {"behavior": "fail"}, True),
            "named",
        )

    def test_advance_status_behavior_fails_without_identity_demotes_an_unnamed_record(
        self,
    ) -> None:
        self.assertEqual(
            store.advance_status(["behavior"], {"behavior": "fail"}, False),
            "unknown",
        )

    def test_advance_status_build_passes_and_behavior_fails_demotes_a_named_record(
        self,
    ) -> None:
        verdicts = {"build": "pass", "behavior": "fail"}
        self.assertEqual(
            store.advance_status(["build", "behavior"], verdicts, True), "named"
        )

    def test_advance_status_build_passes_and_behavior_fails_demotes_an_unnamed_record(
        self,
    ) -> None:
        verdicts = {"build": "pass", "behavior": "fail"}
        self.assertEqual(
            store.advance_status(["build", "behavior"], verdicts, False),
            "unknown",
        )

    def test_advance_status_build_and_behavior_pass_gives_verified(self) -> None:
        self.assertEqual(
            store.advance_status(["build"], {"build": "pass"}, True), "rebuilt"
        )
        verdicts = {"build": "pass", "behavior": "pass"}
        self.assertEqual(
            store.advance_status(["build", "behavior"], verdicts, True),
            "verified",
        )

    def test_supported_status_from_result(self) -> None:
        record = self.record(
            name="free",
            status="rebuilt",
            checks=["build", "identity", "behavior"],
            result=self.result(
                {
                    "build": ("pass", "the module builds"),
                    "identity": ("pass", "the modules are byte-identical"),
                    "behavior": ("fail", "the output differs"),
                }
            ),
        )
        self.assertEqual(store.supported_status(record), "matching")

    def test_stored_verdict_reports_a_stored_fail(self) -> None:
        record = self.record(
            result=self.result({"build": ("fail", "the module does not build")})
        )
        self.assertEqual(store.stored_verdict(record), "FAIL")

    def test_stored_verdict_reports_a_stored_pass(self) -> None:
        record = self.record(
            result=self.result({"build": ("pass", "the module builds")})
        )
        self.assertEqual(store.stored_verdict(record), "PASS")

    def test_match_bucket_maps_each_match(self) -> None:
        self.assertEqual(store.match_bucket("exact-bytes"), "exact")
        self.assertEqual(store.match_bucket("exact-relocations"), "relocation-only")
        self.assertEqual(store.match_bucket("same-shape"), "shape")
        self.assertEqual(store.match_bucket("same-mnemonics"), "shape")
        self.assertIsNone(store.match_bucket("different"))

    def test_result_bucket_prefers_identity(self) -> None:
        checks = {
            "identity": {"verdict": "pass", "match": "exact-bytes"},
            "behavior": {"verdict": "pass"},
        }
        self.assertEqual(
            store.result_bucket(checks, ["identity", "behavior"]), "exact"
        )

    def test_result_bucket_reports_behavior_only(self) -> None:
        checks = {"behavior": {"verdict": "pass"}}
        self.assertEqual(
            store.result_bucket(checks, ["behavior"]), "behavior-only"
        )

    def test_result_bucket_maps_a_failed_shape_match(self) -> None:
        checks = {"identity": {"verdict": "fail", "match": "same-shape"}}
        self.assertEqual(store.result_bucket(checks, ["identity"]), "shape")
        checks = {"identity": {"verdict": "fail", "match": "same-mnemonics"}}
        self.assertEqual(store.result_bucket(checks, ["identity"]), "shape")

    def test_result_bucket_ignores_a_failed_different_match(self) -> None:
        checks = {"identity": {"verdict": "fail", "match": "different"}}
        self.assertIsNone(store.result_bucket(checks, ["identity"]))

    def test_result_bucket_ignores_an_absent_match(self) -> None:
        checks = {
            "identity": {"verdict": "fail"},
            "behavior": {"verdict": "pass"},
        }
        self.assertIsNone(store.result_bucket(checks, ["identity", "behavior"]))

    def test_is_stale_no_result(self) -> None:
        self.assertFalse(store.is_stale(self.record(), "sha256:" + "0" * 64))

    def test_is_stale_fingerprint_change(self) -> None:
        record = self.record(result={"fingerprint": "sha256:" + "1" * 64})
        self.assertFalse(store.is_stale(record, "sha256:" + "1" * 64))
        self.assertTrue(store.is_stale(record, "sha256:" + "2" * 64))

    def test_is_stale_without_stored_fingerprint(self) -> None:
        record = self.record(result={"source_digest": "sha256:" + "0" * 64})
        self.assertTrue(store.is_stale(record, "sha256:" + "1" * 64))

    def test_source_is_stale_no_result(self) -> None:
        self.assertFalse(store.source_is_stale(self.record(), "sha256:" + "0" * 64))

    def test_source_is_stale_digest_change(self) -> None:
        record = self.record(result={"source_digest": "sha256:" + "1" * 64})
        self.assertFalse(store.source_is_stale(record, "sha256:" + "1" * 64))
        self.assertTrue(store.source_is_stale(record, "sha256:" + "2" * 64))

    def test_source_digest_changes_with_content(self) -> None:
        (self.root / "one.c").write_bytes(b"one")
        (self.root / "two.c").write_bytes(b"two")
        first = store.source_digest(
            {"sources": [{"file": "one.c", "compiler": "wcc386"}]}, self.root
        )
        second = store.source_digest(
            {"sources": [{"file": "two.c", "compiler": "wcc386"}]}, self.root
        )
        self.assertNotEqual(first, second)
        self.assertEqual(
            first,
            store.source_digest(
                {"sources": [{"file": "one.c", "compiler": "wcc386"}]},
                self.root,
            ),
        )
        pattern = re.compile(r"^sha256:[0-9a-f]{64}$")
        self.assertRegex(first, pattern)
        self.assertRegex(second, pattern)

    def test_fingerprint_is_stable(self) -> None:
        rebuild, work, tools, original, record, module = self.fingerprint_env()
        mode = store.run_mode(True, False)
        self.assertEqual(
            self.fingerprint_of(
                rebuild, work, tools, original, record, module, mode
            ),
            self.fingerprint_of(
                rebuild, work, tools, original, record, module, mode
            ),
        )
        self.assertRegex(
            self.fingerprint_of(
                rebuild, work, tools, original, record, module, mode
            ),
            re.compile(r"^sha256:[0-9a-f]{64}$"),
        )

    def test_fingerprint_changes_with_strict_mode(self) -> None:
        rebuild, work, tools, original, record, module = self.fingerprint_env()
        strict = store.run_mode(True, False)
        allow_shape = store.run_mode(False, False)
        self.assertNotEqual(
            self.fingerprint_of(
                rebuild, work, tools, original, record, module, strict
            ),
            self.fingerprint_of(
                rebuild, work, tools, original, record, module, allow_shape
            ),
        )

    def test_fingerprint_ignores_the_runtime_mode(self) -> None:
        rebuild, work, tools, original, record, module = self.fingerprint_env()
        run = store.run_mode(True, False)
        skip = store.run_mode(True, True)
        self.assertEqual(
            self.fingerprint_of(
                rebuild, work, tools, original, record, module, run
            ),
            self.fingerprint_of(
                rebuild, work, tools, original, record, module, skip
            ),
        )

    def test_fingerprint_changes_with_the_toolchain(self) -> None:
        rebuild, work, tools, original, record, module = self.fingerprint_env()
        v2 = store.run_mode(True, False)
        other = {**v2, "toolchain": "other"}
        self.assertNotEqual(
            self.fingerprint_of(
                rebuild, work, tools, original, record, module, v2
            ),
            self.fingerprint_of(
                rebuild, work, tools, original, record, module, other
            ),
        )

    def test_fingerprint_changes_with_the_module_toolchain(self) -> None:
        rebuild, work, tools, original, record, module = self.fingerprint_env()
        v2 = {**module, "toolchain": "v2"}
        period = {**module, "toolchain": "watcom10"}
        self.assertNotEqual(
            self.fingerprint_of(rebuild, work, tools, original, record, v2),
            self.fingerprint_of(rebuild, work, tools, original, record, period),
        )

    def test_tool_files_include_the_period_harness(self) -> None:
        for name in (
            "rebuild/harness_dos.py",
            "rebuild/watcom10_setup.py",
            "rebuild/toolchain.py",
        ):
            self.assertIn(name, store.TOOL_FILES)

    def test_mode_fields_mark_a_missing_mode(self) -> None:
        self.assertEqual(store._mode_fields(None), b"<none>")

    def test_fingerprint_changes_with_source_content(self) -> None:
        rebuild, work, tools, original, record, module = self.fingerprint_env()
        before = self.fingerprint_of(rebuild, work, tools, original, record, module)
        (rebuild / "free.c").write_bytes(b"changed")
        after = self.fingerprint_of(rebuild, work, tools, original, record, module)
        self.assertNotEqual(before, after)

    def test_fingerprint_changes_with_shared_source(self) -> None:
        rebuild, work, tools, original, record, module = self.fingerprint_env()
        before = self.fingerprint_of(rebuild, work, tools, original, record, module)
        (rebuild / "chk.asm").write_bytes(b"changed")
        after = self.fingerprint_of(rebuild, work, tools, original, record, module)
        self.assertNotEqual(before, after)

    def test_fingerprint_changes_with_recipe(self) -> None:
        rebuild, work, tools, original, record, module = self.fingerprint_env()
        before = self.fingerprint_of(rebuild, work, tools, original, record, module)
        changed = {
            **module,
            "sources": [
                {**module["sources"][0], "flags": ["-of+"]}
            ],
        }
        after = self.fingerprint_of(rebuild, work, tools, original, record, changed)
        self.assertNotEqual(before, after)

    def test_fingerprint_changes_with_record_fields(self) -> None:
        rebuild, work, tools, original, record, module = self.fingerprint_env()
        before = self.fingerprint_of(rebuild, work, tools, original, record, module)
        self.assertNotEqual(
            before,
            self.fingerprint_of(
                rebuild, work, tools, original, {**record, "symbol": "other_"}, module
            ),
        )
        self.assertNotEqual(
            before,
            self.fingerprint_of(
                rebuild, work, tools, original, {**record, "count": 4}, module
            ),
        )
        self.assertNotEqual(
            before,
            self.fingerprint_of(
                rebuild,
                work,
                tools,
                original,
                {**record, "checks": ["build"]},
                module,
            ),
        )

    def test_fingerprint_changes_with_the_record_size(self) -> None:
        rebuild, work, tools, original, record, module = self.fingerprint_env()
        before = self.fingerprint_of(
            rebuild, work, tools, original, {**record, "size": 5}, module
        )
        after = self.fingerprint_of(
            rebuild, work, tools, original, {**record, "size": 6}, module
        )
        self.assertNotEqual(before, after)

    def test_fingerprint_changes_with_tool_code(self) -> None:
        rebuild, work, tools, original, record, module = self.fingerprint_env()
        before = self.fingerprint_of(rebuild, work, tools, original, record, module)
        (tools / "rebuild/run.py").write_bytes(b"changed")
        after = self.fingerprint_of(rebuild, work, tools, original, record, module)
        self.assertNotEqual(before, after)

    def test_fingerprint_changes_with_original(self) -> None:
        rebuild, work, tools, original, record, module = self.fingerprint_env()
        before = self.fingerprint_of(rebuild, work, tools, original, record, module)
        original.write_bytes(b"changed")
        after = self.fingerprint_of(rebuild, work, tools, original, record, module)
        self.assertNotEqual(before, after)

    def test_fingerprint_changes_when_artifact_missing(self) -> None:
        rebuild, work, tools, original, record, module = self.fingerprint_env()
        before = self.fingerprint_of(rebuild, work, tools, original, record, module)
        (work / "free.exe").unlink()
        after = self.fingerprint_of(rebuild, work, tools, original, record, module)
        self.assertNotEqual(before, after)
        (work / "free.map").unlink()
        again = self.fingerprint_of(rebuild, work, tools, original, record, module)
        self.assertNotEqual(after, again)

    def test_fingerprint_ignores_status_and_result(self) -> None:
        rebuild, work, tools, original, record, module = self.fingerprint_env()
        before = self.fingerprint_of(rebuild, work, tools, original, record, module)
        annotated = {
            **module,
            "status": "verified",
            "result": {"date": "2026-10-26", "checks": {}},
        }
        self.assertEqual(
            before,
            self.fingerprint_of(rebuild, work, tools, original, record, annotated),
        )

    def test_fingerprint_ignores_documentation_fields(self) -> None:
        rebuild, work, tools, original, record, module = self.fingerprint_env()
        before = self.fingerprint_of(rebuild, work, tools, original, record, module)
        documented = {
            **record,
            "name": "another name",
            "role": "Release a block.",
            "confidence": "inferred",
            "section": "Program functions",
            "evidence": [{"kind": "note", "text": "a note"}],
            "notes": [{"date": "2026-10-26", "text": "a note"}],
            "implementation": "assembly",
            "provenance": "library",
        }
        self.assertEqual(
            before,
            self.fingerprint_of(
                rebuild, work, tools, original, documented, module
            ),
        )

    def test_fingerprint_changes_with_doskerfile(self) -> None:
        rebuild, work, tools, original, record, module = self.fingerprint_env()
        doskerfiles = rebuild / "doskerfiles"
        doskerfiles.mkdir(parents=True, exist_ok=True)
        for name in dosker.DOSKERFILE_NAMES:
            path = doskerfiles / name
            path.write_bytes(b"FROM freedos:1.3\n")
            before = self.fingerprint_of(
                rebuild, work, tools, original, record, module
            )
            path.write_bytes(b"FROM freedos:1.4\n")
            after = self.fingerprint_of(
                rebuild, work, tools, original, record, module
            )
            self.assertNotEqual(before, after, name)

    def test_fingerprint_changes_with_setup_digest(self) -> None:
        rebuild, work, tools, original, record, module = self.fingerprint_env()
        setup = self.root / "dosker" / "setup.json"
        setup.parent.mkdir(parents=True, exist_ok=True)
        setup.write_text(json.dumps({"base_digest": "sha256:" + "0" * 64}) + "\n")
        before = self.fingerprint_of(rebuild, work, tools, original, record, module)
        setup.write_text(json.dumps({"base_digest": "sha256:" + "1" * 64}) + "\n")
        after = self.fingerprint_of(rebuild, work, tools, original, record, module)
        self.assertNotEqual(before, after)

    def test_fingerprint_ignores_the_map_creation_time(self) -> None:
        rebuild, work, tools, original, record, module = self.fingerprint_env()
        header = (
            b"Open Watcom Linker Version 2.0 beta Oct 24 2026 05:08:27 (32-bit)\r\n"
            b"Copyright (c) 2002-2026 The Open Watcom Contributors. All Rights Reserved.\r\n"
            b"Portions Copyright (c) 1985-2002 Sybase, Inc. All Rights Reserved.\r\n"
        )
        (work / "free.map").write_bytes(
            header + b"Created on:       26/11/25 15:09:10\r\n"
        )
        before = self.fingerprint_of(rebuild, work, tools, original, record, module)
        (work / "free.map").write_bytes(
            header + b"Created on:       27/11/25 16:10:11\r\n"
        )
        after = self.fingerprint_of(rebuild, work, tools, original, record, module)
        self.assertEqual(before, after)

    def test_fingerprint_changes_with_map_content(self) -> None:
        rebuild, work, tools, original, record, module = self.fingerprint_env()
        header = (
            b"Open Watcom Linker Version 2.0 beta Oct 24 2026 05:08:27 (32-bit)\r\n"
            b"Copyright (c) 2002-2026 The Open Watcom Contributors. All Rights Reserved.\r\n"
            b"Portions Copyright (c) 1985-2002 Sybase, Inc. All Rights Reserved.\r\n"
            b"Created on:       26/11/25 15:09:10\r\n"
        )
        (work / "free.map").write_bytes(header + b"Executable Image: one\r\n")
        before = self.fingerprint_of(rebuild, work, tools, original, record, module)
        (work / "free.map").write_bytes(header + b"Executable Image: two\r\n")
        after = self.fingerprint_of(rebuild, work, tools, original, record, module)
        self.assertNotEqual(before, after)

    def test_fingerprint_changes_with_pinned_version(self) -> None:
        rebuild, work, tools, original, record, module = self.fingerprint_env()
        before = self.fingerprint_of(rebuild, work, tools, original, record, module)
        with mock.patch.object(store.dosker, "PINNED_VERSION", "9.9.9"):
            after = self.fingerprint_of(
                rebuild, work, tools, original, record, module
            )
        self.assertNotEqual(before, after)

    def test_fingerprint_accepts_a_missing_map(self) -> None:
        rebuild, work, tools, original, record, module = self.fingerprint_env()
        before = self.fingerprint_of(rebuild, work, tools, original, record, module)
        (work / "free.map").unlink()
        after = self.fingerprint_of(rebuild, work, tools, original, record, module)
        self.assertNotEqual(before, after)
    def test_fingerprint_changes_with_the_library_entry(self) -> None:
        rebuild, work, tools, original, record, module = self.fingerprint_env()
        self.assertNotEqual(
            self.fingerprint_of(
                rebuild,
                work,
                tools,
                original,
                record,
                module,
                library=self.library(),
            ),
            self.fingerprint_of(
                rebuild,
                work,
                tools,
                original,
                record,
                module,
                library=self.library(symbol="_malloc_r"),
            ),
        )

    def test_fingerprint_without_a_module_is_stable(self) -> None:
        rebuild, work, tools, original, _, _ = self.fingerprint_env()
        record = self.record(checks=["identity"])
        entry = self.library()
        self.assertEqual(
            self.fingerprint_of(
                rebuild, work, tools, original, record, None, library=entry
            ),
            self.fingerprint_of(
                rebuild, work, tools, original, record, None, library=entry
            ),
        )

    def test_fingerprint_without_a_module_changes_with_the_original(self) -> None:
        rebuild, work, tools, original, _, _ = self.fingerprint_env()
        record = self.record(checks=["identity"])
        entry = self.library()
        before = self.fingerprint_of(
            rebuild, work, tools, original, record, None, library=entry
        )
        original.write_bytes(b"OTHER")
        after = self.fingerprint_of(
            rebuild, work, tools, original, record, None, library=entry
        )
        self.assertNotEqual(before, after)

    def test_fingerprint_without_a_module_uses_the_record_library_field(
        self,
    ) -> None:
        rebuild, work, tools, original, _, _ = self.fingerprint_env()
        record = self.record(checks=["identity"], library=self.library())
        before = self.fingerprint_of(
            rebuild, work, tools, original, record, None
        )
        self.assertEqual(
            before,
            self.fingerprint_of(rebuild, work, tools, original, record, None),
        )
        changed = {
            **record,
            "library": self.library(symbol="_malloc_r"),
        }
        self.assertNotEqual(
            before,
            self.fingerprint_of(rebuild, work, tools, original, changed, None),
        )

    def test_library_fields_hashes_the_canonical_five_keys(self) -> None:
        entry = self.library()
        keys = ("file", "sha256", "module", "symbol", "object_sha256")
        expected = json.dumps(
            {key: entry[key] for key in keys},
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
        self.assertEqual(store._library_fields(entry), expected)
        partial = self.library()
        del partial["symbol"]
        with self.assertRaises(KeyError):
            store._library_fields(partial)

    def test_library_field_is_a_record_input(self) -> None:
        rebuild, work, tools, original, record, module = self.fingerprint_env()
        first = self.fingerprint_of(
            rebuild,
            work,
            tools,
            original,
            {**record, "library": self.library()},
            module,
        )
        second = self.fingerprint_of(
            rebuild,
            work,
            tools,
            original,
            {**record, "library": self.library(symbol="_malloc_r")},
            module,
        )
        self.assertNotEqual(first, second)

    def test_fingerprint_ignores_a_name_only_change(self) -> None:
        rebuild, work, tools, original, record, module = self.fingerprint_env()
        before = self.fingerprint_of(rebuild, work, tools, original, record, module)
        self.assertEqual(
            before,
            self.fingerprint_of(
                rebuild,
                work,
                tools,
                original,
                {**record, "name": "another name"},
                module,
            ),
        )

    def test_fingerprint_ignores_a_status_only_change(self) -> None:
        rebuild, work, tools, original, record, module = self.fingerprint_env()
        before = self.fingerprint_of(rebuild, work, tools, original, record, module)
        self.assertEqual(
            before,
            self.fingerprint_of(
                rebuild,
                work,
                tools,
                original,
                {**record, "status": "verified"},
                module,
            ),
        )

    def test_validate_record_address_mismatch(self) -> None:
        path = self.write_record(0x300EC, self.record(address="0x300f0"))
        violations = store.validate_record(path)
        self.assertEqual(len(violations), 1)
        self.assertIn(str(path), violations[0])
        self.assertIn("address", violations[0])

    def test_validate_record_unknown_status(self) -> None:
        path = self.write_record(0x300EC, self.record(status="done"))
        violations = store.validate_record(path)
        self.assertEqual(len(violations), 1)
        self.assertIn("status", violations[0])

    def test_schema_rejects_unknown_implementation(self) -> None:
        record = self.record(implementation="pascal")
        violations = schema.validate(
            record,
            self.schema("record.schema.json"),
            base_dir=store.CONTRACTS_DIR,
        )
        self.assertEqual(len(violations), 1)
        self.assertIn("implementation", violations[0])

    def test_check_result_accepts_the_evidence(self) -> None:
        self.assertEqual(self.validate_check_result(self.check_result()), [])

    def test_check_result_rejects_a_bad_backend(self) -> None:
        violations = self.validate_check_result(
            self.check_result(backend="godot")
        )
        self.assertEqual(len(violations), 1)
        self.assertIn("backend", violations[0])

    def test_check_result_rejects_a_bad_output_digest(self) -> None:
        violations = self.validate_check_result(
            self.check_result(output_sha256="abc")
        )
        self.assertEqual(len(violations), 1)
        self.assertIn("output_sha256", violations[0])

    def test_check_result_rejects_a_bad_extender_digest(self) -> None:
        violations = self.validate_check_result(
            self.check_result(extender_digest="abc")
        )
        self.assertEqual(len(violations), 1)
        self.assertIn("extender_digest", violations[0])

    def test_check_result_rejects_a_negative_duration(self) -> None:
        violations = self.validate_check_result(
            self.check_result(duration_s=-1.5)
        )
        self.assertEqual(len(violations), 1)
        self.assertIn("duration_s", violations[0])
    def test_schema_rejects_a_missing_provenance(self) -> None:
        record = self.full_record()
        del record["provenance"]
        violations = schema.validate(
            record,
            self.schema("record.schema.json"),
            base_dir=store.CONTRACTS_DIR,
        )
        self.assertEqual(len(violations), 1)
        self.assertIn("provenance", violations[0])

    def test_schema_rejects_an_unknown_provenance(self) -> None:
        record = self.full_record()
        record["provenance"] = "pascal"
        violations = schema.validate(
            record,
            self.schema("record.schema.json"),
            base_dir=store.CONTRACTS_DIR,
        )
        self.assertEqual(len(violations), 1)
        self.assertIn("provenance", violations[0])
        self.assertIn("pascal", violations[0])

    def test_schema_accepts_a_library_field(self) -> None:
        violations = schema.validate(
            self.full_record(),
            self.schema("record.schema.json"),
            base_dir=store.CONTRACTS_DIR,
        )
        self.assertEqual(violations, [])

    def test_schema_rejects_a_library_without_the_symbol(self) -> None:
        record = self.full_record()
        del record["library"]["symbol"]
        violations = schema.validate(
            record,
            self.schema("record.schema.json"),
            base_dir=store.CONTRACTS_DIR,
        )
        self.assertEqual(len(violations), 1)
        self.assertIn("symbol", violations[0])

    def test_schema_rejects_a_bad_library_digest(self) -> None:
        record = self.full_record()
        record["library"]["sha256"] = "a" * 64
        violations = schema.validate(
            record,
            self.schema("record.schema.json"),
            base_dir=store.CONTRACTS_DIR,
        )
        self.assertEqual(len(violations), 1)
        self.assertIn("sha256", violations[0])

    def test_validate_record_data_provenance_requires_not_a_function_status(
        self,
    ) -> None:
        path = self.write_record(0x300EC, self.record(provenance="data"))
        violations = store.validate_record(path)
        self.assertEqual(len(violations), 1)
        self.assertIn("not_a_function", violations[0])

    def test_validate_record_not_a_function_provenance_requires_not_a_function_status(
        self,
    ) -> None:
        path = self.write_record(
            0x300EC, self.record(provenance="not_a_function")
        )
        violations = store.validate_record(path)
        self.assertEqual(len(violations), 1)
        self.assertIn("not_a_function", violations[0])

    def test_validate_record_library_provenance_accepts_any_status(self) -> None:
        path = self.write_record(0x300EC, self.record(provenance="library"))
        self.assertEqual(store.validate_record(path), [])

    def test_schema_accepts_a_result_with_a_mode(self) -> None:
        record = self.full_record()
        record["result"]["mode"] = {
            "strict": True,
            "toolchain": "v2",
            "runtime": "run",
        }
        violations = schema.validate(
            record,
            self.schema("record.schema.json"),
            base_dir=store.CONTRACTS_DIR,
        )
        self.assertEqual(violations, [])

    def test_schema_accepts_a_module_toolchain(self) -> None:
        module = self.full_module()
        self.assertEqual(
            schema.validate(
                module,
                self.schema("module.schema.json"),
                base_dir=store.CONTRACTS_DIR,
            ),
            [],
        )

    def test_schema_rejects_an_unknown_module_toolchain(self) -> None:
        module = self.full_module()
        module["toolchain"] = "watcom11"
        violations = schema.validate(
            module,
            self.schema("module.schema.json"),
            base_dir=store.CONTRACTS_DIR,
        )
        self.assertEqual(len(violations), 1)
        self.assertIn("toolchain", violations[0])

    def test_schema_accepts_a_result_mode_with_watcom10(self) -> None:
        record = self.full_record()
        record["result"]["mode"] = {
            "strict": True,
            "toolchain": "watcom10",
            "runtime": "run",
        }
        violations = schema.validate(
            record,
            self.schema("record.schema.json"),
            base_dir=store.CONTRACTS_DIR,
        )
        self.assertEqual(violations, [])

    def test_schema_rejects_an_unknown_result_toolchain(self) -> None:
        record = self.full_record()
        record["result"]["mode"] = {
            "strict": True,
            "toolchain": "other",
            "runtime": "run",
        }
        violations = schema.validate(
            record,
            self.schema("record.schema.json"),
            base_dir=store.CONTRACTS_DIR,
        )
        self.assertEqual(len(violations), 1)
        self.assertIn("toolchain", violations[0])

    def test_schema_rejects_an_unknown_runtime_mode(self) -> None:
        record = self.full_record()
        record["result"]["mode"] = {
            "strict": True,
            "toolchain": "v2",
            "runtime": "sometimes",
        }
        violations = schema.validate(
            record,
            self.schema("record.schema.json"),
            base_dir=store.CONTRACTS_DIR,
        )
        self.assertEqual(len(violations), 1)
        self.assertIn("runtime", violations[0])

    def test_schema_accepts_each_identity_match(self) -> None:
        for match in (
            "exact-bytes",
            "exact-relocations",
            "same-shape",
            "same-mnemonics",
            "different",
        ):
            record = self.full_record()
            record["result"]["checks"]["identity"] = {
                "verdict": "pass",
                "detail": "the instruction sequences are equal",
                "match": match,
            }
            with self.subTest(match=match):
                violations = schema.validate(
                    record,
                    self.schema("record.schema.json"),
                    base_dir=store.CONTRACTS_DIR,
                )
                self.assertEqual(violations, [])

    def test_schema_rejects_an_unknown_identity_match(self) -> None:
        record = self.full_record()
        record["result"]["checks"]["identity"] = {
            "verdict": "pass",
            "detail": "the instruction sequences are equal",
            "match": "close",
        }
        violations = schema.validate(
            record,
            self.schema("record.schema.json"),
            base_dir=store.CONTRACTS_DIR,
        )
        self.assertEqual(len(violations), 1)
        self.assertIn("match", violations[0])
        self.assertIn("is not in", violations[0])

    def test_validate_record_named_without_name(self) -> None:
        path = self.write_record(0x300EC, self.record(status="named"))
        violations = store.validate_record(path)
        self.assertEqual(len(violations), 1)
        self.assertIn("requires a name", violations[0])

    def test_validate_record_verified_without_result(self) -> None:
        path = self.write_record(
            0x300EC, self.record(name="free", status="verified")
        )
        violations = store.validate_record(path)
        self.assertEqual(len(violations), 1)
        self.assertIn("requires a result", violations[0])

    def test_validate_record_verified_without_passing_identity(self) -> None:
        self.write_module(
            "free",
            {
                "name": "free",
                "exe": "free.exe",
                "map": "free.map",
                "sources": [{"file": "free.c", "compiler": "wcc386"}],
            },
        )
        record = self.record(
            name="free",
            status="verified",
            module="free",
            symbol="free_",
            checks=["build", "identity"],
            result=self.result(
                {
                    "build": ("pass", "the module builds"),
                    "identity": ("fail", "the instruction sequences differ"),
                }
            ),
        )
        path = self.write_record(0x300EC, record)
        violations = store.validate_record(path)
        self.assertTrue(
            any("passing identity" in message for message in violations)
        )

    def test_validate_record_check_without_result(self) -> None:
        self.write_module(
            "free",
            {
                "name": "free",
                "exe": "free.exe",
                "map": "free.map",
                "sources": [{"file": "free.c", "compiler": "wcc386"}],
            },
        )
        record = self.record(
            name="free",
            status="named",
            module="free",
            symbol="free_",
            checks=["build", "identity"],
            result=self.result({"build": ("pass", "the module builds")}),
        )
        path = self.write_record(0x300EC, record)
        violations = store.validate_record(path)
        self.assertEqual(len(violations), 1)
        self.assertIn("no check result", violations[0])

    def test_validate_record_unknown_check(self) -> None:
        path = self.write_record(
            0x300EC, self.record(checks=["build", "compare"])
        )
        violations = store.validate_record(path)
        self.assertEqual(len(violations), 1)
        self.assertIn("compare", violations[0])

    def test_validate_record_unknown_module(self) -> None:
        record = self.record(module="ghost", symbol="ghost_")
        path = self.write_record(0x300EC, record)
        violations = store.validate_record(path)
        self.assertEqual(len(violations), 1)
        self.assertIn("ghost", violations[0])

    def test_validate_record_module_without_symbol(self) -> None:
        self.write_module(
            "free",
            {
                "name": "free",
                "exe": "free.exe",
                "sources": [{"file": "free.c", "compiler": "wcc386"}],
            },
        )
        path = self.write_record(0x300EC, self.record(module="free"))
        violations = store.validate_record(path)
        self.assertEqual(len(violations), 1)
        self.assertIn("symbol", violations[0])

    def test_validate_record_identity_without_module(self) -> None:
        path = self.write_record(
            0x300EC, self.record(checks=["build", "identity"])
        )
        violations = store.validate_record(path)
        self.assertEqual(len(violations), 1)
        self.assertIn("requires a module", violations[0])

    def test_identity_with_a_library_field_needs_no_module(self) -> None:
        record = self.record(checks=["identity"], library=self.library())
        path = self.write_record(0x300EC, record)
        self.assertEqual(store.validate_record(path), [])

    def test_identity_with_a_module_and_a_library_field_needs_no_module_map(
        self,
    ) -> None:
        self.write_module(
            "driver",
            {
                "name": "driver",
                "exe": "driver.exe",
                "sources": [{"file": "driver.c", "compiler": "wcc386"}],
            },
        )
        record = self.record(
            module="driver",
            symbol="driver_",
            checks=["identity"],
            library=self.library(),
        )
        path = self.write_record(0x300EC, record)
        self.assertEqual(store.validate_record(path), [])

    def test_identity_without_a_module_and_without_a_library_still_fails(
        self,
    ) -> None:
        path = self.write_record(0x300EC, self.record(checks=["identity"]))
        violations = store.validate_record(path)
        self.assertEqual(len(violations), 1)
        self.assertIn("requires a module", violations[0])

    def test_validate_record_identity_without_map(self) -> None:
        self.write_module(
            "driver",
            {
                "name": "driver",
                "exe": "driver.exe",
                "sources": [{"file": "driver.c", "compiler": "wcc386"}],
            },
        )
        record = self.record(
            module="driver", symbol="driver_", checks=["build", "identity"]
        )
        path = self.write_record(0x300EC, record)
        violations = store.validate_record(path)
        self.assertEqual(len(violations), 1)
        self.assertIn("map", violations[0])

    def test_validate_record_status_stronger_than_result(self) -> None:
        record = self.record(
            name="free",
            status="matching",
            checks=["build"],
            result=self.result({"build": ("pass", "the module builds")}),
        )
        path = self.write_record(0x300EC, record)
        violations = store.validate_record(path)
        self.assertEqual(len(violations), 1)
        self.assertIn("stronger", violations[0])

    def test_validate_record_rejects_verified_after_a_failed_build(self) -> None:
        record = self.record(
            name="free",
            status="verified",
            checks=["build"],
            result=self.result({"build": ("fail", "the module does not build")}),
        )
        path = self.write_record(0x300EC, record)
        violations = store.validate_record(path)
        self.assertEqual(len(violations), 1)
        self.assertIn("stronger", violations[0])

    def test_validate_record_finding_heading(self) -> None:
        findings = self.root / "docs/explanation/findings.md"
        findings.parent.mkdir(parents=True, exist_ok=True)
        findings.write_text("# Findings\n\n## A real heading\n")
        missing = self.record(
            evidence=[{"kind": "finding", "text": "A missing heading"}]
        )
        missing_path = self.write_record(0x300EC, missing)
        violations = store.validate_record(missing_path, root=self.root)
        self.assertEqual(len(violations), 1)
        self.assertIn("heading", violations[0])
        present = self.record(
            address="0x300f0",
            evidence=[{"kind": "finding", "text": "A real heading"}],
        )
        present_path = self.write_record(0x300F0, present)
        self.assertEqual(
            store.validate_record(present_path, root=self.root), []
        )

    def test_validate_record_missing_file(self) -> None:
        record = self.record(
            evidence=[{"kind": "file", "text": "tools/missing.c"}]
        )
        path = self.write_record(0x300EC, record)
        violations = store.validate_record(path, root=self.root)
        self.assertEqual(len(violations), 1)
        self.assertIn("missing.c", violations[0])

    def test_validate_module_status_above_named(self) -> None:
        record = {
            "name": "driver",
            "exe": "driver.exe",
            "sources": [{"file": "driver.c", "compiler": "wcc386"}],
            "status": "verified",
            "checks": ["behavior"],
        }
        path = self.write_module("driver", record)
        violations = store.validate_module(path)
        self.assertEqual(len(violations), 1)
        self.assertIn("result", violations[0])

    def test_record_round_trip(self) -> None:
        record = self.record(
            name="free",
            role="Release a block.",
            status="named",
            checks=["build"],
            evidence=[
                {"kind": "command", "text": "python3 tools/le.py info STARTH.EXE"}
            ],
            notes=[{"date": "2026-10-26", "text": "The name is recovered."}],
        )
        store.save_record(record)
        self.assertEqual(store.load_record(0x300EC), record)
        text = store.record_path(0x300EC).read_text()
        self.assertEqual(text, json.dumps(record, indent=2, sort_keys=True) + "\n")

    def test_schema_matches_record_properties(self) -> None:
        schema = self.schema("record.schema.json")
        self.assertEqual(set(self.full_record()), set(schema["properties"]))
        self.assertEqual(set(schema["required"]), set(self.record()))

    def test_schema_matches_module_properties(self) -> None:
        schema = self.schema("module.schema.json")
        self.assertEqual(set(self.full_module()), set(schema["properties"]))
        self.assertEqual(set(schema["required"]), set(self.module_record()))

    def test_is_dos_83_name(self) -> None:
        self.assertTrue(store.is_dos_83("fp_out.txt"))
        self.assertTrue(store.is_dos_83("out"))
        self.assertFalse(store.is_dos_83("dpiex_out.txt"))
        self.assertFalse(store.is_dos_83("a.b.c"))
        self.assertFalse(store.is_dos_83("bad name.txt"))

    def test_validate_module_rejects_long_output(self) -> None:
        module = self.full_module()
        module["run"]["output"] = "dpiex_out.txt"
        module["run"]["command"] = "free.exe > dpiex_out.txt"
        path = self.write_module("free", module)
        violations = store.validate_module(path)
        self.assertTrue(any("8.3" in violation for violation in violations))

    def test_validate_module_rejects_mismatched_redirect(self) -> None:
        module = self.full_module()
        module["run"]["command"] = "free.exe > other.txt"
        path = self.write_module("free", module)
        violations = store.validate_module(path)
        self.assertTrue(any("writes" in violation for violation in violations))

    def test_validate_module_rejects_missing_redirect(self) -> None:
        module = self.full_module()
        module["run"]["command"] = "free.exe"
        path = self.write_module("free", module)
        violations = store.validate_module(path)
        self.assertTrue(any("redirect" in violation for violation in violations))

    def test_module_name_collisions(self) -> None:
        first = self.full_module()
        first["name"] = "first"
        first["exe"] = "same.exe"
        first["run"] = {
            "command": "same.exe > same_out.txt",
            "output": "same_out.txt",
            "expect": ["DONE"],
        }
        self.write_module("first", first)
        second = self.full_module()
        second["name"] = "second"
        second["exe"] = "same.exe"
        second["run"] = {
            "command": "same.exe > same_out.txt",
            "output": "same_out.txt",
            "expect": ["DONE"],
        }
        self.write_module("second", second)
        violations = store.module_name_violations()
        self.assertTrue(any("executable" in violation for violation in violations))
        self.assertTrue(any("output" in violation for violation in violations))

    def test_seed_diff_added_and_lost(self) -> None:
        candidates = [0x300EC]
        records = {
            0x300F0: self.record(address="0x300f0", status="unknown"),
            0x300F8: self.record(
                address="0x300f8", status="named", name="free"
            ),
        }
        added, lost = store.seed_diff(candidates, records)
        self.assertEqual(added, [0x300EC])
        self.assertEqual(lost, [0x300F0])

    def test_seed_writes_the_game_provenance(self) -> None:
        original = self.root / "STARTH.EXE"
        original.write_bytes(b"ORIGINAL")
        with mock.patch.object(
            store, "scan_candidates", return_value=[0x300EC]
        ), mock.patch.object(store.le, "load", return_value=FakeImage()), (
            contextlib.redirect_stdout(io.StringIO())
        ):
            self.assertEqual(store.seed(False, original), 0)
        self.assertEqual(store.load_record(0x300EC)["provenance"], "game")

    def test_parse_arguments_accepts_the_provenance(self) -> None:
        with mock.patch.object(
            sys,
            "argv",
            [
                "store.py",
                "set",
                "--function",
                "0x300ec",
                "--provenance",
                "library",
            ],
        ):
            arguments = store.parse_arguments()
        self.assertEqual(arguments.provenance, "library")

    def test_set_writes_the_provenance(self) -> None:
        self.write_record(0x300EC, self.record())
        arguments = argparse.Namespace(
            function=0x300EC,
            clear_evidence=False,
            name=None,
            role=None,
            status=None,
            module=None,
            symbol=None,
            section=None,
            confidence=None,
            implementation=None,
            check=[],
            evidence=[],
            note=[],
            provenance="library",
        )
        self.assertEqual(store.command_set(arguments), 0)
        self.assertEqual(store.load_record(0x300EC)["provenance"], "library")

    def test_command_check_skips_a_non_entry_violation_for_a_non_function_record(
        self,
    ) -> None:
        original = self.root / "STARTH.EXE"
        original.write_bytes(b"ORIGINAL")
        cases = (
            ("game", "unknown", True),
            ("data", "not_a_function", False),
            ("game", "not_a_function", False),
        )
        for provenance, status, reports in cases:
            with self.subTest(provenance=provenance, status=status):
                store.record_path(0x300EC).unlink(missing_ok=True)
                self.write_record(
                    0x300EC,
                    self.record(provenance=provenance, status=status),
                )
                with mock.patch.object(
                    store,
                    "non_entry_addresses",
                    return_value=[(0x300EC, "sits inside a prologue")],
                ), mock.patch.object(
                    store.le, "load", return_value=FakeImage()
                ):
                    output = io.StringIO()
                    with contextlib.redirect_stdout(output):
                        code = store.command_check(original)
                self.assertEqual(code, 1 if reports else 0)
                if reports:
                    self.assertIn(
                        "sits inside a prologue", output.getvalue()
                    )
                else:
                    self.assertNotIn(
                        "sits inside a prologue", output.getvalue()
                    )


class PrologueTestCase(unittest.TestCase):
    """A function record must sit at the entry, not inside the prologue.

    The scan walks back over the register saves, so a record that still sits at
    the `push ebp` of a prologue that saves registers first is a stale candidate.
    The walk itself is a pure function and runs everywhere; the store check needs
    the original image and skips without it.
    """

    def test_prologue_start_walks_back_over_the_saves(self) -> None:
        self.assertEqual(
            store.le.prologue_start(b"\x53\x51\x52\x56\x57\x55\x89\xe5", 5), 0
        )
        self.assertEqual(
            store.le.prologue_start(b"\x53\x51\x52\x56\x57\x55\x8b\xec", 5), 0
        )
        self.assertEqual(store.le.prologue_start(b"\x55\x89\xe5", 0), 0)
        self.assertEqual(store.le.prologue_start(b"\x90\x55\x89\xe5", 1), 1)
        self.assertEqual(store.le.prologue_start(b"\x53\x55\x89\xe5", 1), 0)
        self.assertEqual(store.le.prologue_start(b"\x52\x53\x55\x89\xe5", 2), 1)

    def non_entry_image(self) -> PrologueImage:
        """The image of the non-entry test, with one form at each address."""
        data = bytearray(b"\x40" * 0x200)
        data[0x104] = 0x53
        data[0x105:0x108] = b"\x55\x89\xe5"
        data[0x10F:0x112] = b"\x00\x00\x00"
        data[0x11F] = 0xE9
        data[0x120:0x124] = struct.pack("<i", 0x140 - (0x11F + 5))
        return PrologueImage(data, range(0x100, 0x200))

    def test_non_entry_reason_returns_the_prologue_reason(self) -> None:
        self.assertEqual(
            store.non_entry_reason(self.non_entry_image(), 0x105),
            "sits inside a prologue",
        )

    def test_non_entry_reason_returns_none_for_an_entry(self) -> None:
        self.assertIsNone(store.non_entry_reason(self.non_entry_image(), 0x130))

    def test_non_entry_addresses_reports_each_form(self) -> None:
        image = self.non_entry_image()
        saved = store.candidate_addresses
        try:
            store.candidate_addresses = lambda: [0x105, 0x110, 0x120, 0x130]
            self.assertEqual(
                store.non_entry_addresses(image),
                [
                    (0x105, "sits inside a prologue"),
                    (0x110, "sits in alignment padding"),
                    (0x120, "sits inside a jump"),
                ],
            )
        finally:
            store.candidate_addresses = saved

    def test_non_entry_addresses_reports_the_second_prologue_form(self) -> None:
        class Image:
            def read(self, address: int, count: int) -> bytes:
                return bytes(data[address : address + count])

            def object_at(self, target: int) -> object | None:
                return object() if target in range(0x100, 0x200) else None

        data = bytearray(b"\x40" * 0x200)
        data[0x104] = 0x53
        data[0x105:0x108] = b"\x55\x8b\xec"
        saved = store.candidate_addresses
        try:
            store.candidate_addresses = lambda: [0x105]
            self.assertEqual(
                store.non_entry_addresses(Image()),
                [(0x105, "sits inside a prologue")],
            )
        finally:
            store.candidate_addresses = saved

    @unittest.skipUnless(
        store.DEFAULT_ORIGINAL.is_file(), "the original image is absent"
    )
    def test_no_game_record_sits_outside_an_entry(self) -> None:
        """Every game record sits inside an entry.

        The check skips a record whose provenance is `not_a_function` or
        `data`, or whose status is `not_a_function`, because such a record is
        not a function entry.
        """
        image = store.le.load(store.DEFAULT_ORIGINAL)
        excluded = set()
        for address in store.candidate_addresses():
            record = store.load_record(address)
            if (
                store.provenance_of(record) in ("not_a_function", "data")
                or record.get("status") == "not_a_function"
            ):
                excluded.add(address)
        offenders = [
            (address, reason)
            for address, reason in store.non_entry_addresses(image)
            if address not in excluded
        ]
        self.assertEqual(offenders, [])


class ExtentTestCase(unittest.TestCase):
    """A record's size must not reach past the next entry."""

    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.saved = store.FUNCTIONS_DIR
        store.FUNCTIONS_DIR = self.root / "functions"
        store.FUNCTIONS_DIR.mkdir(parents=True)

    def tearDown(self) -> None:
        store.sync_extents()
        store.FUNCTIONS_DIR = self.saved
        self.temporary.cleanup()

    def write(self, address: str, size: int | None, status: str = "unknown") -> None:
        record = {
            "address": address,
            "status": status,
            "checks": [],
            "evidence": [],
            "notes": [],
        }
        if size is not None:
            record["size"] = size
        store.save_record(record)

    def test_overlap_addresses_reports_a_stale_size(self) -> None:
        records = [
            {"address": "0x100", "size": 20},
            {"address": "0x110", "size": 4},
            {"address": "0x120"},
        ]
        self.assertEqual(store.overlap_addresses(records), [(0x100, 4)])

    def test_recompute_sizes_rewrites_the_stale_reach(self) -> None:
        self.write("0x100", 99)
        self.write("0x110", 99)
        self.assertEqual(store.recompute_sizes(), 2)
        self.assertEqual(store.load_record(0x100)["size"], 16)
        self.assertNotIn("size", store.load_record(0x110))
        self.assertEqual(
            store.overlap_addresses(
                [store.load_record(0x100), store.load_record(0x110)]
            ),
            [],
        )

    def original(self) -> Path:
        path = self.root / "STARTH.EXE"
        path.write_bytes(b"ORIGINAL")
        return path

    def test_seed_check_reports_an_overlap(self) -> None:
        self.write("0x100", 99)
        self.write("0x110", 4)
        with mock.patch.object(
            store, "scan_candidates", return_value=[0x100, 0x110]
        ), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(store.seed(True, self.original()), 1)

    def test_mid_prologue_migration_leaves_no_overlap(self) -> None:
        # The store before the migration: the candidates sit at the `push ebp`
        # inside the prologue, and each size reaches the next old candidate.
        self.write("0x105", 16)
        self.write("0x115", 16)
        self.write("0x125", None)

        # The fixed scan reports the true entries: the seed adds them, drops the
        # mid-prologue records, and recomputes the extents.
        with mock.patch.object(
            store, "scan_candidates", return_value=[0x100, 0x110, 0x120]
        ), mock.patch.object(store.le, "load", return_value=FakeImage()), (
            contextlib.redirect_stdout(io.StringIO())
        ):
            self.assertEqual(store.seed(False, self.original()), 0)

        self.assertEqual(store.candidate_addresses(), [0x100, 0x110, 0x120])
        for address in (0x105, 0x115, 0x125):
            self.assertFalse(store.record_path(address).exists())
        self.assertEqual(store.load_record(0x100)["size"], 16)
        self.assertEqual(store.load_record(0x110)["size"], 16)
        self.assertNotIn("size", store.load_record(0x120))
        self.assertEqual(
            store.overlap_addresses(
                [store.load_record(address) for address in store.candidate_addresses()]
            ),
            [],
        )

    def test_initial_seed_leaves_no_overlap(self) -> None:
        # The first seed: the store already holds the analysis record, whose
        # extent spans the region that the scan now splits into three entries.
        self.write("0x100", 0x40, "named")
        with mock.patch.object(
            store, "scan_candidates", return_value=[0x100, 0x110, 0x120]
        ), mock.patch.object(store.le, "load", return_value=FakeImage()), (
            contextlib.redirect_stdout(io.StringIO())
        ):
            self.assertEqual(store.seed(False, self.original()), 0)
        self.assertEqual(store.candidate_addresses(), [0x100, 0x110, 0x120])
        self.assertEqual(store.load_record(0x100)["size"], 16)
        self.assertEqual(store.load_record(0x110)["size"], 16)
        self.assertNotIn("size", store.load_record(0x120))
        self.assertEqual(
            store.overlap_addresses(
                [store.load_record(address) for address in store.candidate_addresses()]
            ),
            [],
        )

    def test_scan_candidates_adds_the_call_targets_of_the_roots(self) -> None:
        scan = mock.Mock(
            returncode=0,
            stdout="candidate function starts: 1\n  0x000300ec\n",
            stderr="",
        )
        targets = mock.Mock(
            returncode=0,
            stdout="call targets: 2\n  0x000de7fd\n  0x000de9be\n",
            stderr="",
        )
        with mock.patch.object(
            store.subprocess, "run", side_effect=[scan, targets]
        ) as run:
            result = store.scan_candidates(Path("STARTH.EXE"), [0x300EC])

        self.assertEqual(
            result, [0x300D6, 0x300EC, 0x300F8, 0xDE7FD, 0xDE9BE]
        )
        self.assertEqual(run.call_count, 2)
        target_command = run.call_args_list[1].args[0]
        self.assertEqual(target_command[2], "targets")
        self.assertEqual(target_command[3], "STARTH.EXE")
        self.assertEqual(target_command[4], "0x300ec")

    def test_manual_candidate_addition_leaves_no_overlap(self) -> None:
        # The store before the two manual candidates.  The exit record reaches
        # the free entry and the free record reaches the start-up block.
        self.write("0x300be", 0x300ec - 0x300be, "named")
        self.write("0x300ec", 0x30170 - 0x300ec, "named")
        self.write("0x30170", None, "named")

        # The prologue scan reports the free and the start-up entries; the scan
        # adds the run-time entry and the exit helper itself.
        scan = mock.Mock(
            returncode=0,
            stdout="candidate function starts: 2\n  0x000300ec\n  0x00030170\n",
            stderr="",
        )
        with mock.patch.object(store.subprocess, "run", return_value=scan), (
            mock.patch.object(store.le, "load", return_value=FakeImage())
        ), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(store.seed(False, self.original()), 0)

        self.assertEqual(
            store.candidate_addresses(),
            [0x300BE, 0x300D6, 0x300EC, 0x300F8, 0x30170],
        )
        self.assertEqual(store.load_record(0x300BE)["size"], 0x300D6 - 0x300BE)
        self.assertEqual(store.load_record(0x300D6)["size"], 0x300EC - 0x300D6)
        self.assertEqual(store.load_record(0x300EC)["size"], 0x300F8 - 0x300EC)
        self.assertEqual(store.load_record(0x300F8)["size"], 0x30170 - 0x300F8)
        self.assertNotIn("size", store.load_record(0x30170))
        self.assertEqual(
            store.overlap_addresses(
                [store.load_record(address) for address in store.candidate_addresses()]
            ),
            [],
        )

    def test_a_new_record_schedules_the_extent_recompute(self) -> None:
        self.write("0x100", 99)
        self.write("0x120", None)
        # A migration adds a record between the two entries without a seed.
        store.save_record(
            {
                "address": "0x110",
                "status": "unknown",
                "checks": [],
                "evidence": [],
                "notes": [],
            }
        )
        self.assertEqual(store.sync_extents(), 2)
        self.assertEqual(store.load_record(0x100)["size"], 16)
        self.assertEqual(store.load_record(0x110)["size"], 16)

    def test_a_removed_record_schedules_the_extent_recompute(self) -> None:
        self.write("0x100", 16)
        self.write("0x110", 16)
        self.write("0x120", None)
        store.remove_record(0x110)
        self.assertEqual(store.sync_extents(), 1)
        self.assertEqual(store.load_record(0x100)["size"], 0x20)

    def test_the_command_dispatch_syncs_a_future_migration(self) -> None:
        self.write("0x100", 99)
        self.write("0x120", None)

        def migration(arguments: argparse.Namespace) -> int:
            store.save_record(
                {
                    "address": "0x110",
                    "status": "unknown",
                    "checks": [],
                    "evidence": [],
                    "notes": [],
                }
            )
            return 0

        with mock.patch.object(
            store, "parse_arguments", return_value=argparse.Namespace(command="set")
        ), mock.patch.object(store, "command_set", migration):
            self.assertEqual(store.main(), 0)
        self.assertEqual(store.load_record(0x100)["size"], 16)

    def test_the_exit_hook_syncs_the_extents(self) -> None:
        self.write("0x100", 99)
        self.write("0x120", None)
        # A migration that imports the store and exits without a sync.
        script = (
            "import sys\n"
            "from pathlib import Path\n"
            "sys.path.insert(0, sys.argv[1])\n"
            "import store\n"
            "store.FUNCTIONS_DIR = Path(sys.argv[2])\n"
            "store.save_record({'address': '0x110', 'status': 'unknown',"
            " 'checks': [], 'evidence': [], 'notes': []})\n"
        )
        result = subprocess.run(
            [
                sys.executable,
                "-c",
                script,
                str(Path(store.__file__).resolve().parent),
                str(store.FUNCTIONS_DIR),
            ],
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(store.load_record(0x100)["size"], 16)
        self.assertEqual(store.load_record(0x110)["size"], 16)

    def test_sync_extents_is_a_no_op_when_nothing_is_dirty(self) -> None:
        self.write("0x100", 16)
        self.write("0x110", None)
        # The two new records set the mark, so the first sync runs the recompute.
        with mock.patch.object(
            store, "recompute_sizes", wraps=store.recompute_sizes
        ) as first:
            self.assertEqual(store.sync_extents(), 0)
        first.assert_called_once()
        record = store.load_record(0x110)
        # The clean store skips the recompute: the hooks stay cheap.
        with mock.patch.object(store, "recompute_sizes") as second:
            self.assertEqual(store.sync_extents(), 0)
        second.assert_not_called()
        self.assertEqual(store.load_record(0x110), record)

    def test_seed_rewrites_the_sizes_after_an_addition(self) -> None:
        self.write("0x100", 99)
        self.write("0x120", 4)

        with mock.patch.object(
            store, "scan_candidates", return_value=[0x100, 0x110, 0x120]
        ), mock.patch.object(store.le, "load", return_value=FakeImage()), (
            contextlib.redirect_stdout(io.StringIO())
        ):
            self.assertEqual(store.seed(False, self.original()), 0)
        self.assertEqual(store.load_record(0x100)["size"], 16)
        self.assertEqual(store.load_record(0x110)["size"], 16)
        self.assertNotIn("size", store.load_record(0x120))


class ShippedModuleTestCase(unittest.TestCase):
    """Check the shipped recipes against the DOS 8.3 output rule."""

    def test_every_shipped_module_has_an_8_3_output(self) -> None:
        modules = store.REBUILD_DIR / "modules"
        for path in sorted(modules.glob("*.json")):
            record = json.loads(path.read_text())
            run = record.get("run")
            if run is None:
                continue
            self.assertTrue(store.is_dos_83(run["output"]), path.name)
            target = run["command"].split(">", 1)[1].strip().split()[0]
            self.assertEqual(target.lower(), run["output"].lower(), path.name)


if __name__ == "__main__":
    unittest.main()
