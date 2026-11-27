# DOSker Per-Record Container Model Implementation Plan

> Execute this plan with the `executing-plans` skill. Each task is a
> checkbox; mark it done when its changes are implemented and its
> Verify command passes.

- **Date**: 2026-11-27
- **Status**: Implemented
- **Design**: `docs/explanation/dosker-integration.md`
- **Roadmap**: `docs/explanation/dosker-integration-roadmap.md` — slice: `sessions`
- **Depends on**: Slice 1 (reliability)
- **Manual prerequisites**: None
- **Goal**: Record the container model in the design and prove that each build and each behavior check starts its own container, removes it, returns its worker volume, and releases its module lock.

## Constraints

- Dosker is pinned to `0.1.5`. The base image is `freedos:1.3`. The V2 volume is `screamer-watcom-v2-tools`. The run image is `screamer-run:1`.
- One harness subprocess per build and per behavior check. Each call starts one container and removes it in a `finally` block. `run.py` starts no container. The identity check starts none. No container serves a second record.
- A behavior run uses one fresh container for each behavior check (RD-003).
- A parallel record run uses one read-only V2 toolchain volume per worker, because Dosker attaches a named volume to one container. `dosker_setup.py --workers N` creates the pool; `run.py --jobs N --toolchain-volumes ...` assigns one volume per worker; the build mounts its volume read-only on `D:`.
- A worker holds a per-module lock because two records of one module share the module EXE, the map, and the behavior output. The parent owns the record writes and the log; the worker does not print.
- Container names: `screamer-build-<name[:24]>-<sha1[:6]>` and `screamer-run-<name[:20]>-<sha1[:6]>`, where `<sha1[:6]>` is a six-character SHA-1 of the full module name, and underscores become hyphens.
- Tools write only under `work/`. No hidden configuration. No new Python dependency. The tools import the standard library and `ctypes` only.
- The image build may reuse one container for the full module set; the record run does not.

## Tasks

