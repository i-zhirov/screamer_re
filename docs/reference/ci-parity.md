# CI parity

The pipeline holds two Dosker jobs.  The `dosker-linux` job runs the record
checks, the free parity, and the whole-image regression on Linux x86_64.  The
`dosker-macos-nightly` job runs the record checks on macOS arm64.  Both run on
public GitHub runners and decrypt one encrypted release asset per platform.
This page records the jobs, the runners, the encrypted inputs, the cache, the
event gating, and the expected results.  The measured values are in
`work/ci/parity.json` and `work/ci/macos.json`.

## Jobs and runners

| Job | Event | Runner | Role |
| --- | --- | --- | --- |
| `syntax` | every event | `ubuntu-latest` | compile every tool, run the unit suite, and check the record-run and seal scripts |
| `status` | push and pull_request | `ubuntu-latest` | regenerate and publish the status page |
| `pipeline` | push and pull_request, when `SCREAMER_SELF_HOSTED` is `true` | `self-hosted, macOS, screamer-artifacts` | run the full check |
| `deploy` | push to `master` | `ubuntu-latest` | publish the Pages site |
| `dosker-linux` | push and a same-repository pull_request | `ubuntu-latest` | record checks, free parity, whole-image regression, and the parity record |
| `dosker-macos-nightly` | `schedule`, `workflow_dispatch`, and a `macos-nightly*` tag push | `macos-15` | record checks and the macOS record |

## Schedule and event gating

The schedule is `0 3 * * *` in UTC.  GitHub runs a scheduled workflow only from
the default branch, so the nightly fires only after the workflow reaches
`master`.  Before that merge, a `workflow_dispatch` run or a push of a tag whose
name starts with `macos-nightly` runs the macOS job from the branch commit.  The
tag trigger and the manual trigger exist to produce the macOS record without a
merge.

- `syntax` runs on every event.  It is the prerequisite of the two Dosker jobs.
- `status`, `pipeline`, and `dosker-linux` run on push and pull_request only.
- `deploy` runs on a push to `master` only.
- On `schedule`, `workflow_dispatch`, and a `macos-nightly*` tag push, only
  `syntax` and `dosker-macos-nightly` run.  The nightly starts no Pages deploy
  and no Linux job.
- The macOS record check uses `check_record_run.sh --allow-failures`, because
  the compatibility baseline reports the known identity failures.  The summary
  and the exit code still gate the record.
- `dosker-linux` also runs on a same-repository pull_request.  A fork
  pull_request skips it, because a fork gets no secret, and the job cannot
  decrypt the inputs.  The gate is
  `github.event_name == 'push' || (github.event_name == 'pull_request' &&
  github.event.pull_request.head.repo.full_name == github.repository)`.

## Encrypted input asset

The game, the V2 and 10.0a toolchains, and the pinned tools are one encrypted
release asset per platform.  The asset keeps them out of git and out of a public
artifact.  The 10.0a toolchain is inside the asset.

- **Secret**: `SCREAMER_CI_PASSPHRASE`.  The workflow reads it only in the
  decrypt step through `${{ secrets.SCREAMER_CI_PASSPHRASE }}`.  It never
  prints the passphrase and never writes it to a file.
- **Asset layout**: `game/STARTH.EXE`, `game/DOS4GW.EXE`, `dosker/root/` (the
  prepared image store), `dosker/setup.json`, `dosker/DOS4GW.EXE`, and
  `bin/dosker`.  The Linux asset also holds `bin/dosbox-x` and
  `bin/share/dosbox-x` (the DOSBox-X data); the macOS asset does not, because the
  asset already holds the extender.
- **Encryption**: `openssl enc -aes-256-cbc -pbkdf2 -salt -iter 200000`; the
  decrypt uses the same `-iter 200000`.  The owner seals the asset with
  `tools/ci/seal_ci_inputs.sh`.
- **Decrypt**: the step downloads the asset, checks its SHA-256, decrypts it to
  `$RUNNER_TEMP/inputs.tar.gz`, and extracts it to `$RUNNER_TEMP/ci`.
- **Image store**: on a cache miss the job copies `dosker/root`,
  `dosker/setup.json`, and `dosker/DOS4GW.EXE` to `work/dosker`.
- **Game**: the job keeps the game at `$RUNNER_TEMP/ci/game`, writes
  `GAME_DIR` to `$GITHUB_ENV`, and deletes `$RUNNER_TEMP/ci` in an
  `if: always()` step.
- **Tools**: the job adds `$RUNNER_TEMP/ci/bin` to `PATH`, makes the two
  binaries executable, and links `bin/share/dosbox-x` at `/usr/share/dosbox-x`.
  The Linux job runs DOSBox-X with `SDL_VIDEODRIVER=dummy` and
  `SDL_AUDIODRIVER=dummy`, because the runner is headless.  It also installs the
  DOSBox-X runtime libraries: `libfluidsynth3`, `libslirp0`, `libsdl2`,
  `libsdl2-net`, `libncursesw6`, `libfreetype6`, `libpng16`, `libx11`, and
  `libxrandr`.  It builds the pinned capstone 5.0.9 shared library from the
  release source tarball, checks the tarball SHA-256, installs it in
  `/usr/local/lib`, and runs `ldconfig`, because `le.py` loads capstone through
  `ctypes` for the identity check.
