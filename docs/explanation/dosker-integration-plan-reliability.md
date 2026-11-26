# DOSker Reliability Implementation Plan

> Execute this plan with the `executing-plans` skill. Each task is a
> checkbox; mark it done when its changes are implemented and its
> Verify command passes.

- **Date**: 2026-11-25
- **Status**: Implemented
- **Design**: `docs/explanation/dosker-integration.md`
- **Roadmap**: `docs/explanation/dosker-integration-roadmap.md` — slice: reliability
- **Depends on**: —
- **Manual prerequisites**: The Dosker setup and the eight-volume V2 pool are
  present for the full refresh pass. The game directory is the installed GOG
  copy. No other input is needed.
- **Goal**: Make the Dosker build and run path recover from an empty volume
  holder, record one stable evidence set per result, and make two builds of an
  unchanged module give one fingerprint.

## Constraints

- Dosker is pinned to `0.1.5`. The base image is `freedos:1.3`. The V2 volume
  is `screamer-watcom-v2-tools`. The 10.0a volume is
  `screamer-watcom10-tools`. The run image is `screamer-run:1`.
- The four Doskerfiles are `tools/rebuild/doskerfiles/base.Doskerfile`,
  `v2.Doskerfile`, `10a.Doskerfile`, and `run.Doskerfile`. The V2 and 10.0a
  builds use the FreeDOS base and differ by volume; the volume digests capture
  that difference.
- The DOS/4G 2.01a extender is 353,668 bytes at file offset `0x7cfc67` of the
  pinned DOSBox-X. Its SHA-256 is
  `87cb2fb20a83adde247e08b2dd98c3001392e7f5cca1faa17277ccd75186b919`.
- The result evidence fields are `backend`, `image`, `image_digest`, `engine`,
  `agent_version`, `exit_code`, `duration_s`, `output_sha256`, and
  `extender_digest`. A build result omits `extender_digest`; a run result
  includes it.
- `engine` records the engine name (`qemu`, `docker`, or `dosbox-x`).
  `agent_version` records the pinned Dosker release `0.1.5`. Dosker 0.1.5
  exposes no separate guest agent version and no engine version field; the
  finding records this limit.
- The harness metadata line starts with `harness-evidence: ` and holds one
  compact JSON object.
- The `start` method returns the exact `dosker run` argument list. The run
  prints that list as the engine command.
- A new non-skip build or behavior check with no evidence line is a failed
  check. A legacy result and an old result keep their record without the new
  fields.
- The four Doskerfiles, the setup digests, and `dosker.PINNED_VERSION` are
  fingerprint inputs. The setup digest subset is `dosker`, `base_digest`,
  `volume_digest`, `volume10_digest`, `extender_digest`, `run_image_digest`,
  and the sorted `pool` names and digests. Absolute paths are not inputs. The
  pool is an intentional input: a changed worker count refreshes the store
  once.
- The linker map line that starts with `Created on:` is a timestamp. The
  fingerprint replaces the line before it hashes the map.
- Existing record fields stay schema-valid. Every stored fingerprint becomes
  stale once when the fingerprint definition changes; one full write pass
  refreshes the store.
- The legacy build records `backend=legacy`, `image=IMAGE` (the digest-pinned
  Docker reference), `image_digest` as its `sha256:` part, `engine=docker`, and
  `agent_version=none`. The legacy run records `backend=legacy`,
  `image=none`, `image_digest=none`, `engine=dosbox-x`, and
  `agent_version=none`.
- The legacy run records the DOSBox-X control process code as `exit_code`,
  because the guest code is not available. The Dosker build and run record the
  guest code.
- The Dosker run records the 2.01a extender digest. The legacy run records the
  shipped `DOS4GW.EXE` digest. RD-005 makes the 2.01a the supported Dosker
  extender.
- A holder retry removes the failed container, deletes an empty `holder.json`
  of each attached volume, then reuses the read-only V2 volume. A fresh 256 MiB
  volume copy is not used.
- `duration_s` is a non-negative number. The schema validator enforces its
  lower bound for floats as well as integers.

## Tasks

