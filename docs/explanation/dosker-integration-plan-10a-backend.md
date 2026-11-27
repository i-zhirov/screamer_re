# DOSker 10.0a Backend Implementation Plan

> Execute this plan with the `executing-plans` skill. Each task is a
> checkbox; mark it done when its changes are implemented and its
> Verify command passes.

- **Date**: 2026-11-26
- **Status**: Implemented
- **Design**: `docs/explanation/dosker-integration.md`
- **Roadmap**: `docs/explanation/dosker-integration-roadmap.md` — slice: dosker-10a-backend
- **Depends on**: Slice 1 (reliability)
- **Manual prerequisites**: The `screamer-watcom10-tools` volume and the
  extracted tree at `work/watcom10/WATCOM` are present. DOSBox-X is present for
  the `legacy` baseline. Verify with
  `python3 tools/rebuild/dosker_setup.py --check --workers 1`. The slice does
  not need the V2 worker pool. `--workers 1` checks the base V2 toolchain
  volume and no `screamer-watcom-v2-tools-1` to
  `screamer-watcom-v2-tools-7` volume.
- **Goal**: Add the `dosker` backend to `harness_dos.py` so the period Watcom
  10.0a build runs on the `freedos:1.3` base with the
  `screamer-watcom10-tools` volume and gives the same identity verdict as the
  stored V2 record and the existing DOSBox-X path, and the same behavior
  markers as the DOSBox-X path.

## Constraints

- Dosker is pinned to `0.1.5` through `dosker.PINNED_VERSION`. The base image
  is `freedos:1.3` (`dosker.DEBUG_IMAGE`). The 10.0a volume is
  `screamer-watcom10-tools`, attached read-only on `D:`.
- Do not build a 10.0a image. The 10.0a tree is 177 MiB and the FreeDOS base
  is 32 MiB, so the tree cannot fit in the image. The setup already copies the
  tree into the volume. `10a.Doskerfile` stays `FROM freedos:1.3` and remains a
  fingerprint input, not a build input.
- The 10.0a build sets `WATCOM=D:\WATCOM` and
  `PATH=D:\WATCOM\BIN;D:\WATCOM\BINB`. It compiles with the `BINB` tools and
  links with `D:\WATCOM\BIN\WLINK.EXE`.
- The build work directory is `C:\WORK`. Sources are staged as `S<index>.C`
  or `S<index>.ASM`, objects as `O<index>.OBJ`, and the map as `M.MAP`.
- The period link uses the standard run-time libraries and the module sources
  only. Do not add `nodefaultlibs`, `start=_cstart_`, or the shared harness
  sources (`chk.asm`, `stack.asm`, `cstart.c`); the legacy period path does not
  use them.
- The `dosker` path reads no `work/watcom10` and no `TOOLCHAIN_DIR`. Only the
  `legacy` path reads `TOOLCHAIN_DIR`.
- `harness_dos.py` adds `--backend dosker|legacy`, `--dosker PATH`, and
  `--data-root PATH`. The default backend stays `legacy`; this slice does not
  change it. `--module` and `--timeout` stay. The design's `dosker` default for
  `harness.py` and `run.py` is unchanged.
- `harness_dos.py` keeps its current exit codes: 0 on success, 2 for a bad
  argument, a missing record, or a build failure, and 3 for a missing DOSBox-X,
  period toolchain, Dosker binary, or 10.0a volume. A `dosker.DoskerError`
  maps to 2 and a `dosker.DoskerMissing` maps to 3. This deviates from the
  shared exit code table, where a build failure is 1; Task 5 records the
  deviation in the design.
- `harness_dos.py` writes no stored result and prints no `evidence:` line in
  this slice. The stored-result fields of FR-012 apply to the results that
  `harness.py` and `run.py` write; Task 5 states this scope in the design.
- `run.py` already accepts `--backend dosker|legacy` and passes the client
  options to `harness.py`. It is unchanged; its help output is a regression
  check.
- Keep the command line, the exit codes, the artifact names, and the result
  record shape. Exit 0 is success, 2 is a build failure or a bad argument or a
  missing record, and 3 is a missing DOSBox-X, period toolchain, Dosker binary,
  or 10.0a volume.
