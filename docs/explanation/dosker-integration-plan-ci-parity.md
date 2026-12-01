# CI Parity Implementation Plan

> Execute this plan with the `executing-plans` skill. Each task is a
> checkbox; mark it done when its changes are implemented and its
> Verify command passes.

- **Date**: 2026-11-27
- **Status**: In Progress
- **Design**: `docs/explanation/dosker-integration.md`
- **Roadmap**: `docs/explanation/dosker-integration-roadmap.md` — slice: `ci-parity`
- **Depends on**: Slice 1 (reliability) and Slice 2 (dosker-10a-backend)
- **Manual prerequisites**: The owner creates one encrypted input asset per platform with `tools/ci/seal_ci_inputs.sh` and publishes it as a release asset. The asset holds the game (`STARTH.EXE`, `DOS4GW.EXE`), the prepared image store with the V2 and 10.0a volumes (`work/dosker/root`), `work/dosker/setup.json`, the pinned `work/dosker/DOS4GW.EXE` extender, the pinned `dosker` binary for the platform, and, for Linux, the pinned `dosbox-x` binary and its data. The repository secret `SCREAMER_CI_PASSPHRASE` holds the passphrase. The repository variables `SCREAMER_CI_BUNDLE_URL` and `SCREAMER_CI_BUNDLE_SHA256` (Linux) and `SCREAMER_CI_BUNDLE_URL_MACOS` and `SCREAMER_CI_BUNDLE_SHA256_MACOS` (macOS) name the assets. The public `ubuntu-latest` runner has Docker and passwordless `sudo apt-get`, and installs QEMU and `mtools`; the public `macos-15` arm64 runner installs QEMU and `mtools` with Homebrew. The `pipeline` full-check job stays on the `[self-hosted, macOS, screamer-artifacts]` runner with the game directory at `SCREAMER_GAME_DIR`, Nix, the Ghidra loader, and `SCREAMER_SELF_HOSTED=true`. A fork pull request gets no secret, so the Linux job skips it; the macOS job is schedule-only.
- **Goal**: Add the Linux x86_64 job on `ubuntu-latest` that downloads and decrypts the encrypted asset, runs the record checks, keeps the whole-image regression on its known gap, records the Docker and Dosker times, and caches the image store; and the nightly macOS arm64 job on `macos-15` that downloads and decrypts the macOS asset, runs the record checks, and records the macOS result. Both jobs delete the decrypted game after the run.

## Constraints

- Dosker is pinned to `0.1.5`. The base image is `freedos:1.3`. The V2 volume is `screamer-watcom-v2-tools`. The run image is `screamer-run:1`.
- The DOS/4G 2.01a extender is OS-independent: 353,668 bytes, SHA-256 `87cb2fb20a83adde247e08b2dd98c3001392e7f5cca1faa17277ccd75186b919`, the pinned `EXTENDER_SHA256`. `dosker_setup.py` extracts it from the pinned DOSBox-X, or reuses a pre-placed file at `--extender` whose SHA-256 is the pinned value. A reused extender needs no DOSBox-X. The cache-miss path copies `work/dosker/DOS4GW.EXE` from the encrypted asset.
- The legacy harness reads the shipped `DOS4GW.EXE` from `store.DEFAULT_ORIGINAL.parent`, `$HOME/Documents/Screamer.app/Contents/Resources/game`. Both jobs link that path to the decrypted game directory when the two differ, before the Docker baseline and the legacy free run.
- FR-020: the CI MUST install the pinned Dosker release and QEMU, cache the image store, and run the record checks on Linux x86_64. The macOS arm64 run MUST stay a nightly job. The pinned Dosker, DOSBox-X, game, and V2 and 10.0a toolchain inputs are one encrypted release asset per platform. A repository secret holds the passphrase. The public runner decrypts the inputs to an ephemeral directory and deletes the game after the job.
- NFR-001: the record run with Dosker MUST take no more than twice the recorded Docker baseline.
- NFR-005: the tools MUST work on macOS arm64 (QEMU TCG) and Linux x86_64.
- The image is a compatibility build: the coverage verdict is `unmodeled`, the compare reports a difference, and the tool does not claim a pass.
- The tools import the standard library and `ctypes` only. Add no Python dependency. A CI helper is stdlib-only.
- Do not put machine-specific timing numbers in the plan; read them from `work/ci/parity.json`.
- Large artifacts stay out of git. The CI uses the encrypted input asset and the image-store cache. The game and the toolchain never go in an artifact.
- Pin every dependency version. The Linux `qemu-system-x86` package version is the repository variable `SCREAMER_QEMU_VERSION`; the macOS runner uses Homebrew QEMU. The recorded versions are in `work/ci/parity.json`, `work/ci/macos.json`, and `docs/reference/ci-parity.md`.
- The nightly cron is `0 3 * * *` in UTC. On `schedule`, only `syntax` and `dosker-macos-nightly` run. `status` and `pipeline` are gated to push and pull_request; `deploy` stays on push to `master`; `dosker-linux` runs on push and a same-repository pull_request; the two public jobs skip a fork pull request, because it gets no secret.
- The image-store cache path is `work/dosker/root`, `work/dosker/setup.json`, and `work/dosker/DOS4GW.EXE`; the key is `dosker-${{ runner.os }}-0.1.5-${{ hashFiles('tools/rebuild/doskerfiles/base.Doskerfile', 'tools/rebuild/doskerfiles/v2.Doskerfile', 'tools/rebuild/doskerfiles/10a.Doskerfile', 'tools/rebuild/doskerfiles/run.Doskerfile') }}`; the restore prefix is `dosker-${{ runner.os }}-0.1.5-`. The key covers the OS, the Dosker version, and the four Doskerfile digests. A change to the base image or the toolchain contents invalidates the image store and needs a manual cache deletion, because the key covers neither. On a cache hit the restored store holds the extender; on a cache miss the decrypt step copies the image store, the setup, and the extender from the asset into `work/dosker`, and the job saves the cache. The bundle always provides it on a cold cache.
- The parity record is `work/ci/parity.json` with `host`, `command`, `qemu`, `docker_s`, `dosker_s`, `ratio`, and `verdict`; `verdict` is `pass` when `dosker_s <= 2.0 * docker_s`. Only the Linux job writes it.
- The macOS record is `work/ci/macos.json` with `host`, `dosker`, `qemu`, and `verdict`. `verdict` is the record-run verdict, `pass` or `fail`, and the record holds no ratio. The nightly uploads it as the `dosker-macos` artifact.
- The image gate accepts only a compare exit 1 with the coverage verdict `unmodeled`. A compare exit 0 or the coverage verdict `identical` is a false pass, and any other compare exit, for example 2, is an error.
- The record run accepts the single known failure `0x10978 error_report`; any other failure fails the check.
- SC-004 is deferred to Slice 5. The roadmap says Slice 5 updates it. This plan does not claim or change the full-check counts; `AGENTS.md` holds the current count.
- The new jobs do not change the full-check counts. The `syntax` job gains the two `py_compile` entries and the `sh -n` check; the `status` and `pipeline` jobs gain an event gate, and their steps are unchanged.

## Tasks