- [x] **Task 1: Amend the design and record the decision**
    - **Implements:** FR-008, NFR-002, design §Requirements, §Data Flow, §Component Interfaces, §Resolved Decisions, §Risks, §Testing Strategy, §Open Questions
    - **Modify `docs/explanation/dosker-integration.md`**. Keep the design `Status` as `Approved`.
        - **FR-008** — replace the whole clause with:
          ```text
          - **FR-008**: `run.py` MUST start one harness subprocess per build
            and per behavior check. Each call starts one container and removes
            it in a `finally` block. `run.py` starts no container. The identity
            check starts none. No container serves a second record. A 25-module
            behavior session produced 24 false failures (RD-003), so a long
            behavior session is not permitted. A parallel record run MUST use
            one read-only V2 toolchain volume per worker. `dosker_setup.py
            --workers N` creates the pool, and `run.py --jobs N
            --toolchain-volumes ...` assigns one volume per worker. A worker
            MUST hold a per-module lock, because two records of one module
            share the module EXE, the map, and the behavior output. The
            reliability slice validated this model in a parallel run
            after the holder retry (RD-006). The image build MAY reuse one
            container for the full module set. The record run MUST NOT.
          ```
        - **NFR-002** — replace the whole clause with:
          ```text
          - **NFR-002**: `run.py` MUST start one harness subprocess per build
            and per behavior check. Each call starts one container and removes
            it in a `finally` block, so a record run leaves no running
            container. `run.py` starts no container. The identity check starts
            none. No container serves a second record. A 25-module behavior
            session produced 24 false failures (RD-003), so the behavior run
            MUST use a fresh container for each behavior check. A parallel
            record run MUST use one read-only V2 toolchain volume per worker, because
            Dosker attaches a named volume to one container (RD-004). A worker
            MUST hold a per-module lock, because two records of one module
            share the module EXE, the map, and the behavior output. The
            reliability slice validated this model in a parallel run
            after the holder retry (RD-006). The image build MAY reuse one container
            for the full module set. The DOSBox-X behavior run MUST enable long
            file names, because the test harnesses use them.
          ```
        - **Full Record Run acceptance scenario 1** — replace the whole scenario with:
          ```text
          1. **Given** the images are ready, **When** the maintainer runs
             `run.py run --all --skip-unchanged --backend dosker`, **Then**
             the verdicts match the stored results, each build and behavior
             check starts its own container, no container serves a second
             record, and the run leaves no running container.
          ```
        - **Data Flow step 7** — replace the whole step with:
          ```text
          7. For the behavior run, `run.py` starts one harness subprocess per
             behavior check. The harness starts one container for the module,
             stages the EXE and `DOS4GW.EXE` beside it, sets the work
             directory, runs the recipe command, and copies the output to
             `work/rebuild/<output>`. The harness removes the container in a
             `finally` block, so the record run leaves no running container.
             No container serves a second record. The identity check and
             `run.py` start no container.
          ```
        - **Component Interfaces, `tools/rebuild/dosker.py`** — replace the `Session` bullet with:
          ```text
          - The client holds no `Session` wrapper. Each harness call starts
            and removes its own container through `DoskerClient`. `run.py`
            starts no container, and the identity check starts none. No
            container serves a second record (RD-006), so a long-lived
            session object adds no value.
          ```
        - **Risks table** — replace the mitigation of the row that starts `| QEMU TCG boot time slows the record run.` with:
          ```text
          Run records in parallel, with one container per build and behavior check. The behavior run boots once per container, as the Docker baseline does. Measure. Use a snapshot later.
          ```
        - **Testing Strategy, `Behavior run` bullet** — replace the bullet with:
          ```text
          - **Behavior run**: Use one fresh container for each behavior
            check, the DOS/4G 2.01a extender beside the EXE, and long file
            names where the DOS supports them. Do not reuse a container for
            a second check.
          ```
        - **Testing Strategy, unit-test bullet** — change the final item
          `and the link plan parse` of the bullet that starts
          `Test the version check` to `the link plan parse, and the container
          removal on success, on a failed exec, and on a failed start`, so the
          sentence names the removal cases.
        - **Resolved Decisions** — add a new `RD-006` after `RD-005`:
          ```text
          #### RD-006: The per-record container model

          - **Question**: does `run.py` own long sessions, or does each build
            and behavior check own one container?
          - **Evidence**: the reliability slice validated the current model. A
            parallel record run starts one harness subprocess per build and per
            behavior check, and each call uses one container, one read-only V2
            toolchain volume per worker, and a per-module lock. Its post-retry
            8-worker pass reported no holder failure, and its 221 failures match
            the 4-worker run (findings, "The Dosker result evidence and the holder
            retry", and "The parallel run does not change the identity
            failures").
          - **Evidence**: the code already implements the model. `run.py` runs
            `_run_entry` per record, takes a volume from `VOLUME_POOL`, and
            holds `_module_lock`; it starts no container and never calls
            `DoskerClient`. `harness.py` starts one container in `build_dosker`
            and in `run_dosker`, and removes it in a `finally` block. The
            identity check starts no container.
          - **Evidence**: a 25-module behavior session produced 24 false
            failures in the file tests. One container per module produced 0
            differences (RD-003). A long behavior session is therefore not
            safe.
          - **Decision**: use the per-check container model. `run.py` starts
            one harness subprocess per build and per behavior check. Each call
            starts one container and removes it in a `finally` block. `run.py`
            starts no container. The identity check starts none. No container
            serves a second record. The build mounts its toolchain volume
            read-only on `D:`. A worker holds a per-module lock, because two
            records of one module share the module EXE, the map, and the
            behavior output. The image build may reuse one container for the
            full module set. The record run does not.
          - **Rejected**: `run.py` owns a build session of at most 25 modules
            and one behavior session per module. The reliability slice already
            validated the per-check model, and the code implements it. That
            model also rebuilds a working parallel path and adds a batch-build
            step that the Data Flow does not describe. RD-003 already fixes the
            behavior run at one container per module, so it supplies no reason
            for a batch build.
          - **Finding**: `docs/explanation/findings.md`, "The per-record
            container model".
          ```
        - **Open Questions** — change the sentence
          `The former blocking questions are resolved in RD-001 to RD-005.`
          to
          `The former blocking questions are resolved in RD-001 to RD-006.`
    - **Modify `docs/reference/tooling.md`** — replace the paragraph that starts `` `run.py --jobs N` runs N records in parallel. `` with:
      ```text
      `run.py --jobs N` runs N records in parallel.  `run.py` starts one
      harness subprocess per build and per behavior check.  Each call starts
      its own container and removes it in a `finally` block, and no container
      serves a second record.  The identity check starts no container.  Each
      worker uses its own V2 toolchain volume, because Dosker attaches a named
      volume to one container.  The build mounts the volume read-only.
      `--toolchain-volumes` names one volume per worker, and
      `dosker_setup.py --workers N` creates the pool.  The parent owns the
      result writes and the log, a worker holds a per-module lock, and
      `--show` needs `--jobs 1`.
      ```
    - **Modify `docs/explanation/findings.md`** — append one section:
      ```text
      ## The per-record container model

      - Observation: in a parallel run, `run.py` runs one record per worker
        entry.  `run.py` starts one `harness.py` process per build and per
        behavior check.  The harness starts one container and removes it in a
        `finally` block.  `run.py` starts no container, the identity check
        starts none, and no container serves a second record.  A parallel
        entry takes one V2 toolchain volume from `VOLUME_POOL` and returns it
        in a `finally` block.  The build mounts that volume read-only.  The
        entry holds a per-module lock for the whole record.
      - Observation: a 25-module behavior session produced 24 false failures,
        and one container per module produced 0 differences (RD-003).
      - Inference: the per-check container model is the behavior that the
        reliability slice validated.  It needs no session object and no
        batch-build path.
      - Evidence: `python3 tools/rebuild/run.py run --all --backend dosker
        --jobs 4 --toolchain-volumes
        "screamer-watcom-v2-tools,screamer-watcom-v2-tools-1,screamer-watcom-v2-tools-2,screamer-watcom-v2-tools-3"`;
        the source of `_run_entry`, `_module_lock`, `build_dosker`, and
        `run_dosker`.
      - Decision: keep the per-check container model.  Record it in RD-006.
      ```
    - **`AGENTS.md` needs no change.** Its bullet that starts `A parallel verification run uses one V2 toolchain volume per worker` already names the volume pool, the read-only mount, and the per-module lock. The `rg` check only confirms this bullet.
    - **Verify:** `rg -n -e "one harness subprocess per build" -e "per-module lock" -e "read-only V2 toolchain volume" -e "RD-006" -e "container removal on success, on a failed" -e "run.py starts no container" -e "the identity check starts none" -e "no container serves a second record" docs/explanation/dosker-integration.md && rg -n -e "own container" -e "per-module lock" docs/reference/tooling.md && rg -n -e "per-record container model" -e "per-module lock" docs/explanation/findings.md && rg -n "one V2 toolchain volume per worker" AGENTS.md && python3 tools/rebuild/docs.py check`