- Artifacts are `work/rebuild/<module exe>` and `work/rebuild/<module map>`.
- A `dosker cp` guest path is an uppercase 8.3 name. The EXE guest path is
  `module["exe"].upper()`; the map guest path is `M.MAP`.
- The 10.0a link uses the 10.0a `WSTUB.EXE` stub, not the V2 stub. RD-005
  covers the V2 stub only. The acceptance of the 10.0a EXE under the 2.01a
  extender is a hard gate in Task 3, not an inference from RD-005.
- The identity gate is the verdict and the instruction counts, not the
  test-EXE bytes. A test-EXE byte difference alone is a diagnostic, not a
  failure.
- The full-set gate accepts a record only when both the 10.0a `legacy` verdict
  and the 10.0a `dosker` verdict pass `run.identity_accepted(verdict,
  strict=False)`, and the behavior markers match the recipe. Equality of the
  two backends alone does not pass the gate.
- The full-set gate compares the `dosker` backend with the `legacy` 10.0a
  backend. The `free` gate anchors the `dosker` `free` verdict to the stored V2
  record. The full-set gate adds no committed CLI; its comparison script stays
  under `work/`.
- The tools write only under `work/`. `work/` stays disposable.

## Tasks

- [x] **Task 1: Build the period Dosker batch and response file**
    - **Implements:** FR-004, FR-017, design §Doskerfiles, design §Harness
      Command Line Additions
    - **Modify `tools/rebuild/tests/test_harness_dos.py`**
        - `test_dosker_compile_line_wcc386` — pins
          `wcc386 -bt=dos -s -zq -i=D:\WATCOM\H -fo=C:\WORK\O0.OBJ C:\WORK\S0.C`.
        - `test_dosker_compile_line_wasm_holds_no_include` — pins
          `wasm -bt=dos -zq -fo=C:\WORK\O1.OBJ C:\WORK\S1.ASM`.
        - `test_dosker_compile_line_period_flags_override` — `period_flags`
          replaces `flags`, and the include stays `-i=D:\WATCOM\H`.
        - `test_dosker_link_rsp_standard_libs` — the lines are `system dos4g`,
          `option quiet`, `option map=C:\WORK\M.MAP`,
          `name C:\WORK\free.exe`, `file C:\WORK\O0.OBJ`, and
          `file C:\WORK\O1.OBJ`.
        - `test_dosker_link_rsp_driver_holds_no_map` — a module without `map`
          has no `option map=` line and still names `C:\WORK\driver.exe`.
        - `test_dosker_build_batch_sets_the_period_environment` — the batch
          starts `@ECHO OFF`, then `SET WATCOM=D:\WATCOM`,
          `SET PATH=D:\WATCOM\BIN;D:\WATCOM\BINB`, `CD C:\WORK`, the compile
          lines, and `D:\WATCOM\BIN\WLINK.EXE @C:\WORK\LINK.RSP`; the lines
          end with CRLF.
        - `test_dosker_stage_name_is_unique` — two long module names with the
          same eight-character prefix give different stage names, and both
          stage names start with `period-`.
        - `test_dosker_container_name_is_flat_and_unique` — the name holds no
          underscore, and two long names give different names.
        - `test_dosker_volume_name_matches_setup` — the module constant equals
          `dosker_setup.TOOLCHAIN10_VOLUME`; import `dosker_setup` in the test.
    - **Modify `tools/rebuild/harness_dos.py`**
        - `import hashlib` — the stable SHA-1 suffix of the stage and container
          names.
        - `DOSKER_TOOLCHAIN10_VOLUME` — `screamer-watcom10-tools`.
        - `DOSKER_TOOLCHAIN_DRIVE` — `D:`.
        - `DOSKER_TOOLCHAIN_ROOT` — `D:\WATCOM`.
        - `DOSKER_WORK_DIR` — `C:\WORK`.
        - `DOSKER_STAGE` — `REPOSITORY_ROOT / "work/dosker/stage"`.
        - `DOSKER_WCC_FLAGS` — `("-bt=dos", "-s", "-zq", "-i=D:\\WATCOM\\H")`.
        - `DOSKER_WASM_FLAGS` — `("-bt=dos", "-zq")`.
        - `dosker_compile_line(source: dict, index: int) -> str` — build one
          compile line with the source `C:\WORK\<source_name>`, the output
          `C:\WORK\<object_name>`, and `source.get("period_flags",
          source.get("flags", []))`.
        - `dosker_link_rsp(module: dict, count: int) -> str` — the standard
          run-time response file: `system dos4g`, `option quiet`, the map line
          only when `map` is present, `name C:\WORK\<exe>`, and one
          `file C:\WORK\O<index>.OBJ` per source.
        - `dosker_build_batch(module: dict) -> str` — the CRLF batch with the
          environment and `CD C:\WORK`, one `dosker_compile_line` per source,
          and the `D:\WATCOM\BIN\WLINK.EXE @C:\WORK\LINK.RSP` link.
        - `dosker_stage_name(name: str) -> str` — `period-`, `name[:24]`, and a
          six-character stable SHA-1 suffix; the prefix keeps the period stage
          apart from the V2 stage of the same module.
        - `container_name(prefix: str, name: str, limit: int) -> str` — the
          prefix, the truncated name with underscores replaced by hyphens, and
          a six-character stable SHA-1 suffix.
    - **Verify:** `python3 -m unittest discover -s tools/rebuild/tests -p test_harness_dos.py -v`;
      `python3 -m py_compile tools/rebuild/harness_dos.py`