- [x] **Task 1: Pre-placed extender reuse**
    - **Implements:** FR-020, NFR-005, design §dosker_setup, RD-005
    - **Modify `tools/rebuild/tests/test_dosker_setup.py`** — write the tests first.
        - `test_reuse_extender_accepts_a_matching_file` — a file whose SHA-256 equals the passed digest returns `True`.
        - `test_reuse_extender_rejects_a_mismatched_file` — a file whose SHA-256 differs from the passed digest returns `False`.
        - `test_reuse_extender_rejects_a_missing_file` — an absent path returns `False`.
        - `test_prepare_reuses_a_pinned_extender_without_dosbox_x` — patch `reuse_extender` to return `True`, `extract_extender` to raise `AssertionError`, and `shutil.which` to return `None`; `prepare` writes the record with `extender_digest` equal to `EXTENDER_SHA256` and `dosbox_x` equal to `null`.
        - `test_prepare_extracts_when_the_extender_is_not_pinned` — patch `reuse_extender` to return `False` and `extract_extender` to return a test digest; `prepare` writes that digest and the DOSBox-X path.
        - The two `prepare` tests use the existing `SimpleNamespace` arguments with `workers=1`, `dosbox_x=None`, `extender` equal to the temporary extender path, a `--toolchain` tree that holds `BINW/WCC386.EXE`, and a `--toolchain10` tree that holds `BINB/WCC386.EXE`. They patch `missing_doskerfiles`, `mtools_available`, `dosker.DoskerClient`, `ensure_base`, `install_toolchain`, `volume_has_toolchain`, `ensure_run_image`, and `SETUP_RECORD`. The fake client answers `check_version`, `version`, `volume_create`, `volume_image`, and `image_digest`; `volume_image` returns a temporary file.
    - **Modify `tools/rebuild/dosker_setup.py`**
        - Update the module docstring to say the setup extracts the 2.01a from the pinned DOSBox-X or reuses a pre-placed extender.
        - Change the `--extender` help to `the DOS/4G 2.01a extender: a reuse input and the output path`.
        - Add `reuse_extender(out: Path, digest: str = EXTENDER_SHA256) -> bool` — return `True` when `out` is a file and `file_digest(out) == digest`; otherwise return `False`. It writes nothing and does not raise for an absent file.
        - In `prepare`, set `extender = arguments.extender` and call `reuse_extender(extender)` before any DOSBox-X use. On `True`, set `extender_digest = EXTENDER_SHA256` and `dosbox_x = None`, and print `setup: DOS/4G 2.01a extender reused`. On `False`, keep the current path: resolve `--dosbox-x` or `shutil.which("dosbox-x")`, raise the current error when both are absent, and call `extract_extender`.
        - Record the setup field `"dosbox_x": str(dosbox_x) if dosbox_x is not None else None`.
        - `check` is unchanged; it already reports the extender present when the file digest is the pinned value.
    - **Verify:** `python3 -m unittest discover -s tools/rebuild/tests -p 'test_dosker_setup.py' && python3 -m py_compile tools/rebuild/dosker_setup.py tools/rebuild/tests/test_dosker_setup.py`
    - **Evidence after setup:** `python3 tools/rebuild/dosker_setup.py --check` — it needs a prepared image store, so run it after Task 4 prepares one, and Task 5 records it in the finding.

- [x] **Task 2: Record-run parity helper**
    - **Implements:** NFR-001, SC-003
    - **Create `tools/rebuild/tests/test_measure_run_parity.py`** — write the tests first.
        - `test_ratio_is_the_dosker_seconds_over_the_docker_seconds` — `ratio(600.0, 900.0) == 1.5`.
        - `test_ratio_rejects_a_non_positive_baseline` — `ratio(0.0, 10.0)` and `ratio(-1.0, 10.0)` raise `ValueError`.
        - `test_verdict_passes_at_the_limit` — `verdict(600.0, 1200.0) == "pass"`.
        - `test_verdict_fails_above_the_limit` — `verdict(600.0, 1200.1) == "fail"`.
        - `test_verdict_accepts_a_custom_limit` — `verdict(600.0, 900.0, limit=1.5) == "pass"`.
        - `test_record_holds_the_measured_fields` — `record("linux-x86_64", "run", "qemu-test", 600.0, 900.0)` holds `host`, `command`, `qemu`, `docker_s`, `dosker_s`, `ratio`, `verdict`.
        - `test_main_writes_the_record` — `main(["--docker-seconds", "600", "--dosker-seconds", "900", "--host", "linux-x86_64", "--command", "run", "--qemu", "qemu-test", "--out", str(path)])` returns 0 and writes the JSON record.
        - `test_main_prints_the_measured_values` — the same call prints `parity: pass ratio 1.5`; it must not print a function object.
        - `test_main_returns_one_for_a_failed_ratio` — a ratio above the limit returns 1 and writes `verdict: fail`.
        - `test_main_returns_two_for_a_non_positive_baseline` — `main(["--docker-seconds", "0", "--dosker-seconds", "10", "--host", "linux-x86_64", "--command", "run", "--qemu", "qemu-test", "--out", str(path)])` returns 2 and writes no file.
    - **Create `tools/rebuild/measure_run_parity.py`**
        - `RATIO_LIMIT = 2.0` and `DEFAULT_OUT = Path("work/ci/parity.json")`.
        - `ratio(docker: float, dosker: float) -> float` — return `dosker / docker`; raise `ValueError` when `docker <= 0`.
        - `verdict(docker: float, dosker: float, limit: float = RATIO_LIMIT) -> str` — `pass` when `ratio(docker, dosker) <= limit`, otherwise `fail`.
        - `record(host: str, command: str, qemu: str, docker: float, dosker: float) -> dict[str, object]` — the seven JSON fields; compute the ratio with `ratio` and the verdict with `verdict`.
        - `parse_arguments(argv: list[str] | None = None) -> argparse.Namespace` — `--docker-seconds`, `--dosker-seconds`, `--host`, `--command`, `--qemu`, `--out`.
        - `main(argv: list[str] | None = None) -> int` — build `entry = record(host, command, qemu, docker, dosker)` once; `record` computes the ratio and the verdict, and `main` reuses only those values. Print `f"parity: {entry['verdict']} ratio {entry['ratio']}"`, create the parent of `--out`, and write `entry`. Return 0 when `entry["verdict"] == "pass"`, 1 when it is `"fail"`, and 2 when `record` raises `ValueError`; write no file on 2.
    - **Verify:** `python3 -m unittest discover -s tools/rebuild/tests -p 'test_measure_run_parity.py' && python3 -m py_compile tools/rebuild/measure_run_parity.py tools/rebuild/tests/test_measure_run_parity.py`