- [x] **Task 2: Prove the harness removes each container**
    - **Implements:** FR-008, NFR-002, design §Component Interfaces, §Data Flow
    - **Modify `tools/rebuild/tests/test_harness.py`**
        - Add `import dosker` next to `import harness`, so the failed-start tests can assert `dosker.DoskerError`.
        - `DOSKER_RUN_FAKE` — add a `run` branch for `args[0] == "run"`. It counts attempts in `FAKE_RUN_STATE`, fails the first `FAKE_RUN_FAILS` attempts with `FAKE_RUN_MESSAGE` on stderr, and exits `0` otherwise. Replace the two `exec` conditions with one `exec` branch. The fake prints the four markers only when `args[-1].lower() == "free.exe"`, prints `BUILD OK` only when `args[-1].upper().endswith("BUILD.BAT")`, and then exits with `FAKE_EXEC_CODE` (default `0`). This preserves `test_run_prints_evidence` (`text_digest("NULL\nDONE\nFREE\nAFTR\n")`) and `test_build_dosker_prints_evidence` (`text_digest("BUILD OK\n")`). The default behavior of every existing test stays the same.
        - `DoskerBuildTestCase` and `DoskerRunTestCase` — add `assert_container_removed(self, name: str) -> None`. It asserts that the call log holds `["stop", name]` and `["rm", name]`.
        - `DoskerBuildTestCase.tearDown` and `DoskerRunTestCase.tearDown` — remove `FAKE_EXEC_CODE`, `FAKE_RUN_FAILS`, `FAKE_RUN_STATE`, and `FAKE_RUN_MESSAGE` from the environment.
        - `DoskerBuildTestCase.test_build_removes_the_container` — a successful `build_dosker` call logs `stop` and `rm` for `harness.container_name("screamer-build", "free", 24)`.
        - `DoskerBuildTestCase.test_build_removes_the_container_after_a_failed_exec` — `FAKE_EXEC_CODE` is `7`. `build_dosker` returns `1` and logs `stop` and `rm` for the build container name.
        - `DoskerBuildTestCase.test_build_removes_the_container_after_a_failed_start` — `FAKE_RUN_FAILS` is `1`, `FAKE_RUN_STATE` is a temporary path, and `FAKE_RUN_MESSAGE` is `permission denied`. `build_dosker` raises `dosker.DoskerError` and logs `stop` and `rm` for the build container name.
        - `DoskerRunTestCase.test_run_removes_the_container` — a successful `run_dosker` call logs `stop` and `rm` for `harness.container_name("screamer-run", "free", 20)`.
        - `DoskerRunTestCase.test_run_removes_the_container_after_a_failed_exec` — `FAKE_EXEC_CODE` is `124`, so the result times out. `run_dosker` returns `1` and logs `stop` and `rm` for the run container name.
        - `DoskerRunTestCase.test_run_removes_the_container_after_a_failed_start` — `FAKE_RUN_FAILS` is `1`, `FAKE_RUN_STATE` is a temporary path, and `FAKE_RUN_MESSAGE` is `permission denied`. `run_dosker` raises `dosker.DoskerError` and logs `stop` and `rm` for the run container name.
    - **Modify `tools/rebuild/harness.py`** — no change is expected, because `build_dosker` and `run_dosker` already call `client.remove(container)` in a `finally` block. If one cleanup test fails, add the missing `client.remove(container)` to the `finally` block of the failing function only.
    - **Verify:** `python3 -m unittest discover -s tools/rebuild/tests -p test_harness.py`