- [x] **Task 2: Run the period build on the Dosker base**
    - **Implements:** FR-001, FR-004, FR-017, design §Harness Command Line
      Additions, design §Error Handling And Edge Cases
    - **Modify `tools/rebuild/tests/test_harness_dos.py`**
        - Add a module-level fake `dosker` CLI `DOSKER_FAKE` and a
          `DoskerBackendTestCase` that uses `tempfile`, patches
          `REBUILD_DIR`, `WORK_DIR`, `DOSKER_STAGE`, and `TOOLCHAIN_DIR` to
          the temporary tree, and creates one module recipe. The fake logs
          `{"args": [...]}` to `FAKE_DOSKER_LOG`, answers `--version` with
          `0.1.5`, answers `volume ls` from `FAKE_VOLUMES`, accepts `run`,
          returns `FAKE_BUILD_CODE` and prints `BUILD OK` for an `exec` of
          `BUILD.BAT` when `FAKE_BUILD_CODE` is 0, prints `BUILD FAILED` for
          an `exec` of `BUILD.BAT` when `FAKE_BUILD_CODE` is nonzero, and
          writes the host file on a `cp` whose source holds `:` (a copy out).
        - `test_build_dosker_copies_the_artifacts` — `build_dosker` returns 0;
          `work/rebuild/free.exe` and `free.map` exist; the copy-out guests are
          `C:\WORK\FREE.EXE` and `C:\WORK\M.MAP`; the output holds
          `built free:`.
        - `test_build_dosker_holds_no_map_for_a_map_less_module` — the module
          recipe has `exe="driver.exe"` and no `map`; `build_dosker` returns 0;
          the copy-out guests hold `C:\WORK\DRIVER.EXE` and no
          `C:\WORK\M.MAP`; `work/rebuild/driver.map` does not exist.
        - `test_build_dosker_uses_the_period_volume_read_only` — the logged
          `run` arguments hold `screamer-watcom10-tools:D::ro`,
          `--engine qemu`, and `freedos:1.3` as the reference.
        - `test_build_dosker_ignores_the_host_toolchain` — `TOOLCHAIN_DIR` is
          a missing path and the fake build still returns 0.
        - `test_build_dosker_missing_volume` — `FAKE_VOLUMES` omits the 10.0a
          volume; `build_dosker` raises `dosker.DoskerMissing` with the volume
          name in the message.
        - `test_build_dosker_missing_binary` — `arguments.dosker` is a missing
          path; `build_dosker` raises `dosker.DoskerMissing`.
        - `test_build_dosker_failed_batch` — `FAKE_BUILD_CODE` is 1;
          `build_dosker` raises `ValueError`, and the message holds the
          captured `BUILD FAILED` line.
        - `test_dosker_backend_selects_the_dosker_path` — patch
          `store.load_module`, `build_dosker`, `shutil.which`, and
          `TOOLCHAIN_DIR`; `command_build` with `backend="dosker"` returns 0
          and `build_dosker` is called, so the legacy checks are skipped.
        - `test_legacy_backend_keeps_the_dosbox_path` — patch
          `store.load_module` and `shutil.which` to return `None`;
          `command_build` with `backend="legacy"` returns 3 and `build_dosker`
          is not called.
        - `test_dosker_backend_is_not_the_default` — patch `sys.argv` for
          `build --module free`; `parse_arguments()` gives
          `backend="legacy"`, `dosker="dosker"`, and
          `data_root=REPOSITORY_ROOT / "work/dosker/root"`.
        - `test_missing_environment_returns_three` — patch `sys.argv` for
          `build --module free`, `store.load_module`, and `build_dosker` to
          raise `dosker.DoskerMissing`; `main()` returns 3.
        - `test_dosker_failure_returns_two` — the same with
          `dosker.DoskerError`; `main()` returns 2.
        - `test_build_failure_returns_two` — the same with `ValueError`;
          `main()` returns 2.
    - **Modify `tools/rebuild/harness_dos.py`**
        - `import dosker` — the client and its exceptions.
        - `build_dosker(module: dict, arguments: argparse.Namespace) -> int` —
          create `dosker.DoskerClient(arguments.dosker, arguments.data_root,
          WORK_DIR)`, call `check_version`, and raise `DoskerMissing` with the
          volume name when `DOSKER_TOOLCHAIN10_VOLUME` is absent. Stage the
          sources, `BUILD.BAT`, and `LINK.RSP` under
          `DOSKER_STAGE / dosker_stage_name(name)`. Set
          `container = container_name("screamer-10a-build", name, 24)` and use
          that name for both the `start` and the `remove` call. Start
          `dosker.DEBUG_IMAGE` with `Volume(DOSKER_TOOLCHAIN10_VOLUME,
          "D:", read_only=True)` and `engine="qemu"`, run `MD C:\WORK`, copy
          the staged files into `C:\WORK`, run `C:\WORK\BUILD.BAT` with
          `workdir="C:\WORK"` and `timeout=arguments.timeout`, and copy the EXE
          out to the record name and the map out only when `map` is present.
          Print the guest output and raise `ValueError` with the captured guest
          output in the message on a nonzero batch exit, so
          `test_build_dosker_failed_batch` can assert the `BUILD FAILED` line.
          Remove the container in a `finally` block. Print the same
          `built <name>: ...` line as the legacy path and return 0.
        - `command_build(name: str, arguments: argparse.Namespace) -> int` —
          load the module, then branch on `arguments.backend` before the
          legacy `DOSBOX` and `TOOLCHAIN_DIR` checks. The legacy branch keeps
          its current behavior and uses `arguments.timeout`.
        - `parse_arguments()` — add `--backend` (`choices=("legacy",
          "dosker")`, default `legacy`), `--dosker` (default `dosker`), and
          `--data-root` (type `Path`, default
          `REPOSITORY_ROOT / "work/dosker/root"`) to the `build` subparser.
        - `main()` — call `command_build(arguments.module, arguments)`; catch
          `dosker.DoskerMissing` and return 3, `dosker.DoskerError` and return
          2, and `ValueError` and return 2.
        - The module docstring and the Usage block — add
          `--backend dosker|legacy`, `--dosker`, and `--data-root`, and state
          the exit code 2 for a build failure and 3 for a missing DOSBox-X, a
          missing period toolchain, a missing Dosker, or a missing 10.0a
          volume.
    - **Verify:** `python3 -m unittest discover -s tools/rebuild/tests -p test_harness_dos.py -v`;
      `python3 -m py_compile tools/rebuild/harness_dos.py`;
      `python3 tools/rebuild/harness_dos.py build --help`;
      `python3 tools/rebuild/run.py run --help`