- [x] **Task 3: Whole-image gate helper**
    - **Implements:** SC-005
    - **Create `tools/rebuild/tests/test_ci_image_gate.py`** — write the tests first.
        - `test_known_gap_for_unmodeled` — `verdict(1, "unmodeled") == "known-gap"`.
        - `test_false_pass_for_an_identical_compare` — `verdict(0, "unmodeled") == "false-pass"`.
        - `test_false_pass_for_an_identical_coverage` — `verdict(1, "identical") == "false-pass"`.
        - `test_error_for_a_different_coverage` — `verdict(1, "different") == "error"`.
        - `test_error_for_an_absent_coverage` — `verdict(1, "absent") == "error"`.
        - `test_error_for_an_unexpected_compare_code` — `verdict(2, "unmodeled") == "error"`.
        - `test_error_for_an_unknown_coverage_verdict` — `verdict(1, "other") == "error"`.
        - `test_main_reads_the_coverage_record` — a temporary coverage file with `verdict: unmodeled` and `--compare-code 1` returns 0.
        - `test_main_returns_one_for_a_false_pass` — a coverage file with `verdict: identical` returns 1; the call omits `--compare-code`.
        - `test_main_returns_one_for_a_missing_coverage_record` — an absent path returns 1; the call omits `--compare-code`.
    - **Create `tools/rebuild/ci_image_gate.py`**
        - `KNOWN_GAP = "known-gap"`, `FALSE_PASS = "false-pass"`, and `ERROR = "error"`; `DEFAULT_COVERAGE = Path("work/rebuild/image_coverage.json")`.
        - `verdict(compare_code: int, coverage_verdict: str) -> str` — `false-pass` for `compare_code == 0` or `coverage_verdict == "identical"`; `known-gap` for `compare_code == 1` and `coverage_verdict == "unmodeled"`; `error` for any other pair, including a compare exit 2.
        - `parse_arguments(argv: list[str] | None = None) -> argparse.Namespace` — `--compare-code` with `type=int, default=0`, and `--coverage` with `type=Path, default=DEFAULT_COVERAGE`. The default `0` serves the two `main` tests that omit the flag.
        - `main(argv: list[str] | None = None) -> int` — read the `verdict` field of the coverage JSON, print `f"image gate: {result}"`, return 0 only for `known-gap`, and return 1 with an error message when the file or field is absent.
    - **Verify:** `python3 -m unittest discover -s tools/rebuild/tests -p 'test_ci_image_gate.py' && python3 -m py_compile tools/rebuild/ci_image_gate.py tools/rebuild/tests/test_ci_image_gate.py`