- [x] **Task 3: Prove the worker returns the volume and releases the module lock**
    - **Implements:** FR-008, NFR-002, design §Resolved Decisions RD-006
    - **Modify `tools/rebuild/tests/test_run.py`**
        - `RunTestCase.tearDown` — drain `run.VOLUME_POOL` with `get_nowait` until it is empty, next to the existing `MODULE_LOCKS` clear. A failed assertion must not leak a volume into the next test.
        - `test_failed_entry_returns_the_volume` — put `v0` in `run.VOLUME_POOL`. Build a record with `module` `free` and check `build`. Patch `run._run_record` to raise `RuntimeError("boom")`. Call `run._run_entry`. Assert the verdict is `FAIL`, the write flag is `False`, the volume `v0` is back in the pool, and `run.MODULE_LOCKS["free"]` is unlocked.
        - `test_entry_holds_the_module_lock_during_the_record` — patch `run._run_record` to append `run.MODULE_LOCKS["free"].locked()` to a list and return `({}, "PASS", "ok", False)`. Call `run._run_entry`. Assert the list is `[True]` and `run.MODULE_LOCKS["free"]` is unlocked after the call.
    - **Modify `tools/rebuild/run.py`** — no change is expected, because `_run_entry` already returns the volume and releases the lock in `finally` blocks. If one test fails, fix the failing `finally` block only.
    - **Verify:** `python3 -m unittest discover -s tools/rebuild/tests -p test_run.py`