- [x] **Task 3: Prove the free identity verdict and behavior**
    - **Implements:** SC-001, SC-002, FR-004, FR-010
    - **Create `work/dosker/free-gate/`** — the saved legacy and Dosker
      baseline artifacts; generated output under `work/`, not committed.
    - **Verify** (the manual prerequisites are present):
        1. `python3 tools/rebuild/dosker_setup.py --check --workers 1` exits 0
           and prints `check: volume screamer-watcom10-tools: present`,
           `check: toolchain 10.0a: present`,
           `check: run image screamer-run:1: present`, and
           `check: DOS/4G 2.01a extender: present`. The `--workers 1` value
           checks the base V2 toolchain volume and no V2 pool volume.
        2. `mkdir -p work/dosker/free-gate`;
           `python3 tools/rebuild/harness_dos.py build --module free --backend legacy`
           exits 0; then
           `cp work/rebuild/free.exe work/dosker/free-gate/free.exe` and
           `cp work/rebuild/free.map work/dosker/free-gate/free.map`.
        3. `python3 tools/rebuild/diff_module.py --original
           "$HOME/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE"
           --original-address 0x300ec --rebuilt work/rebuild/free.exe
           --rebuilt-map work/rebuild/free.map --rebuilt-symbol free_` reports
           3 of 3 instructions.
        4. `python3 tools/rebuild/harness_dos.py build --module free --backend dosker`
           exits 0.
        5. The same `diff_module.py` command against the new
           `work/rebuild/free.exe` and `free.map` reports the same verdict and
           the same instruction count as step 3.
        6. The same command against `work/dosker/free-gate/free.exe` and
           `free.map` reports the same verdict as step 3; the saved legacy
           artifact matches its own build.
        7. Read `tools/rebuild/functions/0x300ec.json` and confirm the stored
           V2 identity detail matches the dosker verdict and the 3 of 3
           instruction count; this is the V2 baseline that the `free` gate
           anchors.
        8. **Hard gate**:
           `python3 tools/rebuild/harness.py run --module free --backend dosker`
           reports `4 markers found` and exits 0. This runs the 10.0a EXE
           under the 2.01a extender. The 10.0a stub is not the V2 stub, so
           RD-005 does not cover it. If the run fails, for example with
           `DOS/4GW fatal error (1012)`, stop this task. Record the command,
           the exit code, and the output in the execution report and in an
           open finding under `docs/explanation/findings.md`, and do not start
           Task 4.
        9. Save the Dosker build: `mkdir -p work/dosker/free-gate/dosker`;
           `cp work/rebuild/free.exe work/dosker/free-gate/dosker/free.exe`;
           `cp work/rebuild/free.map work/dosker/free-gate/dosker/free.map`.
        10. Restore the legacy build before the legacy behavior run:
            `cp work/dosker/free-gate/free.exe work/rebuild/free.exe`;
            `cp work/dosker/free-gate/free.map work/rebuild/free.map`. The
            `harness.py run` command reads `work/rebuild/free.exe`, so it must
            see the legacy EXE, not the Dosker EXE.
        11. `python3 tools/rebuild/harness.py run --module free --backend legacy`
            reports `4 markers found` and exits 0 for the restored legacy EXE.
        12. Record the SHA-256 of `work/dosker/free-gate/free.exe`, the legacy
            build, and `work/dosker/free-gate/dosker/free.exe`, the Dosker
            build, with
            `shasum -a 256 work/dosker/free-gate/free.exe work/dosker/free-gate/dosker/free.exe`.
            A difference is a
            diagnostic, not a failure, because the gate is the verdict and the
            markers.