- [x] **Task 4: CI workflow jobs and image cache**
    - **Implements:** FR-020, NFR-005, SC-001, SC-002, SC-003, SC-005, SC-006
    - **Create `tools/rebuild/check_record_run.sh`**
        - Usage: `sh tools/rebuild/check_record_run.sh OUTPUT [EXIT_CODE] [--allow-failures]`.
        - The script is POSIX `sh`; it uses plain `grep` with a basic regular expression, `test`, `[`, `if`, and `echo`.
        - Identify the summary by its `records:` pattern with plain `grep` and the basic regular expression `^[0-9][0-9]* records: [0-9][0-9]* pass, [0-9][0-9]* fail, [0-9][0-9]* skip$`, not by line position, because `run.py` prints `log:` after the summary.
        - Fail when the summary is absent or its skip count is not 0, when every progress line holds the unchanged detail `the inputs are unchanged since the previous run`, when a `FAIL` line is not the substring `0x10978 error_report: FAIL ` (a substring match, not an exact line match), or when the exit code is not 0 or 1.
        - Return 0 for an acceptable run, 1 for an unacceptable run, and 2 for a usage error.
        - Write the fixtures first in `tools/rebuild/tests/fixtures/ci/`:
            - `ok.txt`: the summary `2 records: 1 pass, 1 fail, 0 skip`, the progress line `[1/2] 0x10978 error_report: FAIL (error: the output lacks 'D')`, and the progress line `[2/2] 0x300ec free: PASS (the output holds every marker)`; call it with exit code 1.
            - `skips.txt`: the summary `3 records: 1 pass, 1 fail, 1 skip`, the known failure progress line, the `SKIP (no name)` progress line, and the `PASS` progress line; call it with exit code 1; the checker returns 0.
            - `unexpected.txt`: the same summary and known failure, with the second progress line `[2/2] 0x300ec free: FAIL (a marker is missing)`; call it with exit code 1.
            - `unchanged.txt`: the summary `2 records: 2 pass, 0 fail, 0 skip` and two progress lines that both end with `(the inputs are unchanged since the previous run)`; call it with exit code 0.
            - `bad-code.txt`: the `ok.txt` lines; call it with exit code 2.
    - **Modify `.github/workflows/pipeline.yml`**
        - Add `schedule:` with `cron: "0 3 * * *"` under `on:`.
        - Gate the existing `status` job with `if: github.event_name == 'push' || github.event_name == 'pull_request'`, so the nightly starts no status-page run.
        - Extend the existing `pipeline` job condition to `(github.event_name == 'push' || github.event_name == 'pull_request') && vars.SCREAMER_SELF_HOSTED == 'true'`, so the nightly starts no full check.
        - Keep the `deploy` job on push to `master`; a `schedule` event cannot reach it.
        - Keep the `syntax` job ungated: it runs on every event and is the prerequisite of both dosker jobs.
        - Add `tools/rebuild/measure_run_parity.py` and `tools/rebuild/ci_image_gate.py` to the `syntax` job `py_compile` list.
        - Add a `syntax` job step `run: sh -n tools/rebuild/check_record_run.sh`.
        - Add `dosker-linux`: `name: dosker Linux`, `needs: [syntax]`, `if: (github.event_name == 'push' || github.event_name == 'pull_request') && vars.SCREAMER_SELF_HOSTED == 'true'`, `runs-on: [self-hosted, linux, screamer-artifacts]`.
        - `dosker-linux` steps, in order:
            1. `actions/checkout@v7`.
            2. `actions/setup-python@v7` with `python-version: "3.14"`.
            3. Install Dosker from the release URL; its `env:` block maps `DOSKER_RELEASE_URL: ${{ vars.DOSKER_RELEASE_URL }}` and `DOSKER_RELEASE_SHA256: ${{ vars.DOSKER_RELEASE_SHA256 }}`; guard both, `curl -fsSL "$DOSKER_RELEASE_URL" -o "$RUNNER_TEMP/dosker.tar.gz"`, `echo "$DOSKER_RELEASE_SHA256  $RUNNER_TEMP/dosker.tar.gz" | sha256sum -c -`, `mkdir -p "$RUNNER_TEMP/dosker"`, `tar -xzf "$RUNNER_TEMP/dosker.tar.gz" -C "$RUNNER_TEMP/dosker"`, `test -x "$RUNNER_TEMP/dosker/dosker"`, and append `$RUNNER_TEMP/dosker` to `$GITHUB_PATH`.
            4. Install QEMU; its `env:` block maps `SCREAMER_QEMU_VERSION: ${{ vars.SCREAMER_QEMU_VERSION }}`; guard it, `sudo apt-get update`, `sudo apt-get install -y "qemu-system-x86=$SCREAMER_QEMU_VERSION"`, and `qemu-system-i386 --version`.
            5. Verify DOSBox-X with `dosbox-x --version`. The runner provides DOSBox-X 2026.10.01 as a manual prerequisite; the step verifies it and does not install it. The Docker baseline and the legacy free run need it.
            6. Link the default game directory; its `env:` block maps `SCREAMER_GAME_DIR: ${{ vars.SCREAMER_GAME_DIR }}`; compute `GAME_DIR="${SCREAMER_GAME_DIR:?set SCREAMER_GAME_DIR}"` and `DEFAULT_DIR="$HOME/Documents/Screamer.app/Contents/Resources/game"`; when the two differ, fail with exit 2 when `$DEFAULT_DIR` is a real directory, otherwise `mkdir -p "$(dirname "$DEFAULT_DIR")"` and `ln -sfn "$GAME_DIR" "$DEFAULT_DIR"`. The link is before the Docker baseline and the legacy free run, because `harness.py` reads the shipped `DOS4GW.EXE` from `store.DEFAULT_ORIGINAL.parent`.
            7. Restore the cache with `actions/cache@v4`, id `image-store`, the three cache paths, the key, and the restore prefix from Constraints.
            8. On `steps.image-store.outputs.cache-hit != 'true'`, seed the extender; its `env:` block maps `SCREAMER_EXTENDER_URL: ${{ vars.SCREAMER_EXTENDER_URL }}` and `SCREAMER_EXTENDER_SHA256: ${{ vars.SCREAMER_EXTENDER_SHA256 }}`; guard both, `mkdir -p work/dosker`, `curl -fsSL "$SCREAMER_EXTENDER_URL" -o work/dosker/DOS4GW.EXE`, and `echo "$SCREAMER_EXTENDER_SHA256  work/dosker/DOS4GW.EXE" | sha256sum -c -`. This step writes the OS-independent 2.01a, so `prepare` needs no Linux DOSBox-X; the Docker baseline and the legacy free run still use the runner's DOSBox-X. A cache hit restores the file instead.
            9. On the same cache-miss condition, prepare the image store; its `env:` block maps `SCREAMER_TOOLCHAIN_V2: ${{ vars.SCREAMER_TOOLCHAIN_V2 }}`, `SCREAMER_TOOLCHAIN10: ${{ vars.SCREAMER_TOOLCHAIN10 }}`, `SCREAMER_DOSKER_AGENT: ${{ vars.SCREAMER_DOSKER_AGENT }}`, and `SCREAMER_FREEDOS_ZIP: ${{ vars.SCREAMER_FREEDOS_ZIP }}`; guard each, then run `python3 tools/rebuild/dosker_setup.py --toolchain "$SCREAMER_TOOLCHAIN_V2" --toolchain10 "$SCREAMER_TOOLCHAIN10" --agent "$SCREAMER_DOSKER_AGENT" --freedos "$SCREAMER_FREEDOS_ZIP" --workers 1`. `prepare` reuses the seeded `work/dosker/DOS4GW.EXE`.
            10. Run `python3 tools/rebuild/dosker_setup.py --check`.
            11. Warm the Docker image with `python3 tools/rebuild/harness.py build --module free --backend legacy`, then `rm -rf work/rebuild`.
            12. Measure the Docker and Dosker runs and write `work/ci/parity.json` in ONE step with ONE `run: |` block; its `env:` block maps `SCREAMER_GAME_DIR: ${{ vars.SCREAMER_GAME_DIR }}`; compute `GAME_DIR="${SCREAMER_GAME_DIR:?set SCREAMER_GAME_DIR}"` and `QEMU_VERSION=$(qemu-system-i386 --version | head -n 1)`; the shell variables `start`, `code`, `DOCKER_SECONDS`, `DOSKER_SECONDS`, `GAME_DIR`, and `QEMU_VERSION` are local to this block and do not cross steps. Build every module with the Docker backend: `for recipe in tools/rebuild/modules/*.json; do name=${recipe##*/}; name=${name%.json}; python3 tools/rebuild/harness.py build --module "$name" --backend legacy; done`. Measure the Docker baseline: `rm -rf work/rebuild`; set `start=$(date +%s)` and `code=0`; run `python3 tools/rebuild/run.py run --all --skip-unchanged --backend legacy --original "$GAME_DIR/STARTH.EXE" > "$RUNNER_TEMP/docker.txt" 2>&1 || code=$?`; set `DOCKER_SECONDS=$(( $(date +%s) - start ))`; pass `$RUNNER_TEMP/docker.txt` and `$code` to `check_record_run.sh --allow-failures`. Measure the Dosker run in the same block: `rm -rf work/rebuild`; build every module with the Dosker backend (`--backend dosker`); set `start=$(date +%s)` and `code=0`; run the same `run.py` command with `--backend dosker > "$RUNNER_TEMP/dosker.txt" 2>&1 || code=$?`; set `DOSKER_SECONDS=$(( $(date +%s) - start ))`; pass `$RUNNER_TEMP/dosker.txt` and `$code` to `check_record_run.sh --allow-failures`. Then run `python3 tools/rebuild/measure_run_parity.py --docker-seconds "$DOCKER_SECONDS" --dosker-seconds "$DOSKER_SECONDS" --host linux-x86_64 --command "run.py run --all --skip-unchanged" --qemu "$QEMU_VERSION" --out work/ci/parity.json`. The Docker baseline needs the runner's DOSBox-X and the linked game directory.
            13. Check the free build and run; its `env:` block maps `SCREAMER_GAME_DIR: ${{ vars.SCREAMER_GAME_DIR }}`; compute `GAME_DIR` with the required-value form; start the block with `set -o pipefail`. Build with `python3 tools/rebuild/harness.py build --module free --backend dosker`. Run `python3 tools/rebuild/diff_module.py --original "$GAME_DIR/STARTH.EXE" --original-address 0x300ec --rebuilt work/rebuild/free.exe --rebuilt-map work/rebuild/free.map --rebuilt-symbol free_` as a plain command; it takes no `--backend`, so its non-zero exit fails the step and a `grep` hit cannot mask it. Redirect its output to `"$RUNNER_TEMP/dosker-free-diff.txt"` and extract the `verdict:` line to `"$RUNNER_TEMP/dosker-free-verdict.txt"`. Run `python3 tools/rebuild/harness.py run --module free --backend dosker | grep -o '^ran free: [0-9]* markers found' > "$RUNNER_TEMP/dosker-free-run.txt"`; `set -o pipefail` fails the step when the run returns non-zero or the `grep` line is absent. Repeat the build with `--backend legacy`, run the same `diff_module.py` command with no `--backend` into `legacy-free-diff.txt`, and run with `--backend legacy` into `legacy-free-run.txt`. `diff` the two verdict files and `diff` the two run files. The step fails when a build, a diff, or a run returns non-zero. The legacy run reads the shipped `DOS4GW.EXE` from the linked default path.
            14. Check the whole-image regression; its `env:` block maps `SCREAMER_GAME_DIR: ${{ vars.SCREAMER_GAME_DIR }}`; compute `GAME_DIR` with the required-value form. Run `python3 tools/rebuild/image_plan.py seed --check --original "$GAME_DIR/STARTH.EXE"`, `python3 tools/rebuild/image_plan.py build --check`, `python3 tools/rebuild/image_plan.py build`, then `compare_code=0` and `python3 tools/rebuild/image_compare.py --original "$GAME_DIR/STARTH.EXE" --rebuilt work/rebuild/STARTH.EXE || compare_code=$?`, then `python3 tools/rebuild/image_plan.py coverage --original "$GAME_DIR/STARTH.EXE" --rebuilt work/rebuild/STARTH.EXE || true` (its exit 1 is expected for the non-identical verdict; the gate reads the JSON), and `python3 tools/rebuild/ci_image_gate.py --compare-code "$compare_code" --coverage work/rebuild/image_coverage.json`. The gate fails when the coverage record is absent or the compare exit is not 1.
            15. Upload `work/ci/parity.json` and `work/rebuild/image_coverage.json` as `dosker-parity` with `actions/upload-artifact@v7`, `if: always()`, and `if-no-files-found: warn`.
        - Add `dosker-macos-nightly`: `name: dosker macOS nightly`, `needs: [syntax]`, `if: github.event_name == 'schedule' && vars.SCREAMER_SELF_HOSTED == 'true'`, `runs-on: [self-hosted, macOS, screamer-artifacts]`.
        - `dosker-macos-nightly` steps, in order:
            1. `actions/checkout@v7`.
            2. `actions/setup-python@v7` with Python 3.14.
            3. Verify the runner tools: `dosker --version`, `qemu-system-i386 --version`, and `dosbox-x --version`; write `DOSKER_VERSION=$(dosker --version | head -n 1)` and `QEMU_VERSION=$(qemu-system-i386 --version | head -n 1)` to `$GITHUB_ENV`. The macOS cache-miss extraction needs DOSBox-X.
            4. Link the default game directory; its `env:` block maps `SCREAMER_GAME_DIR: ${{ vars.SCREAMER_GAME_DIR }}`; compute `DEFAULT_DIR="$HOME/Documents/Screamer.app/Contents/Resources/game"` and `GAME_DIR="${SCREAMER_GAME_DIR:-$DEFAULT_DIR}"`; when the two differ, fail with exit 2 when `$DEFAULT_DIR` is a real directory, otherwise `mkdir -p "$(dirname "$DEFAULT_DIR")"` and `ln -sfn "$GAME_DIR" "$DEFAULT_DIR"`. The fallback makes the step a no-op when the game directory is the default.
            5. Restore the cache with the same `actions/cache@v4` key and prefix.
            6. On a cache miss, prepare the image store with the same four-variable `env:` block and the same setup command; the macOS cache miss extracts the 2.01a from the pinned DOSBox-X.
            7. Run `python3 tools/rebuild/dosker_setup.py --check`.
            8. Run the Dosker record run and `check_record_run.sh --allow-failures`; its `env:` block maps `SCREAMER_GAME_DIR: ${{ vars.SCREAMER_GAME_DIR }}`; compute `GAME_DIR="${SCREAMER_GAME_DIR:-$HOME/Documents/Screamer.app/Contents/Resources/game}"`; set `code=0`; run `python3 tools/rebuild/run.py run --all --skip-unchanged --backend dosker --original "$GAME_DIR/STARTH.EXE" > "$RUNNER_TEMP/dosker.txt" 2>&1 || code=$?`; when `sh tools/rebuild/check_record_run.sh "$RUNNER_TEMP/dosker.txt" "$code" --allow-failures` returns 0, write `VERDICT=pass` to `$GITHUB_ENV`, otherwise write `VERDICT=fail` and exit 1.  The allowed mode accepts the known compatibility identity failures; the summary and exit code still gate the record.
            9. Write `work/ci/macos.json` with `if: always()`; its `run:` block creates `work/ci` and runs `python3 -c 'import json, os; json.dump({"host": "macos-arm64", "dosker": os.environ.get("DOSKER_VERSION", "unknown"), "qemu": os.environ.get("QEMU_VERSION", "unknown"), "verdict": os.environ.get("VERDICT", "fail")}, open("work/ci/macos.json", "w"))'`. The record holds no ratio. An early failure writes `unknown` for a version it could not read and `fail` for the verdict, so the artifact still reports the failure.
            10. Upload `work/ci/macos.json` as `dosker-macos` with `actions/upload-artifact@v7`, `if: always()`, and `if-no-files-found: warn`.
            11. Build and run the free module: `python3 tools/rebuild/harness.py build --module free --backend dosker` and `python3 tools/rebuild/harness.py run --module free --backend dosker`, with the same `SCREAMER_GAME_DIR` mapping and the `GAME_DIR` fallback.
        - Every step that uses a repository variable declares it in that step's `env:` block with `${{ vars.NAME }}`; no step reads a bare shell name.
        - The `syntax` job gains the two `py_compile` entries and the `sh -n` step. The `status` and `pipeline` jobs gain the event gates, and their steps are unchanged. `deploy` keeps its push-to-`master` condition.
            - **Verify:** `sh -n tools/rebuild/check_record_run.sh && sh tools/rebuild/check_record_run.sh tools/rebuild/tests/fixtures/ci/ok.txt 1 && sh tools/rebuild/check_record_run.sh tools/rebuild/tests/fixtures/ci/skips.txt 1 && sh tools/rebuild/check_record_run.sh tools/rebuild/tests/fixtures/ci/allowed.txt 1 --allow-failures && ! sh tools/rebuild/check_record_run.sh tools/rebuild/tests/fixtures/ci/allowed.txt 1 && ! sh tools/rebuild/check_record_run.sh tools/rebuild/tests/fixtures/ci/unexpected.txt 1 && ! sh tools/rebuild/check_record_run.sh tools/rebuild/tests/fixtures/ci/unchanged.txt 0 && ! sh tools/rebuild/check_record_run.sh tools/rebuild/tests/fixtures/ci/bad-code.txt 2 && rg -n 'dosker-linux|dosker-macos-nightly|schedule:|actions/cache@v4|DOSKER_RELEASE_URL|DOSKER_RELEASE_SHA256|SCREAMER_QEMU_VERSION|SCREAMER_EXTENDER_URL|SCREAMER_EXTENDER_SHA256|hashFiles|macos.json|dosbox-x|DEFAULT_DIR' .github/workflows/pipeline.yml && rg -n 'measure_run_parity.py|ci_image_gate.py|check_record_run.sh' .github/workflows/pipeline.yml && python3 -m py_compile tools/rebuild/measure_run_parity.py tools/rebuild/ci_image_gate.py`. The first CI run is the acceptance observation for the workflow.