- [x] **Task 4: Record the no-running-container proof**
    - **Implements:** FR-008, NFR-002
    - **Modify `docs/explanation/findings.md`** — append one section:
      ```text
      ## A record run leaves no running container

      - Observation: `run.py` starts one harness subprocess per build and
        per behavior check.  `harness.py` starts one container for a build
        and one for a behavior check.  `run.py` starts no container, the
        identity check starts none, and no container serves a second record.
        `build_dosker` and `run_dosker` call `DoskerClient.remove` in a
        `finally` block.  `remove` calls `stop` and then `rm`.  `rm` deletes
        the container.
      - Observation: the cleanup holds on success, on a failed `exec`, and on
        a failed `start`.  The tests `test_build_removes_the_container`,
        `test_build_removes_the_container_after_a_failed_exec`,
        `test_build_removes_the_container_after_a_failed_start`,
        `test_run_removes_the_container`,
        `test_run_removes_the_container_after_a_failed_exec`, and
        `test_run_removes_the_container_after_a_failed_start` assert
        `stop <name>` and `rm <name>` for the started container name.
      - Inference: a record run starts one harness process per build and per
        behavior check.  Every container that a harness process starts is
        removed before the process exits.  The record run therefore leaves no
        running container.
      - Evidence: `python3 -m unittest discover -s tools/rebuild/tests -p
        test_harness.py -k removes_the_container`.
      - Decision: use the unit-level proof.  Do not add a live-only check and
        do not add a `DoskerClient.containers` method.
      ```
    - **Verify:** `python3 -m unittest discover -s tools/rebuild/tests -p test_harness.py -k removes_the_container && rg -n -e "leaves no running container" -e "DoskerClient.remove" -e "stop <name>" -e "per build and per behavior check" docs/explanation/findings.md`

- [x] **Task 5: Run the integrated verification**
    - **Implements:** FR-008, NFR-002
    - **Run** the final verification after Tasks 1 to 4:
        - `python3 -m py_compile tools/rebuild/harness.py tools/rebuild/run.py tools/rebuild/tests/test_harness.py tools/rebuild/tests/test_run.py`
        - `python3 -m unittest discover -s tools/rebuild/tests`
        - `python3 tools/rebuild/docs.py check`
    - **Verify:** `python3 -m py_compile tools/rebuild/harness.py tools/rebuild/run.py tools/rebuild/tests/test_harness.py tools/rebuild/tests/test_run.py && python3 -m unittest discover -s tools/rebuild/tests && python3 tools/rebuild/docs.py check`

## Deviations

- **Ruling: Option B.** The slice amends the design to the per-check container
  model. FR-008, NFR-002, the acceptance scenario, the Data Flow, the `Session`
  paragraph, and RD-006 record it. The 25-module build session is rejected. The
  reason: the reliability slice validated the model, the code implements it, and
  a 25-module behavior session produced 24 false failures (RD-003). No Option A
  code shipped.
- **Task 3 test record.** The test record carries an `address`, because the
  store schema requires it and `_label` reads it in the error path. The
  production behavior is unchanged; the test still reaches the intended failure.
- **Help text.** The `run.py --jobs` help text now says that each build and
  behavior check uses its own container, not each record. The reason: the
  amended model counts containers per check.
- **Deferred minors.** The final review records these as polish: the Task 1
  `rg` does not match the two wrapped negative sentences on their own; the run
  case duplicates the log parse; `FAKE_RUN_FAILS` needs `FAKE_RUN_STATE`; the
  volume test cannot tell a taken volume from an untouched one; the worker
  thread-local volume is not reset in the test tear-down; a behavior check that
  auto-builds first starts and removes a build container, so "one container per
  behavior check" is a shorthand; the cleanup guarantee does not cover a
  SIGKILL or a host crash.