- [x] **Task 4: Compare the full buildable module set**
    - **Implements:** SC-001, SC-002, FR-004
    - **Create `work/dosker/period_migration.py`** — a temporary comparison
      driver under `work/`, not committed. It holds the compiler fixed at
      10.0a and compares the Dosker host with the DOSBox-X host; the stored V2
      record stays the baseline, and the `free` gate in Task 3 anchors the
      `dosker` `free` verdict to it. It must:
        - select every module record with a `map` for the identity set and
          every module record with a `run` recipe for the behavior set,
          including `driver`;
        - filter the identity records of a selected module by the `identity`
          check or a present `symbol`:
          `"identity" in record.get("checks", []) or record.get("symbol")`.
          Pass `--count` to `diff_module.py` only when the record holds
          `count`; 134 identity records hold no `count`;
        - build each selected module with `--backend legacy` and with
          `--backend dosker`, saving each build's EXE and map under
          `work/dosker/period/<module>/legacy/` and
          `work/dosker/period/<module>/dosker/`;
        - count a `baseline_build_failure` when the `legacy` 10.0a build fails
          for a selected module, whatever the `dosker` build does; a module
          that neither backend builds is a baseline failure, not an accepted
          skip;
        - count a build difference when one backend builds a module and the
          other does not, unless the missing build is the `legacy` baseline
          already counted as a `baseline_build_failure`;
        - for each filtered identity record, run `diff_module.py` against the
          original executable with the record address, symbol, and, when
          present, count, for both builds; reuse `run.diff_verdict` and
          `run.parse_identity`. Accept a verdict only when
          `run.identity_accepted(verdict, strict=False)` is true for both the
          `legacy` verdict and the `dosker` verdict. The module-to-module
          comparison alone does not pass a record;
        - count a verdict difference when either build's verdict is not
          accepted, or when the two accepted verdicts differ;
        - for each behavior module and each backend, skip the copy-back and
          the behavior run when that backend's build failed; record the
          behavior as `skipped-build-failed` and report it in the summary; a
          failed `legacy` build is also counted in `baseline_build_failures`.
          When the build succeeded, copy
          `work/dosker/period/<module>/<backend>/<module exe>` to
          `work/rebuild/<module exe>`, run
          `harness.py run --module <module> --backend <backend>`, and compare
          the marker result to the recipe. A marker difference is a nonzero
          run, a marker count below `len(recipe["expect"])`, or a different
          marker result between the two backends;
        - write `work/dosker/period_migration.json` with one row per module
          (`legacy_build`, `dosker_build`, `artifacts_identical`, `records`,
          `behavior`) and a summary (`modules`, `built_both`,
          `baseline_build_failures`, `build_differences`,
          `verdict_differences`, `marker_differences`, `behavior_skipped`,
          `byte_count_diagnostics`);
        - report the `baseline_build_failures` count and the failed module names
          in the summary;
        - print the summary and exit 0 only when `build_differences`,
          `verdict_differences`, `marker_differences`, and
          `baseline_build_failures` are all 0. A
          differing test-EXE digest or a differing byte count with both
          verdicts accepted and matching markers is a diagnostic and does not
          fail the run;
        - write no record and leave `tools/rebuild/` unchanged.
    - **Verify:** `python3 -m py_compile work/dosker/period_migration.py`;
      `python3 work/dosker/period_migration.py`; inspect
      `work/dosker/period_migration.json` for the four zero counts
      (`baseline_build_failures`, `build_differences`,
      `verdict_differences`, `marker_differences`), the `behavior_skipped`
      list, and the byte-count diagnostics list. This run is long and is a
      one-time gate, not CI.