- [x] **Task 5: CI reference and project docs**
    - **Implements:** FR-020, NFR-005, SC-001, SC-002, SC-003, SC-005, SC-006
    - **Create `docs/reference/ci-parity.md`**
        - Name the two jobs and their runners, the `0 3 * * *` schedule, the cache paths, the key, the restore prefix, and the repository variables from the manual prerequisites; name DOSBox-X 2026.10.01 as a runner prerequisite on both jobs, which the Linux job verifies and the macOS job uses for the extraction.
        - State the event gating: `syntax` runs on every event; `status`, `pipeline`, and `dosker-linux` run on push and pull_request; `deploy` runs on push to `master`; the nightly runs only `syntax` and `dosker-macos-nightly`, so it starts no Pages deploy.
        - State that the Linux job requires `SCREAMER_GAME_DIR` and fails with a clear message when it is unset; the macOS job falls back to `$HOME/Documents/Screamer.app/Contents/Resources/game`.
        - State that both jobs create `$HOME/Documents/Screamer.app/Contents/Resources/game` as a symlink to the game directory when the two differ, because `harness.py` reads the shipped `DOS4GW.EXE` from `store.DEFAULT_ORIGINAL.parent`; the link exists before the Docker baseline and the legacy free run.
        - State that the Linux job seeds `work/dosker/DOS4GW.EXE` from `SCREAMER_EXTENDER_URL` on a cache miss, verifies `SCREAMER_EXTENDER_SHA256`, and `dosker_setup.py` reuses it, so the extender setup needs no DOSBox-X. The record run and the legacy baseline do need the runner's DOSBox-X 2026.10.01, which the job verifies. The macOS cache miss extracts the 2.01a from the pinned DOSBox-X.
        - List the SC-001 command `python3 tools/rebuild/harness.py build --module free --backend dosker`, the legacy build for the comparison, and the `diff_module.py` command; the expected result is the same `verdict:` line.
        - List the SC-002 command `python3 tools/rebuild/harness.py run --module free --backend dosker`, the legacy run, and the expected `ran free:` line. State that the comparison covers only the marker count, `grep -o '^ran free: [0-9]* markers found'`, because the Dosker line appends `, exit N` and a strict diff of the whole line always differs.
        - List the SC-003 command `python3 tools/rebuild/run.py run --all --skip-unchanged --backend dosker --original "$GAME_DIR/STARTH.EXE"`; the expected result is the summary with the expected skip records, only the `0x10978 error_report` failure, and the ratio at most 2.0.
        - List the SC-005 commands: the design's literal `python3 tools/rebuild/image_compare.py --coverage --original "$GAME_DIR/STARTH.EXE" --rebuilt work/rebuild/STARTH.EXE`, the CI's `python3 tools/rebuild/image_plan.py coverage --original "$GAME_DIR/STARTH.EXE" --rebuilt work/rebuild/STARTH.EXE`, and `python3 tools/rebuild/ci_image_gate.py --compare-code "$compare_code" --coverage work/rebuild/image_coverage.json`. State that `image_plan.py coverage` prints the same table because it calls `image_compare.coverage_images` and `image_compare.print_coverage`, and that it writes `work/rebuild/image_coverage.json` for the gate. The expected result is the coverage verdict `unmodeled` and the gate verdict `known-gap`; the gate accepts only a compare exit 1, and a coverage verdict `different`, a coverage verdict `absent`, or a compare exit 2 is an error.
        - State that SC-004 is out of scope, Slice 5 updates it, and `AGENTS.md` holds the current count.
        - Add a "Recorded value sources" table with the columns `Value` and `Source in work/ci/parity.json` and the rows `host` / `.host`, `command` / `.command`, `docker_s` / `.docker_s`, `dosker_s` / `.dosker_s`, `ratio` / `.ratio`, `verdict` / `.verdict`, and `qemu` / `.qemu`. State that the values themselves come from the first `dosker-linux` run and the `dosker-parity` artifact. State that the macOS sources are `host`, `dosker`, `qemu`, and `verdict` in `work/ci/macos.json`, and that the macOS record holds no ratio. State that a value from another host is not a record.
        - State the cache invalidation inputs: the Dosker version and the four Doskerfile digests invalidate the key; the base image and the toolchain contents need a manual cache deletion because the key covers neither.
    - **Modify `docs/explanation/dosker-integration.md`**
        - In §`tools/rebuild/dosker_setup.py`, change the Purpose to say the setup extracts the DOS/4G 2.01a from the pinned DOSBox-X, or reuses a pre-placed extender whose SHA-256 is the pinned value.
        - In the same section, state that `--extender` is the reuse input and the output path, and that a present file with the pinned digest skips the DOSBox-X extraction. State that a missing DOSBox-X is an error only when no pre-placed extender matches.
        - In the build-and-run paragraph, say the setup extracts from the pinned DOSBox-X **or** reuses a pre-placed extender.
        - In the Components table, change the `dosker_setup.py` row to `Check the pin. Ensure the base. Create the V2 and 10.0a toolchain volumes. Extract the DOS/4G 2.01a from the pinned DOSBox-X or reuse a pre-placed pinned extender. Record the digests.`
        - In the Risks table, change the FreeDOS DOS/4GW row's Mitigation to `The setup extracts the DOS/4G 2.01a from the pinned DOSBox-X or reuses a pre-placed pinned extender; the 2.01a accepts the stub. See RD-005.`
        - In RD-005, add the reuse path to the Decision. Record the reason: the extraction pins the macOS DOSBox-X whole-file digest and offset, a Linux DOSBox-X cannot match them, and the extender is OS-independent.
        - In the Data Model, state that the setup record field `dosbox_x` is `null` when the setup reuses a pre-placed extender.
    - **Modify `docs/reference/tooling.md`**
        - In the CI paragraph, add the `dosker-linux` job, the `dosker-macos-nightly` job, the `actions/cache@v4` cache paths and key, the repository variables, the extender seed, the DOSBox-X 2026.10.01 prerequisite that the Linux job verifies, the default-path link that both jobs create, and a link to `docs/reference/ci-parity.md`.
        - Add three rows to the "Project tools" table: `tools/rebuild/measure_run_parity.py` (write the Docker and Dosker parity record; exits 0 for a pass, 1 for a ratio above the limit, 2 for a bad input), `tools/rebuild/ci_image_gate.py` (check the whole-image compare and coverage pair; exits 0 for the known gap, 1 for a false pass or an error), and `tools/rebuild/check_record_run.sh` (check a record-run log against the known failure; exits 0 for an acceptable run, 1 for an unacceptable run, 2 for a usage error).
        - State that the Linux runner installs `qemu-system-x86` at the repository variable `SCREAMER_QEMU_VERSION` and uses `curl`, `tar`, and `sha256sum`; the macOS runner uses Homebrew QEMU; both verify `qemu-system-i386 --version`; the recorded Linux QEMU version is in `work/ci/parity.json` and `docs/reference/ci-parity.md`. State that the Linux runner provides DOSBox-X 2026.10.01 and the job verifies `dosbox-x --version`; the Docker baseline and the legacy free run need it.
        - After the `image_plan.py` paragraph, add that the CI runs the seed, build, and coverage as a regression, and that the gate fails on a false pass and reports the `unmodeled` gap.
        - State that the new jobs do not change the full-check counts in `AGENTS.md`.
    - **Modify `AGENTS.md`**
        - Project Structure: add `measure_run_parity.py`, `ci_image_gate.py`, `check_record_run.sh`, and `docs/reference/ci-parity.md`; update the `.github/workflows/pipeline.yml` line for the two new jobs and the cache; add the extender reuse to the `dosker_setup.py` line.
        - Build And Test Commands: add the two Python helpers to the `py_compile` lists in the Build And Test Commands and the Contribution Instructions, and add `sh -n tools/rebuild/check_record_run.sh`.
        - Testing: add that `dosker-linux` runs the record checks, the free parity, and the image regression on Linux x86_64, and `dosker-macos-nightly` runs the record checks on macOS arm64 at 03:00 UTC; both restore the image store; both link the default game directory to the game directory when the two differ, so the legacy harness finds the shipped `DOS4GW.EXE`; the Linux job seeds and reuses the extender, writes `work/ci/parity.json` with the ratio, and the macOS nightly writes `work/ci/macos.json` with the record-run verdict and no ratio.
        - Configuration & Documentation: add that a CI job, cache-key, repository-variable, or extender change updates `docs/reference/ci-parity.md`.
    - **Modify `docs/explanation/findings.md`**
        - Add the heading `## The CI records the Docker and Dosker times`. The heading states the method, not a success, because the first `dosker-linux` run has not happened.
        - Record the Linux host, the two commands, the threshold `dosker_s <= 2.0 * docker_s`, and that the measured values come from `work/ci/parity.json` and the `dosker-parity` artifact. Do not put a value from another host in the finding.
        - Add the heading `## The CI seeds the DOS/4G 2.01a extender on Linux`. Record the reason: `extract_extender` pins the macOS DOSBox-X whole-file SHA-256 and reads the macOS offset, a Linux DOSBox-X cannot match them, and the extender is OS-independent. The workflow downloads the 353,668-byte file from `SCREAMER_EXTENDER_URL`, verifies `SCREAMER_EXTENDER_SHA256`, and `prepare` reuses it. Record the evidence commands `python3 -m unittest discover -s tools/rebuild/tests -p 'test_dosker_setup.py'` and `python3 tools/rebuild/dosker_setup.py --check`. Record the open question as none.
        - Add the heading `## The CI links the default game directory`. Record that `harness.py` reads the shipped `DOS4GW.EXE` from `store.DEFAULT_ORIGINAL.parent`, that the Linux job has the game directory at `SCREAMER_GAME_DIR`, and that both jobs link the default path to the game directory when the two differ. Record the evidence command `rg -n 'DEFAULT_ORIGINAL|DOS4GW' tools/rebuild/harness.py tools/rebuild/store.py`. Record the open question as none.
    - **Verify:** `python3 tools/rebuild/docs.py check && rg -n 'measure_run_parity.py|ci_image_gate.py|check_record_run.sh' AGENTS.md docs/reference/tooling.md && rg -n 'ci-parity|dosker-linux|dosker-macos-nightly|actions/cache@v4|work/ci/parity.json|work/ci/macos.json|SCREAMER_EXTENDER_URL|DOSBox-X|symlink' docs/reference/tooling.md AGENTS.md docs/reference/ci-parity.md && rg -n 'The CI records the Docker and Dosker times|The CI seeds the DOS/4G 2.01a extender on Linux|The CI links the default game directory' docs/explanation/findings.md && python3 -m unittest discover -s tools/rebuild/tests`