- [x] **Task 1: Declare the four Doskerfile sources**
    - **Implements:** FR-018, design §Doskerfiles, design §Rollout And Compatibility
    - **Create `tools/rebuild/doskerfiles/base.Doskerfile`**
        - One line: `FROM freedos:1.3`
    - **Create `tools/rebuild/doskerfiles/v2.Doskerfile`**
        - One line: `FROM freedos:1.3`
        - The V2 tree stays in the `screamer-watcom-v2-tools` volume; the
          file declares the base only.
    - **Create `tools/rebuild/doskerfiles/10a.Doskerfile`**
        - One line: `FROM freedos:1.3`
        - The 10.0a tree stays in the `screamer-watcom10-tools` volume; the
          file declares the base only.
    - **Create `tools/rebuild/doskerfiles/run.Doskerfile`**
        - `FROM freedos:1.3`, `COPY extender/ C:/`, and
          `RUN DIR C:\DOS4GW.EXE`
    - **Modify `tools/rebuild/dosker.py`**
        - `DOSKERFILE_NAMES` — the four file names. `dosker_setup.py` and
          `store.py` import it.
    - **Modify `tools/rebuild/dosker_setup.py`**
        - `DOSKERFILES` — the `tools/rebuild/doskerfiles` directory.
        - `BASE_CONTEXT` — `work/dosker/base-context`.
        - `BASE_DOSKERFILE` and `RUN_DOSKERFILE` — the two source paths.
        - `missing_doskerfiles() -> list[Path]` — the absent paths, from
          `DOSKERFILE_NAMES`.
        - `ensure_base` — write `BASE_DOSKERFILE.read_text()` into the base
          context and raise `ValueError` with the path when the source is
          absent.
        - `ensure_run_image` — write `RUN_DOSKERFILE.read_text()` into the run
          context and keep the extender copy.
        - `prepare` — call `missing_doskerfiles()` before any work and raise
          `ValueError` with the paths when one is absent.
        - `check` — print `check: Doskerfiles: present` or each missing path,
          and return 1 when a source is absent.
    - **Modify `tools/rebuild/tests/test_dosker_setup.py`**
        - `test_doskerfiles_exist` — the four sources exist and are non-empty.
        - `test_base_context_uses_the_doskerfile` — the base context equals
          the source text, with a fake client whose image is absent.
        - `test_run_context_uses_the_doskerfile` — add the equality check to
          the current `test_builds_the_run_image`.
        - `test_check_requires_the_doskerfiles` — patch `DOSKERFILES` to an
          empty temporary directory; `check` returns 1 and names the missing
          paths.
        - `test_prepare_requires_the_doskerfiles` — patch `DOSKERFILES` to an
          empty temporary directory and `mtools_available` to true; `prepare`
          raises `ValueError` before it starts a container.
    - **Verify:** `python3 -m unittest discover -s tools/rebuild/tests -p test_dosker_setup.py`

- [x] **Task 2: Retry the empty volume holder**
    - **Implements:** reliability slice (empty holder), design §Error Handling And Edge Cases
    - **Modify `tools/rebuild/dosker.py`**
        - `HOLDER_ERROR` — the substring `invalid volume holder`.
        - `START_ATTEMPTS` — `3`.
        - `RETRY_DELAY_SECONDS` — `0.5`.
        - `_run` — keep every stderr and stdout line in the raised
          `DoskerError` message, so the holder text is not lost when another
          line comes last.
        - `is_holder_error(message: str) -> bool` — true for the holder
          substring.
        - `start_arguments(reference, name, volumes=(), engine=None,
          boot_timeout=120) -> list[str]` — build the exact `dosker run`
          argument list.
        - `holder_path(name: str) -> Path` — `data_root/volumes/<name>/holder.json`.
        - `repair_holder(name: str) -> bool` — delete the holder file when its
          content is empty, whitespace only, `{}`, or `null`; return true when
          it deletes one.
        - `start` — return `start_arguments`, and run it in a loop of
          `START_ATTEMPTS`. Retry only when `is_holder_error` is true. Before a
          retry, call `self.remove(name)`, call `self.repair_holder` for each
          attached volume, write
          `retry: the volume holder is empty; attempt N of 3` to stderr, and
          sleep `RETRY_DELAY_SECONDS`. Raise the last error when the attempts
          are spent.
    - **Modify `tools/rebuild/tests/test_dosker.py`**
        - Extend `FAKE` with `FAKE_RUN_FAILS`, `FAKE_RUN_STATE`,
          `FAKE_RUN_MESSAGE`, and `FAKE_RUN_FIRST_LINE`. The fake increments
          the state file on a `run` call and exits 1 with the message until the
          count reaches the fail count. When `FAKE_RUN_FIRST_LINE` is set, the
          fake writes that line before the message.
        - `test_start_retries_the_empty_holder` — set two failures; create an
          empty holder file; `start` succeeds; the log holds three `run` calls,
          two `stop` entries, and two `rm` entries; the holder file is gone;
          stderr holds the retry line.
        - `test_start_finds_the_holder_on_an_earlier_line` — set the holder
          text on the first line and a generic line last; the retry still
          happens.
        - `test_start_does_not_retry_a_foreign_error` — set a permission
          message; `start` raises `DoskerError` after one call and no remove.
        - `test_start_returns_the_command` — the returned list starts with
          `run` and ends with the image reference.
        - `test_repair_holder` — a missing file returns false; an empty,
          whitespace-only, `{}`, or `null` file is deleted and returns true; a
          valid non-empty holder stays.
    - **Verify:** `python3 -m unittest discover -s tools/rebuild/tests -p test_dosker.py`