- **Artifacts**: the workflow uploads only `work/ci/parity.json` and
  `work/rebuild/image_coverage.json`, or `work/ci/macos.json`.  It also uploads
  the `docker.txt` and `dosker.txt` run logs, the `run-*.log` record log, and
  `work/rebuild/game_main.map` when the measure step fails, so a rejected run is
  diagnosable.  The game and the toolchain never go in an
  artifact.

## Seal and publish

`tools/ci/publish_ci_inputs.sh` automates the owner steps:

```sh
SCREAMER_CI_PASSPHRASE=... sh tools/ci/publish_ci_inputs.sh \
  --linux-bin PATH --macos-bin PATH
```

Each `--linux-bin` and `--macos-bin` directory holds the platform `dosker`.
The Linux directory also holds `dosbox-x` and the DOSBox-X data as
`share/dosbox-x`.  The script seals both assets with `seal_ci_inputs.sh`, creates or
updates the `ci-inputs` release, sets `SCREAMER_CI_PASSPHRASE`, and sets the
four bundle variables.  It prints the trigger.  `--dry-run` prints the plan and
writes nothing.  `--watch` waits for a pushed pipeline run with the current
`HEAD`, watches it, and downloads the `dosker-parity` artifact to `work/ci`.
The passphrase is never printed.

## Runner prerequisites

Both jobs use a public runner.  Python 3.14 comes from `actions/setup-python`.
The pinned Dosker comes from the asset.  The Linux asset also holds DOSBox-X.

| Runner | Prerequisites |
| --- | --- |
| `ubuntu-latest` | Docker, passwordless `sudo apt-get`, `openssl`, `curl`, `tar`, `sha256sum`, `make`, a C compiler; the job installs `qemu-system-x86`, `mtools`, the DOSBox-X runtime libraries, and capstone 5.0.9 |
| `macos-15` (arm64) | Homebrew, `openssl`, `curl`, `tar`, `shasum`, `make`, a C compiler; the job installs `qemu` and `mtools` with Homebrew and builds capstone 5.0.9 from source |

The Linux job installs `qemu-system-x86` at the repository variable
`SCREAMER_QEMU_VERSION` when it is set, and the package default when it is not.
The macOS job uses Homebrew QEMU.  Both jobs verify `qemu-system-i386 --version`.

The full-check `pipeline` job stays on the `self-hosted, macOS,
screamer-artifacts` runner, because it needs the full game, Nix, and the Ghidra
loader.

## Repository secret and variables

| Name | Kind | Use |
| --- | --- | --- |
| `SCREAMER_CI_PASSPHRASE` | secret | the decryption passphrase for both assets |
| `SCREAMER_CI_BUNDLE_URL` | variable | the Linux asset URL |
| `SCREAMER_CI_BUNDLE_SHA256` | variable | the Linux asset SHA-256 |
| `SCREAMER_CI_BUNDLE_URL_MACOS` | variable | the macOS asset URL |
| `SCREAMER_CI_BUNDLE_SHA256_MACOS` | variable | the macOS asset SHA-256 |
| `SCREAMER_QEMU_VERSION` | variable, optional | the `qemu-system-x86` package version on Linux |
| `SCREAMER_SELF_HOSTED` | variable | `true` enables the full-check `pipeline` job |
| `SCREAMER_GAME_DIR` | variable | the game directory for the full-check `pipeline` job only |

## The game directory

The decrypt step writes `GAME_DIR=$RUNNER_TEMP/ci/game` to `$GITHUB_ENV`.  Both
jobs create `$HOME/Documents/Screamer.app/Contents/Resources/game` as a symlink
to the game directory when the two differ.  The reason is that `harness.py`
reads the shipped `DOS4GW.EXE` from `store.DEFAULT_ORIGINAL.parent`, which is
that default path.  The link exists before the Docker baseline and the legacy
free run.  The job fails with exit 2 when the default path is a real directory,
so it never replaces a real directory.

## The image-store cache

Both jobs restore the image store with `actions/cache@v4`.  The cache paths are:

- `work/dosker/root`
- `work/dosker/setup.json`
- `work/dosker/DOS4GW.EXE`

The key is:

```text
dosker-${{ runner.os }}-0.1.5-${{ hashFiles('tools/rebuild/doskerfiles/base.Doskerfile', 'tools/rebuild/doskerfiles/v2.Doskerfile', 'tools/rebuild/doskerfiles/10a.Doskerfile', 'tools/rebuild/doskerfiles/run.Doskerfile') }}
```