- [ ] **Task 6: Recorded parity values**
    - **Gate:** Run this task after the first `dosker-linux` run and the first `dosker-macos-nightly` run. Download the `dosker-parity` and `dosker-macos` artifacts so that `work/ci/parity.json` and `work/ci/macos.json` exist.  GitHub runs the schedule only from the default branch; before the branch merges, use a `macos-nightly*` tag push or a manual dispatch to produce the macOS artifact.
    - **Implements:** NFR-001, SC-003, SC-006
    - **Modify `docs/reference/ci-parity.md`**
        - Add a "Recorded results" table with the columns `Check`, `Host`, `Date`, `Command`, `Result`, `Evidence`; fill every cell from `work/ci/parity.json`, `work/ci/macos.json`, and the two job logs. Do not leave a cell empty and do not ship a dash.
        - Record `host`, `command`, `docker_s`, `dosker_s`, `ratio`, `verdict`, and `qemu` from the Linux JSON. Do not copy a macOS value into the Linux rows.
        - Add one macOS row: `Check` is the record run, `Host` is `macos-arm64`, and `Result` is the `verdict` from `work/ci/macos.json`. The macOS row holds no ratio.
    - **Modify `docs/explanation/findings.md`**
        - Under `## The CI records the Docker and Dosker times`, record the host, the run identifier, the two commands, `docker_s`, `dosker_s`, `ratio`, `verdict`, and `qemu`.
        - Record the macOS host, the Dosker and QEMU version lines, the record command, and the `verdict` from `work/ci/macos.json`. Do not put a macOS ratio in the finding.
        - Do not change the threshold in the text. Record the measured values even when the ratio exceeds 2.0, and state the verdict.
    - **Verify:** `python3 tools/rebuild/docs.py check && rg -n 'Recorded results|Command|docker_s|dosker_s|ratio|verdict|qemu' docs/reference/ci-parity.md docs/explanation/findings.md && rg -n 'macos-arm64' docs/reference/ci-parity.md`