- [x] **Task 3: Print and record the result evidence**
    - **Implements:** FR-010, FR-012, NFR-003, design §API Contracts Result Evidence, design §Data Model
    - **Modify `tools/rebuild/harness.py`**
        - `EVIDENCE_PREFIX` — `harness-evidence: `.
        - `evidence_line(values: dict[str, object]) -> str` — the prefix and
          one compact, key-sorted JSON object.
        - `text_digest(text: str) -> str` — `sha256:<hex>` of the encoded
          UTF-8 text.
        - `file_digest(path: Path) -> str` — `sha256:<hex>` of the file bytes.
        - `build_dosker` — pass `engine="qemu"` to `client.start`. Measure the
          wall time from before `client.start`. Print the human facts
          `evidence: image TAG DIGEST engine qemu exit CODE` and
          `evidence: command ...`, and print one `evidence_line` object with
          `backend=dosker`, `image=freedos:1.3`, the image digest,
          `engine=qemu`, `agent_version=client.version()`,
          `exit_code=result.exit_code`, `duration_s`, and
          `output_sha256=text_digest(result.output)`. Print the line after any
          guest output and before the success or failure summary.
        - `command_build` — the legacy branch prints the same facts with
          `image=IMAGE`, the `sha256:` part as `image_digest`,
          `engine=docker`, `agent_version=none`, the Docker process code, the
          duration, and the digest of the combined stdout and stderr. Fix the
          success summary loop: `artifacts` holds strings, so iterate `for h in
          artifacts`, not `for _, h in artifacts`.
        - `run_dosker` — pass `engine="qemu"` to `client.start`. Measure the
          wall time, keep the command from `client.start`, and print the human
          facts and one evidence object with `image=screamer-run:1`, the run
          image digest, `engine=qemu`, the client version, the guest exit
          code, the duration, the digest of the guest output, and
          `extender_digest=file_digest(EXTENDER_201)`. Print the line after the
          guest output and before the result summary.
        - `command_run` — the legacy branch prints the same facts with
          `image=none`, `image_digest=none`, `engine=dosbox-x`,
          `agent_version=none`, the control process code, the duration, the
          digest of the captured output, and the digest of
          `work/rebuild/DOS4GW.EXE`. Print the DOSBox-X control command as the
          engine command.
    - **Modify `tools/rebuild/run.py`**
        - `import harness` — use its `EVIDENCE_PREFIX`; do not duplicate the
          literal.
        - `parse_evidence(text: str) -> dict[str, object]` — return the last
          parsed `harness-evidence: ` object, and `{}` when the line is absent
          or broken.
        - `_detail` — ignore lines that start with `EVIDENCE_PREFIX` and lines
          that start with `evidence: `, so a failure detail stays the last real
          line.
        - `_run_record` — parse the output of a build or a behavior check,
          merge the evidence fields into that check result, and fail a
          non-skip build or behavior check that holds no evidence line. A
          skipped check and an identity check carry no evidence fields.
        - The log stays `run.py`'s `_log_output` log. It holds the human
          evidence line, the metadata line, the retry line, and the guest
          output.
    - **Modify `tools/rebuild/schema.py`**
        - Enforce `minimum` and `maximum` for the `number` type as well as the
          `integer` type, so a negative `duration_s` is a violation.
    - **Modify `tools/rebuild/contracts/record.schema.json`**
        - Add optional `check_result` properties: `backend` (enum `dosker`,
          `legacy`), `image` (string, minimum length 1), `image_digest`
          (string), `engine` (string), `agent_version` (string), `exit_code`
          (integer), `duration_s` (number, minimum 0), `output_sha256`
          (pattern `^sha256:[0-9a-f]{64}$`), and `extender_digest` (the same
          pattern).
        - Keep `additionalProperties` false.
    - **Modify `tools/rebuild/tests/test_harness.py`**
        - `test_evidence_line` — the prefix, the JSON, and the sorted keys.
        - `test_text_digest` — the `sha256:` prefix and the known digest of a
          short string.
        - `test_run_prints_evidence` — capture stdout around `run_dosker`;
          assert the image, the digest, the engine, the exit code, the
          extender digest, and the command line.
        - `test_build_dosker_prints_evidence` — a fake client and a temporary
          staging tree; assert the build evidence fields and the human line.
        - `test_legacy_build_prints_evidence` — patch `shutil.which`,
          `subprocess.run`, `REBUILD_DIR`, and `WORK_DIR`; assert the Docker
          image, the digest, the engine, the exit code, the duration, and the
          output digest.
        - `test_legacy_run_prints_evidence` — patch `shutil.which`,
          `subprocess.run`, `WORK_DIR`, `EXTENDER`, and the output file; assert
          the DOSBox-X evidence and the shipped extender digest. Create
          `work/rebuild/DOS4GW.EXE` in the temporary tree so `ensure_extender`
          needs no game directory.
        - Extend `DOSKER_RUN_FAKE` with an `images` table for `freedos:1.3`
          and `screamer-run:1`.
    - **Modify `tools/rebuild/tests/test_run.py`**
        - `test_parse_evidence` — two evidence lines; the last wins; a broken
          line gives `{}`.
        - `test_harness_evidence_reaches_the_check` — patch `run_build` to
          return a pass output with one evidence line; run a build-only
          record; assert the stored check holds every field.
        - `test_missing_evidence_fails_a_build` — patch `run_build` to return
          a pass output with no evidence line; the check is a failure.
        - `test_failure_detail_ignores_the_evidence_line` — the detail is the
          real error, not the metadata.
        - `test_evidence_reaches_the_log` — run a build-only record with an
          evidence output; the `work/rebuild/logs/` file holds the human line
          and the metadata line.
        - Update the pass mock in `test_behavior_only_record_needs_no_original`
          to include one evidence line.
    - **Modify `tools/rebuild/tests/test_schema.py`**
        - `test_number_minimum` — a negative float violates `minimum: 0`.
        - `test_number_maximum` — an over-limit float violates `maximum`.
    - **Modify `tools/rebuild/tests/test_store.py`**
        - `test_check_result_accepts_the_evidence` — validate one check result
          with every evidence field against `check_result`.
        - `test_check_result_rejects_a_bad_backend` — the enum violation.
        - `test_check_result_rejects_a_bad_output_digest` — the pattern
          violation.
        - `test_check_result_rejects_a_bad_extender_digest` — the pattern
          violation.
        - `test_check_result_rejects_a_negative_duration` — the number bound.
    - **Verify:** `python3 -m unittest discover -s tools/rebuild/tests -p 'test_harness.py'`; `python3 -m unittest discover -s tools/rebuild/tests -p 'test_run.py'`; `python3 -m unittest discover -s tools/rebuild/tests -p 'test_schema.py'`; `python3 -m unittest discover -s tools/rebuild/tests -p 'test_store.py'`