The restore prefix is `dosker-${{ runner.os }}-0.1.5-`.  The key covers the OS,
the Dosker version, and the four Doskerfile digests.  On a cache hit the
restored store holds the extender.  On a cache miss the decrypt step copies the
image store, the setup record, and the extender from the asset.  The cache stays
after the job; the game does not.

The cache invalidation inputs are:

- the Dosker version and the four Doskerfile digests change the key,
- the base image and the toolchain contents need a manual cache deletion,
  because the key covers neither.

## The extender

The asset holds the OS-independent DOS/4G 2.01a extender as
`dosker/DOS4GW.EXE`: 353,668 bytes, SHA-256
`87cb2fb20a83adde247e08b2dd98c3001392e7f5cca1faa17277ccd75186b919`.
`dosker_setup.py` reuses the pre-placed file, so the extender setup needs no
DOSBox-X.  The record run and the legacy baseline still need the pinned
DOSBox-X from the asset.

## Checks and expected results

### SC-001: the free build parity

```sh
python3 tools/rebuild/harness.py build --module free --backend dosker
python3 tools/rebuild/harness.py build --module free --backend legacy
python3 tools/rebuild/diff_module.py --original "$GAME_DIR/STARTH.EXE" --original-address 0x300ec --rebuilt work/rebuild/free.exe --rebuilt-map work/rebuild/free.map --rebuilt-symbol free_
```

The expected result is the same `verdict:` line for the Dosker build and the
legacy build.

### SC-002: the free run parity

```sh
python3 tools/rebuild/harness.py run --module free --backend dosker
python3 tools/rebuild/harness.py run --module free --backend legacy
```

The expected result is the `ran free: N markers found` line.  The comparison
covers only the marker count, with
`grep -o '^ran free: [0-9]* markers found'`.  The Dosker line appends
`, exit N`, so a strict diff of the whole line always differs.

### SC-003: the record run

```sh
python3 tools/rebuild/run.py run --all --skip-unchanged --backend dosker --original "$GAME_DIR/STARTH.EXE"
```

The full verification expects the summary with the expected skip records and
only the `0x10978 error_report` failure.  The parity threshold is
`dosker_s <= 2.0 * docker_s`.  The Linux job measures the Docker baseline and
the Dosker run, then writes `work/ci/parity.json`.  `check_record_run.sh OUTPUT
EXIT_CODE` checks a log against the known failure.  Its `--allow-failures` mode
accepts every FAIL line; the parity measure uses it because the compatibility
baseline reports the known identity failures.  The summary line and the exit
code 0 or 1 still gate each run.

### SC-004: out of scope

SC-004 is out of scope for this work.  Slice 5 updates it.  `AGENTS.md` holds
the current full-check count.

### SC-005: the whole-image regression

```sh
python3 tools/rebuild/image_compare.py --coverage --original "$GAME_DIR/STARTH.EXE" --rebuilt work/rebuild/STARTH.EXE
python3 tools/rebuild/image_plan.py coverage --original "$GAME_DIR/STARTH.EXE" --rebuilt work/rebuild/STARTH.EXE
python3 tools/rebuild/ci_image_gate.py --compare-code "$compare_code" --coverage work/rebuild/image_coverage.json
```

`image_plan.py coverage` prints the same table, because it calls
`image_compare.coverage_images` and `image_compare.print_coverage`.  It writes
`work/rebuild/image_coverage.json` for the gate.  The expected result is the
coverage verdict `unmodeled` and the gate verdict `known-gap`.  The gate accepts
only a compare exit 1.  A coverage verdict `different`, a coverage verdict
`absent`, or a compare exit 2 is an error.

## Recorded results

| Check | Host | Date | Command | Result | Evidence |
| --- | --- | --- | --- | --- | --- |
| Docker and DOSker parity | `linux-x86_64` | 2026-12-01 | `run.py run --all --skip-unchanged` | `docker_s` 3298.0, `dosker_s` 5221.0, `ratio` 1.583, `verdict` `pass`, `qemu` 10.2.1 | `dosker-parity` artifact of run `46514675914`, `work/ci/parity.json` |
| macOS record run | `macos-arm64` | 2026-12-03 | `run.py run --all --skip-unchanged --backend dosker` | `verdict` `pass`, `dosker` 0.1.5, `qemu` 11.1.3 | `dosker-macos` artifact of run `47080505332` on `master`, `work/ci/macos.json` |

## Recorded value sources

The values come from the first `dosker-linux` run and the `dosker-parity`
artifact.  The table maps each field to its source.

| Value | Source in `work/ci/parity.json` |
| --- | --- |
| `host` | `.host` |
| `command` | `.command` |
| `docker_s` | `.docker_s` |
| `dosker_s` | `.dosker_s` |
| `ratio` | `.ratio` |
| `verdict` | `.verdict` |
| `qemu` | `.qemu` |

`verdict` is `pass` when `dosker_s <= 2.0 * docker_s`.

The macOS sources are `host`, `dosker`, `qemu`, and `verdict` in
`work/ci/macos.json`.  The macOS record holds no ratio.  A value from another
host is not a record.