## Revision: public runners with an encrypted input bundle

The owner changed the runner model after the first execution. This section
supersedes the self-hosted runner parts of Task 4 and Task 5. Tasks R1 to R3
replace those parts. Task 6 stays and runs after the owner publishes the asset
and sets the secret. The 10.0a toolchain is inside the encrypted asset.

- **Bundle layout**: `game/STARTH.EXE`, `game/DOS4GW.EXE`, `dosker/root/`
  (the prepared image store), `dosker/setup.json`, `dosker/DOS4GW.EXE`, and
  `bin/dosker`.  The Linux asset also holds `bin/dosbox-x` and
  `bin/share/dosbox-x` (the DOSBox-X data).
- **Secret**: `SCREAMER_CI_PASSPHRASE`. The workflow reads it only in the decrypt
  step through `${{ secrets.SCREAMER_CI_PASSPHRASE }}`. Never print it or write
  it.
- **Variables**: `SCREAMER_CI_BUNDLE_URL` and `SCREAMER_CI_BUNDLE_SHA256` for
  Linux; `SCREAMER_CI_BUNDLE_URL_MACOS` and `SCREAMER_CI_BUNDLE_SHA256_MACOS`
  for macOS.
- **Encryption**: `openssl enc -aes-256-cbc -pbkdf2 -salt -iter 200000`; decrypt with `openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000`.
- **Ephemeral inputs**: decrypt to `$RUNNER_TEMP/ci`; copy `dosker/root`,
  `dosker/setup.json`, and `dosker/DOS4GW.EXE` to `work/dosker`; keep the game
  in `$RUNNER_TEMP/ci/game`; add `$RUNNER_TEMP/ci/bin` to `PATH`; an
  `if: always()` step deletes `$RUNNER_TEMP/ci`. The image store stays in
  `work/dosker` for the cache.
- **Runners**: `dosker-linux` uses `ubuntu-latest`; `dosker-macos-nightly` uses
  `macos-15`. `pipeline` stays `[self-hosted, macOS, screamer-artifacts]`.
- **Gate**: both public jobs run on `push` and a same-repository
  `pull_request`, `(github.event_name == 'push' ||
  (github.event_name == 'pull_request' &&
  github.event.pull_request.head.repo.full_name == github.repository))`; the
  macOS job also on `github.event_name == 'schedule'`. A fork pull request gets
  no secret.
- **Installs**: Linux `sudo apt-get install qemu-system-x86 mtools` with
  `SCREAMER_QEMU_VERSION` when set; macOS `brew install qemu mtools`. Docker is
  on `ubuntu-latest`. `dosker` and `dosbox-x` come from the asset.
- **Record run**: `--data-root work/dosker/root`; `GAME_DIR` comes from the
  decrypt step; the symlink and `--original` use it.