- [x] **Task 4: Stabilize the input fingerprint and refresh the store**
    - **Implements:** FR-018, NFR-004, design §Rollout And Compatibility
    - **Modify `tools/rebuild/store.py`**
        - `import dosker` — the pinned version input and the four file names.
        - `_setup_fingerprint(path: Path) -> bytes` — the selected setup
          digest fields and the sorted pool names and digests; `MISSING` for
          an absent or broken record; an absent field contributes `MISSING`
          and does not raise.
        - `_normalized_map_bytes(path: Path) -> bytes` — return `MISSING` on
          `OSError`; otherwise replace the `Created on:` line with one fixed
          line and keep every other byte.
        - `compute_fingerprint` — feed `doskerfile:<name>` for each of
          `dosker.DOSKERFILE_NAMES` under `<rebuild_dir>/doskerfiles`, feed
          `dosker_version` from `dosker.PINNED_VERSION`, feed
          `dosker_setup` from `<work_dir>.parent/dosker/setup.json`, and feed
          the map through `_normalized_map_bytes`.
    - **Modify `tools/rebuild/tests/test_store.py`**
        - `test_fingerprint_changes_with_doskerfile` — loop over all four
          names; create, change, and compare each.
        - `test_fingerprint_changes_with_setup_digest` — write
          `root/dosker/setup.json` with one field, change `base_digest`, and
          compare.
        - `test_fingerprint_ignores_the_map_creation_time` — inline the four
          header lines from a captured `work/rebuild/free.map` (the linker
          version, the copyright, the Sybase line, and the `Created on:` line);
          change only the `Created on:` line and compare.
        - `test_fingerprint_changes_with_map_content` — change another map
          line and compare.
        - `test_fingerprint_changes_with_pinned_version` — patch
          `store.dosker.PINNED_VERSION` and compare.
        - `test_fingerprint_accepts_a_missing_map` — delete the map; the
          fingerprint changes and does not raise.
    - **Verify:** `python3 -m unittest discover -s tools/rebuild/tests -p test_store.py`; `python3 tools/rebuild/store.py check`
    - **Refresh the store:** the first write pass re-verifies every record
      once. Run:
      `python3 tools/rebuild/run.py run --all --backend dosker --jobs 8 --toolchain-volumes "screamer-watcom-v2-tools,screamer-watcom-v2-tools-1,screamer-watcom-v2-tools-2,screamer-watcom-v2-tools-3,screamer-watcom-v2-tools-4,screamer-watcom-v2-tools-5,screamer-watcom-v2-tools-6,screamer-watcom-v2-tools-7" --original "$HOME/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE"`
      Then run the same command with `--skip-unchanged`. The second pass
      reports no changed fingerprint; unnamed and unchecked records stay SKIP.
      Then run
      `python3 tools/rebuild/pipeline_check.py --game-dir "$HOME/Documents/Screamer.app/Contents/Resources/game" --skip-runtime --skip-cross`.
      The run writes no false pass for a timeout, a marker miss, or a failed
      identity.

