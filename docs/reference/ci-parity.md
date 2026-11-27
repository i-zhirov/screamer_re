# CI parity

The pipeline holds two Dosker jobs.  The `dosker-linux` job runs the record
checks, the free parity, and the whole-image regression on Linux x86_64.  The
`dosker-macos-nightly` job runs the record checks on macOS arm64.  This page
records the jobs, the runners, the inputs, the event gating, and the expected
results.  The measured values are in `work/ci/parity.json` and
`work/ci/macos.json`.

## Jobs and runners

| Job | Event | Runner | Role |
| --- | --- | --- | --- |
| `syntax` | every event | `ubuntu-latest` | compile every tool, run the unit suite, and check the record-run script |
| `status` | push and pull_request | `ubuntu-latest` | regenerate and publish the status page |
| `pipeline` | push and pull_request, when `SCREAMER_SELF_HOSTED` is `true` | `self-hosted, macOS, screamer-artifacts` | run the full check |
| `deploy` | push to `master` | `ubuntu-latest` | publish the Pages site |
| `dosker-linux` | push and pull_request, when `SCREAMER_SELF_HOSTED` is `true` | `self-hosted, linux, screamer-artifacts` | record checks, free parity, whole-image regression, and the parity record |
| `dosker-macos-nightly` | `schedule`, when `SCREAMER_SELF_HOSTED` is `true` | `self-hosted, macOS, screamer-artifacts` | record checks and the macOS record |

## Schedule and event gating

The schedule is `0 3 * * *` in UTC.

- `syntax` runs on every event.  It is the prerequisite of both Dosker jobs.
- `status`, `pipeline`, and `dosker-linux` run on push and pull_request only.
- `deploy` runs on a push to `master` only.
- On `schedule`, only `syntax` and `dosker-macos-nightly` run.  The nightly
  starts no Pages deploy and no Linux runner work.

## Runner prerequisites

Both jobs need DOSBox-X 2026.10.01 on the runner `PATH`.  The Linux job verifies
it with `dosbox-x --version` and does not install it.  The Docker baseline and
the legacy free run need DOSBox-X.  The macOS job also uses DOSBox-X for the
extender extraction on a cache miss.

| Runner | Prerequisites |
| --- | --- |
| Linux x86_64 | Docker with the pinned V2 image, QEMU/KVM, DOSBox-X 2026.10.01, `mtools`, `curl`, `tar`, `sha256sum`, passwordless `sudo apt-get`, Python 3.14 with capstone 5.0.9, and the V2 and 10.0a toolchain trees |
| macOS arm64 | Dosker 0.1.5 on `PATH`, Homebrew QEMU, DOSBox-X 2026.10.01, `mtools`, Python 3.14 with capstone 5.0.9, and the same toolchain trees |

The Linux job installs `qemu-system-x86` at the repository variable
`SCREAMER_QEMU_VERSION`.  The macOS job uses Homebrew QEMU.  Both jobs verify
`qemu-system-i386 --version`.

## Repository variables

| Variable | Use |
| --- | --- |
| `SCREAMER_SELF_HOSTED` | `true` enables the self-hosted jobs |
| `SCREAMER_GAME_DIR` | the game directory; required on Linux, with a fallback on macOS |
| `SCREAMER_QEMU_VERSION` | the `qemu-system-x86` package version on Linux |
| `DOSKER_RELEASE_URL` | the Dosker release gzip tar; its root holds the executable `dosker` |
| `DOSKER_RELEASE_SHA256` | the SHA-256 digest of the Dosker archive |
| `SCREAMER_TOOLCHAIN_V2` | the OpenWatcom V2 toolchain tree |
| `SCREAMER_TOOLCHAIN10` | the Watcom 10.0a toolchain tree |
| `SCREAMER_DOSKER_AGENT` | the `DOSKER.EXE` agent binary |
| `SCREAMER_FREEDOS_ZIP` | the FreeDOS ZIP |
| `SCREAMER_EXTENDER_URL` | the published 353,668-byte DOS/4G 2.01a extender |
| `SCREAMER_EXTENDER_SHA256` | `87cb2fb20a83adde247e08b2dd98c3001392e7f5cca1faa17277ccd75186b919` |

## The game directory

The Linux job requires `SCREAMER_GAME_DIR`.  It fails with a clear message when
the variable is unset, because it reads the value with
`GAME_DIR="${SCREAMER_GAME_DIR:?set SCREAMER_GAME_DIR}"`.  The macOS job falls
back to `$HOME/Documents/Screamer.app/Contents/Resources/game` when the variable
is unset.

Both jobs create `$HOME/Documents/Screamer.app/Contents/Resources/game` as a
symlink to the game directory when the two differ.  The reason is that
`harness.py` reads the shipped `DOS4GW.EXE` from `store.DEFAULT_ORIGINAL.parent`,
which is that default path.  The link exists before the Docker baseline and the
legacy free run.  The job fails with exit 2 when the default path is a real
directory, so it never replaces a real directory.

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
restored store holds the extender.

## The extender seed and reuse

On a Linux cache miss, the job seeds `work/dosker/DOS4GW.EXE` from
`SCREAMER_EXTENDER_URL` and verifies `SCREAMER_EXTENDER_SHA256`.  Then
`dosker_setup.py` reuses the seeded file, so the extender setup needs no
DOSBox-X.  The record run and the legacy baseline still need the runner's
DOSBox-X 2026.10.01, which the job verifies.  The macOS cache miss extracts the
2.01a from the pinned DOSBox-X.

The reason for the seed is that `extract_extender` pins the macOS DOSBox-X
whole-file SHA-256 and reads the macOS file offset.  A Linux DOSBox-X cannot
match them.  The extender is OS-independent, so the same 353,668-byte file
serves both runners.

The cache invalidation inputs are:

- the Dosker version and the four Doskerfile digests change the key,
- the base image and the toolchain contents need a manual cache deletion,
  because the key covers neither.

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

The expected result is the summary with `0 skip`, only the
`0x10978 error_report` failure, and a ratio at most 2.0.  The threshold is
`dosker_s <= 2.0 * docker_s`.  The Linux job measures the Docker baseline and
the Dosker run, then writes `work/ci/parity.json`.  `check_record_run.sh OUTPUT
EXIT_CODE` checks a log against the known failure.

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

## Recorded value sources

The values come from the first `dosker-linux` run and the `dosker-parity`
artifact.  They are not in this page before that run.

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