- [x] **Task R1: Encrypted input helper**
    - **Implements:** FR-020, NFR-005, SC-005
    - **Create `tools/ci/seal_ci_inputs.sh`**
        - Usage: `SCREAMER_CI_PASSPHRASE=... sh tools/ci/seal_ci_inputs.sh --game PATH --data-root PATH --setup PATH --extender PATH --bin PATH --out FILE`.
        - POSIX `sh` with `set -eu`. Exit 2 when the passphrase is empty, an argument is missing, a required path is absent, or the output directory is absent. Do not print the passphrase or the plaintext.
        - Build a temporary tree with `game/STARTH.EXE`, `game/DOS4GW.EXE`, `dosker/root/` copied from `--data-root`, `dosker/setup.json` from `--setup`, `dosker/DOS4GW.EXE` from `--extender`, and `bin/` copied from `--bin`. `tar -C "$work/bundle" -czf "$work/inputs.tar.gz" .`.
        - Encrypt with `openssl enc -aes-256-cbc -pbkdf2 -salt -iter 200000 -in "$work/inputs.tar.gz" -out "$out" -pass env:SCREAMER_CI_PASSPHRASE`.
        - `trap 'rm -rf "$work"' EXIT`. Print the output path and its SHA-256 (`sha256sum` when present, else `shasum -a 256`).
    - **Verify:** `sh -n tools/ci/seal_ci_inputs.sh`; a round-trip in a temporary directory with `SCREAMER_CI_PASSPHRASE=test-passphrase` on dummy inputs, then `openssl enc -d` and a content compare; and `SCREAMER_CI_PASSPHRASE= sh tools/ci/seal_ci_inputs.sh ...; test $? -eq 2`.
    - **Evidence:** the helper prints the encrypted path and the SHA-256.

- [x] **Task R2: Public-runner jobs**
    - **Implements:** FR-020, NFR-001, NFR-005, SC-001, SC-002, SC-003, SC-005, SC-006
    - **Modify `.github/workflows/pipeline.yml`**
        - In the `syntax` job add `sh -n tools/ci/seal_ci_inputs.sh` and keep the two helper `py_compile` entries.
        - `dosker-linux`: `runs-on: ubuntu-latest`; the job sets `SDL_VIDEODRIVER=dummy` and `SDL_AUDIODRIVER=dummy`; `if` the push/same-repository-PR gate. Steps: checkout; `actions/setup-python@v7` with `python-version: "3.14"`; decrypt; link `bin/share/dosbox-x` at `/usr/share/dosbox-x`; install QEMU, `mtools`, and the DOSBox-X runtime libraries (`libfluidsynth3`, `libslirp0`, `libsdl2`, `libsdl2-net`, `libncursesw6`, `libfreetype6`, `libpng16`, `libx11`, `libxrandr`); verify `dosker --version` holds `0.1.5` and `dosbox-x --version` holds `2026.10.01`; link the default game path to `$GAME_DIR`; restore the cache; on a cache miss copy the asset's image store/setup/extender to `work/dosker` and run `dosker_setup.py --check --data-root work/dosker/root`; build every module with the backend before each run; run the Docker baseline and the Dosker run with `check_record_run.sh` and `measure_run_parity.py`; run the free build/run parity; run the image gate; upload the artifacts, including the `docker.txt` and `dosker.txt` run logs on a failure; an `if: always()` cleanup deletes `$RUNNER_TEMP/ci`.
        - The decrypt step maps `SCREAMER_CI_PASSPHRASE`, `SCREAMER_CI_BUNDLE_URL`, and `SCREAMER_CI_BUNDLE_SHA256`; it guards the two variables and the secret, downloads the asset, checks the SHA-256, decrypts with `openssl enc -d -aes-256-cbc -pbkdf2 -pass env:SCREAMER_CI_PASSPHRASE`, extracts to `$RUNNER_TEMP/ci`, writes `GAME_DIR=$RUNNER_TEMP/ci/game` to `$GITHUB_ENV`, and prepends `$RUNNER_TEMP/ci/bin` to `$GITHUB_PATH`; a `chmod +x "$RUNNER_TEMP/ci/bin/"*` makes the binaries executable.
        - The QEMU step uses `SCREAMER_QEMU_VERSION` when set, else installs the package default, and prints `qemu-system-i386 --version`.
        - `dosker-macos-nightly`: `runs-on: macos-15`; `if: github.event_name == 'schedule'`; the same decrypt (macOS variables), `brew install qemu mtools`, verify `dosker --version` holds `0.1.5`, the link, the cache, `dosker_setup.py --check --data-root work/dosker/root`, the record run, `macos.json` with the Dosker and QEMU versions, the upload, and the cleanup. The macOS asset needs no `dosbox-x`, because the asset holds the extender.
        - Remove the self-hosted labels and the `SCREAMER_SELF_HOSTED` gate from the two public jobs. Keep the `pipeline` full-check gate.
        - Keep the `status` gate and the `deploy` trigger. Keep the image-store cache key and paths.
    - **Verify:** `ruby -ryaml -e 'YAML.load_file(ARGV[0])' .github/workflows/pipeline.yml`; `rg -n 'ubuntu-latest|macos-15|SCREAMER_CI_PASSPHRASE|SCREAMER_CI_BUNDLE_URL|secrets\\.SCREAMER_CI_PASSPHRASE|self-hosted' .github/workflows/pipeline.yml`; `sh -n tools/ci/seal_ci_inputs.sh`.
    - **Evidence:** the workflow has the two public runners, the secret, the bundle variables, the decrypt/trap, and the self-hosted full check only.

- [x] **Task R3: CI docs for the encrypted asset**
    - **Implements:** FR-020, NFR-005
    - **Modify `docs/reference/ci-parity.md`**: replace the self-hosted runner prerequisites with the public runners, the encrypted asset per platform, the `SCREAMER_CI_PASSPHRASE` secret, the bundle variables, the decrypt/cleanup, the 10.0a and game in the asset, and the fork-PR gate. Keep the sync/async constraints, the cache, the extender, the parity/image-gate/macOS-record rules.
    - **Modify `docs/explanation/dosker-integration.md`**: FR-020 and the Security And Privacy section state the encrypted asset, the secret, the ephemeral game deletion, the fork-PR skip, and the 10.0a stays out of git and inside the asset.
    - **Modify `docs/reference/tooling.md`**: add `tools/ci/seal_ci_inputs.sh` and its usage; state the CI inputs.
    - **Modify `AGENTS.md`**: add the seal helper, the public runners, the secret, the bundle variables, and the project-structure entry.
    - **Modify `README.md`**: state the public runners and the encrypted asset.
    - **Modify `docs/explanation/findings.md`**: under the CI times finding, add the public-runner/encrypted-asset model and the 10.0a inside the asset.
    - **Verify:** `python3 tools/rebuild/docs.py check && sh -n tools/ci/seal_ci_inputs.sh && rg -n 'SCREAMER_CI_PASSPHRASE|SCREAMER_CI_BUNDLE_URL|seal_ci_inputs|ubuntu-latest|macos-15|10.0a' docs/reference/ci-parity.md docs/explanation/dosker-integration.md docs/reference/tooling.md AGENTS.md README.md docs/explanation/findings.md`
    - **Evidence:** the docs describe the public runners, the encrypted asset, the secret, and the 10.0a inside the asset.

- [ ] **Task R4: Recorded values after the owner run**
    - **Implements:** SC-001, SC-002, SC-003
    - **Manual step for the owner:** run `SCREAMER_CI_PASSPHRASE=... sh tools/ci/publish_ci_inputs.sh --linux-bin PATH --macos-bin PATH`. The script seals both assets, publishes them to the `ci-inputs` release, sets the `SCREAMER_CI_PASSPHRASE` secret, and sets the four bundle variables. `--watch` waits for the pushed run and downloads `dosker-parity`.
    - **Then run** the `dosker-linux` job on a push and the `dosker-macos-nightly` job, download the `dosker-parity` and `dosker-macos` artifacts, copy `parity.json` and `macos.json` to `work/ci/`, and apply Task 6.
    - **Verify:** Task 6's Verify.