- [x] **Task 5: Record the design, tooling, and finding**
    - **Implements:** FR-001, FR-012, FR-017, design §Harness Command Line
      Additions, design §Doskerfiles
    - **Modify `docs/explanation/dosker-integration.md`**
        - Harness Command Line Additions — keep the two existing
          `harness_dos.py` rows (`--module NAME`, `--timeout SECONDS`) and add
          three rows: `--backend dosker|legacy` (default `legacy`),
          `--dosker PATH` (default `dosker`), and `--data-root PATH` (default
          `work/dosker/root`). Do not remove the `--module` and `--timeout`
          rows. Delete the sentence that calls the options a Slice 2 decision.
          State that the `dosker` value uses the `freedos:1.3` base and the
          `screamer-watcom10-tools` volume on `D:`, sets `WATCOM=D:\WATCOM`,
          links with `D:\WATCOM\BIN\WLINK.EXE`, and reads no `work/watcom10`.
        - Exit codes — add a paragraph after the exit code table: the period
          harness keeps 0 on success, 2 for a build failure or a bad argument
          or a missing record, and 3 when the environment is absent (DOSBox-X,
          period toolchain, Dosker binary, or the 10.0a volume). It maps
          `DoskerError` to 2 and `DoskerMissing` to 3. This deviates from the
          `harness.py` and `run.py` table, where a build failure is 1.
          `harness_dos.py` does not use exit 1.
        - Functional Requirements — FR-001: state the two exit-code maps
          separately. `harness.py` keeps (0, 1, 2, 3). `harness_dos.py` keeps
          0 success, 2 for a build failure or a bad argument or a missing
          record, and 3 for an absent environment; it does not use 1, so its
          build-failure code 2 deviates from the `harness.py` and `run.py`
          code 1. Keep the command line, the artifact names, and the result
          records in the same requirement.
        - Error Handling And Edge Cases — add a note under the table: every row
          with exit 1 is a `harness.py` or client code. `harness_dos.py`
          returns 2 for those conditions because it maps `DoskerError` and a
          failed batch to 2, and returns 3 for an absent environment. It has
          no run path and no row that returns 1.
        - Functional Requirements — FR-012: state that the stored-result
          fields cover the results that `harness.py` and `run.py` write.
          `harness_dos.py` writes no stored result and prints no `evidence:`
          line in this slice.
        - Functional Requirements — FR-017: state that `harness.py` and
          `run.py` default to `dosker`, and `harness_dos.py` defaults to
          `legacy` for this rollout. Remove the sentence that gives one
          default for all three tools.
        - Doskerfiles — state that the period build uses the `freedos:1.3`
          base and the `screamer-watcom10-tools` volume; `10a.Doskerfile`
          pins the base and is a fingerprint input, not a build input.
    - **Modify `docs/explanation/dosker-integration-roadmap.md`**
        - Slice 2 — replace `a 10.0a Doskerfile image and the
          screamer-watcom10-tools volume` with `the freedos:1.3 base plus the
          screamer-watcom10-tools volume`, so the sentence reads: "The
          `dosker` value builds on the `freedos:1.3` base plus the
          `screamer-watcom10-tools` volume."
        - The slice `Status` is `Planned` and the `Plan:` line is set by the
          approval step. Do not change either one.
    - **Modify `docs/reference/tooling.md`**
        - The period toolchain section — replace the stale
          `python3 tools/rebuild/harness_dos.py build --module free [--toolchain PATH]`
          line with
          `python3 tools/rebuild/harness_dos.py build --module free --backend legacy`
          and
          `python3 tools/rebuild/harness_dos.py build --module free --backend dosker`.
          The tool takes no `--toolchain` option. Add the
          `screamer-watcom10-tools` volume, the `D:\WATCOM` and `PATH` values,
          the `C:\WORK` staging, the `D:\WATCOM\BIN\WLINK.EXE` link, the
          uppercase 8.3 copy-out, and the exit codes. State that the dosker
          path does not read `work/watcom10`.
        - The Dosker build backend section — add the period build to the
          volume and base description and to the command block.
    - **Modify `AGENTS.md`**
        - Project Structure — the `harness_dos.py` comment names the Dosker
          backend as well as DOSBox-X.
        - Build And Test Commands — add
          `python3 tools/rebuild/harness_dos.py build --module free --backend legacy`
          and `python3 tools/rebuild/harness_dos.py build --module free --backend dosker`.
        - Testing — state that the period harness has a `legacy` default and a
          `dosker` value, the `dosker` value uses the
          `screamer-watcom10-tools` volume, and the gate compares the identity
          verdict and the behavior markers, not the test-EXE bytes.
    - **Modify `docs/explanation/findings.md`**
        - Add the section `## The period toolchain builds on the Dosker base`.
        - Observation: the `dosker` backend starts `freedos:1.3` with
          `screamer-watcom10-tools` read-only on `D:`, sets `WATCOM` and
          `PATH`, builds in `C:\WORK`, and does not read `work/watcom10`.
        - Observation: the period `free` build gives the same identity verdict
          as the DOSBox-X path and the four markers through the existing run
          path; the test-EXE digest difference, if any, is a diagnostic. State
          that the 10.0a stub ran under the 2.01a extender in the hard gate;
          the result is observed, not inferred from the V2-stub evidence.
        - Observation: the full-set summary holds the `baseline_build_failures`
          count and the failed module names, the build, verdict, and marker
          differences, the `behavior_skipped` list, and the byte-count
          diagnostics.
        - Correct the stale claim under `## The DOS V2 matches the Linux V2,
          not the 10.0a` that `harness_dos.py` takes `--toolchain`: state that
          the tool takes no `--toolchain` option, the `legacy` path reads
          `TOOLCHAIN_DIR`, and the `dosker` path reads the
          `screamer-watcom10-tools` volume. Keep the old command under a
          `Historical evidence:` label.
        - Evidence: the `dosker_setup.py --check --workers 1` command, the
          `harness_dos.py build --module free --backend legacy` command, the
          `harness_dos.py build --module free --backend dosker` command, the
          `diff_module.py` commands, the
          `harness.py run --module free --backend dosker` command, the
          `harness.py run --module free --backend legacy` command, the
          `shasum -a 256 work/dosker/free-gate/free.exe work/dosker/free-gate/dosker/free.exe`
          command, the `work/dosker/period_migration.py` command, and the
          `work/dosker/period_migration.json` path.
        - Decision: accept the `dosker` backend for the period build; keep
          `legacy` as the default for one milestone.
    - **Verify:** `python3 tools/rebuild/docs.py check`;
      `rg -n "harness_dos.py build --module free --backend dosker" docs/reference/tooling.md AGENTS.md`;
      `rg -n "harness_dos.py build --module free --backend legacy" docs/reference/tooling.md AGENTS.md`;
      `rg -n "screamer-watcom10-tools" docs/explanation/dosker-integration.md docs/reference/tooling.md AGENTS.md`;
      `rg -n "base plus the" docs/explanation/dosker-integration-roadmap.md`;
      `rg -n "10.0a Doskerfile image" docs/explanation/dosker-integration-roadmap.md` prints no line;
      `rg -n "The period toolchain builds on the Dosker base" docs/explanation/findings.md`;
      `rg -n "baseline_build_failures" docs/explanation/findings.md`;
      `rg -n "takes no .--toolchain" docs/explanation/findings.md`;
      `rg -n "shasum -a 256 work/dosker/free-gate/free.exe" docs/explanation/findings.md`;
      `rg -n "\[--toolchain PATH\]" docs/reference/tooling.md` prints no line;
      `python3 tools/rebuild/harness_dos.py build --help`;
      `python3 tools/rebuild/dosker_setup.py --check --workers 1`