- [x] **Task 5: Record the design, tooling, and finding**
    - **Implements:** FR-010, FR-012, FR-018, NFR-003, NFR-004 (documentation)
    - **Modify `docs/explanation/dosker-integration.md`**
        - Data Model — rename the build result `image_tag` to `image`; add a
          run result row with `extender_digest`; replace the
          `work/dosker/images.json` image record with the
          `work/dosker/setup.json` fields that `dosker_setup.py` writes.
        - Result Evidence — change the intro to say a build result adds the
          eight fields and a run result adds `extender_digest`; add the
          `extender_digest` row with the type and meaning from the
          constraints. State that `engine` is the engine name (`qemu`,
          `docker`, or `dosbox-x`) and `agent_version` is the pinned Dosker
          release when no separate guest agent version is exposed.
        - FR-012 — name the full field set: backend, image, image_digest,
          engine, agent_version, exit_code, duration_s, output_sha256, and
          extender_digest. State that Dosker 0.1.5 exposes no separate engine
          or guest agent version.
        - Doskerfiles — name the four source paths. State that `prepare` uses
          `base.Doskerfile` and `run.Doskerfile`; `v2.Doskerfile` and
          `10a.Doskerfile` pin the same base image and are fingerprint inputs,
          not build inputs. The toolchain lives in the volume.
        - First-Time Setup — change "the tool builds the four images" to "the
          tool builds the base and the run images"; change `images.json` to
          `setup.json`.
        - `start` interface — return the `dosker run` argument list, not
          `None`.
        - `dosker.py` interface block — replace the stale `ensure_image`,
          `Session`, `Bind`, `binds`, string `volumes`, and `boot_timeout=60`
          with the current `Volume`, `build_image`, `check_version`,
          `start_arguments`, `holder_path`, `repair_holder`,
          `start -> list[str]`, and `boot_timeout=120`. Record `Session` as a
          Slice 3 decision, not a current interface.
        - The prose below the interface block — remove `Bind`, `Session`,
          `DOSKER_NO_VVFAT`, `DOSKER_QEMU`, the live-bind rules, and the
          idempotent-`start` rules from the current client, or mark them as
          Slice 3. Change the random-suffix sentence to the stable SHA-1
          suffix. Update Failure Modes: a missing binary raises
          `DoskerMissing`; a version mismatch raises `DoskerError`; a failed
          command raises `DoskerError` with every output line, not only the
          last lines.
        - The Harness Command Line Additions table — remove `--qemu` and
          `--session`; add `harness.py --toolchain-volume`; reduce the
          `harness_dos.py` row to `--module` and `--timeout`; mark the
          `harness_dos.py` backend options as Slice 2.
        - Security And Privacy — the client sets only `DOSKER_ROOT`; remove
          `DOSKER_NO_VVFAT` and `DOSKER_QEMU` from the current text.
        - Testing Strategy — change "Build the four images" to "Build the base
          and the run images; verify the four Doskerfile sources."
        - Error Handling And Edge Cases — add the empty-holder row: remove the
          failed container, delete an empty volume holder, retry at most three
          times, and fail with the Dosker error after the last attempt. Remove
          the live-bind and sync-fallback rows from the current path.
        - FR-010 — the legacy run copies the shipped `DOS4GW.EXE`; the Dosker
          run copies the 2.01a extender. The result records the digest of the
          extender it copies.
        - NFR-004 — the fingerprint includes the four Doskerfile digests, the
          setup digests, and the pinned version, and it normalizes the map
          `Created on:` line.
        - Rollout And Compatibility — the result holds the backend; the
          status page does not render it in this slice. The fingerprint rule
          names the Doskerfiles, the setup digests, the pinned version, and the
          normalized map.
    - **Modify `docs/reference/tooling.md`**
        - The Dosker backend section — the four Doskerfile paths, the retry
          rule, the `harness-evidence` line, the human evidence line, and the
          fingerprint inputs.
        - The existing command block — add the once-only full refresh command
          and the store check; do not duplicate the current
          `--recheck-record` lines.
    - **Modify `AGENTS.md`**
        - Project Structure — add `tools/rebuild/doskerfiles/`.
        - Testing — the fingerprint covers the four Doskerfiles, the setup
          digests, the pinned version, and the map with its creation time
          normalized. The result evidence line and its fields are recorded.
    - **Modify `docs/explanation/findings.md`**
        - Add a section with the heading `## The Dosker result evidence and
          the holder retry`.
        - Observation: a start that meets the empty holder removes the failed
          container, retries, and the log holds each attempt.
        - Observation: one result holds the evidence fields and the run
          extender digest; the run prints the image tag, the digest, the
          engine command, and the guest exit code.
        - Observation: two builds of `0x300ec` give one fingerprint although
          the map creation time differs; the full pass refreshes the store
          once.
        - Observation: Dosker 0.1.5 exposes one release version and no
          separate guest agent or engine version; the tools record the pinned
          release and the engine name.
        - Evidence: the full refresh command, the second `--skip-unchanged`
          command, the `store.py check` command, the pipeline check command,
          the unit suite command, the run log path, and the four Doskerfile
          paths.
    - **Verify:** `python3 -m py_compile tools/rebuild/dosker.py tools/rebuild/dosker_setup.py tools/rebuild/harness.py tools/rebuild/run.py tools/rebuild/store.py tools/rebuild/schema.py`; `python3 tools/rebuild/store.py check`; `python3 tools/rebuild/docs.py check`

## Deviations

- The holder retry reuses the read-only V2 volume. It removes the failed
  container and deletes an empty holder file. A fresh 256 MiB volume copy is
  not used, because the volume is shared and read-only.
- The evidence fields live on each build or behavior check result. A build
  result omits `extender_digest`; a run result includes it.
- `agent_version` is the pinned Dosker release. `engine` is the engine name.
  Dosker 0.1.5 exposes no separate agent or engine version field. The design
  records this limit.
- The setup pool is an intentional fingerprint input. A changed worker count
  refreshes the store once.
- The full write pass refreshed every stored fingerprint once after the
  fingerprint change.
- The legacy run records the DOSBox-X control process code as `exit_code`,
  because the guest code is not available.
- The design keeps the `Session` wrapper and the `harness_dos.py` backend
  options as later-slice decisions.