## Deviations

The execution found five defects in this plan. The owner approved each change
in the execution session. The evidence is in
`docs/explanation/findings.md`, "The period toolchain builds on the Dosker
base".

- **Ruling 1: the period FPU level.** The 10.0a `wasm` rejected the FPU opcodes
  (`fnstcw`, `fldcw`, `frndint`) in 70 modules with `E003: Invalid instruction
  with current CPU setting`, because the asm sources declare `.386` and the
  period flags were `-bt=dos -zq`. `-fp3` assembles the same sources on both
  hosts. `WASM_FLAGS` and `DOSKER_WASM_FLAGS` now hold `-fp3`, and the two
  pinned compile-line tests expect it. The reason: the period assembler needs
  the FPU level, and the V2 assembler default masked the omission.
- **Ruling 2: the stale legacy artifact.** The legacy period build could accept
  a stale `work/rebuild/<exe>` and report success after a failed build. The
  harness now removes the stale EXE, map, and `M.MAP` before a legacy build,
  with `remove_stale_artifacts` and a test. The reason: a failed build must not
  pass on an old artifact.
- **Ruling 3: the verdict gate.** The gate is host-vs-host. A record that both
  10.0a hosts reject with the same verdict is a host match. A record whose
  stored V2 identity passes must pass on both hosts. The reason: 220 of the 253
  identity records are `rebuilt` and are not expected to match the original; the
  literal rule would count them as differences.
- **Ruling 4: the build and marker gate.** A module that neither host builds,
  or whose behavior recipe fails identically on both hosts, is a reported
  baseline fact, not a difference. The gate fails only on a host disagreement.
  The reason: 12 modules do not build on either 10.0a host, because the 10.0a C
  compiler and assembler are stricter than V2, and 8 behavior modules fail
  identically on both hosts.
- **Ruling 5: the x87 residuals.** The owner accepts the two engine-level x87
  bit-exactness differences (`frame_timer` and `object_collision`) as
  documented residuals. The reason: QEMU and DOSBox-X produce different
  last-bit x87 results for the exact-pattern FPU tests. The extender swap does
  not change the result, and the period harness cannot select a QEMU FPU model.

The amended result is `build_differences` 0, `verdict_differences` 0,
`baseline_build_failures` 12, `baseline_behavior_failures` 8, and
`marker_differences` 2. The two marker differences are `frame_timer` and
`object_collision`; they are engine-level x87 bit-exactness residuals. The
extender swap does not change either result. Task 4 is complete with these two
residuals recorded.

The comparison driver and the host-parity re-summary are
`work/dosker/period_migration.py` and `work/dosker/host_parity_summary.py`.
They are generated output under `work/` and are not committed.

