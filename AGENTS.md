# AGENTS.md

## Table of Contents

- [Project Overview](#project-overview)
- [Technical Context](#technical-context)
- [Project Structure](#project-structure)
- [Build And Test Commands](#build-and-test-commands)
- [Contribution Instructions](#contribution-instructions)
- [Code Guidelines](#code-guidelines)
    - [System Design](#system-design)
    - [Architecture](#architecture)
    - [Code Quality](#code-quality)
    - [Testing](#testing)
    - [Dependency Management](#dependency-management)
    - [Configuration & Documentation](#configuration--documentation)
    - [Other](#other)

## Project Overview

This project reconstructs the DOS game Screamer (1995) into rebuildable
source code.  The reference artifact is the GOG.com distribution and the
installed game in `~/Documents/Screamer.app`.  Reverse engineers and
developers use the tools and the documentation to recover the program
structure, the data formats, and the behavior.  The project targets the
original DOS platform first and modern platforms later.

## Technical Context

- **Language/Version**: Python 3.14.7 for the tools.  The reconstructed
  game source does not exist yet.  The planned target is C or C++ for
  32-bit DOS with OpenWatcom V2.
- **Primary Dependencies**: the Python standard library and capstone 5.0.9
  (loaded through `ctypes`).  The run-time probe uses DOSBox-X 2026.10.01
  from Homebrew.  The static cross-check uses radare2 6.2.4 from the Nix
  dev shell.  The decompilation uses Ghidra 12.0.4 from the `ghidra` dev
  shell with the `yetmorecode/ghidra-lx-loader` extension.
- **Cross-checks**: the full pipeline compares four identity facts from
  `tools/le.py`, radare2 6.2.4, and Ghidra 12.0.4 with
  `tools/cross_check.py`.  The facts are the entry, the page-0 mapping, the
  `main` function, and the `main` caller.  The check runs in the
  `cross-check` dev shell.
- **Toolchains**: the module rebuild uses the pinned OpenWatcom V2 container
  harness.  The period Watcom C/C++ 10.0a toolchain (the original build
  toolchain, abandonware) runs under DOSBox-X and stays alongside the V2
  harness.  The two harnesses do not replace each other.
- **Storage**: files on disk.  `work/` holds extracted artifacts and
  generated output.  The project uses no database.
- **Testing**: the standard-library `unittest` suite covers the pure logic of
  the rebuild framework.  Each tool is verified against the shipped artifacts
  with the commands in Build And Test Commands.
- **Target Platform**: the tools run on macOS 15.5 on arm64.  The game
  target is 32-bit DOS.
- **Project Type**: CLI tools plus a documentation set.
- **Performance Goals**: N/A.
- **Constraints**: the game uses Watcom C/C++ 32-bit and the DOS/4GW
  extender.  REA does not open the DOS LE executables.  The bundled
  DOSBox 0.74-2 has no debugger, so the run-time probe needs DOSBox-X.
  Large artifacts stay out of git.
- **Scale/Scope**: one game, 56 game files, 4 executables, 3 sound
  drivers, and 1 CD image.

## Project Structure

```text
screamer_re/
├── AGENTS.md                  # this file
├── flake.nix                  # pinned project tools for the Nix dev shell
├── flake.lock                 # the pinned nixpkgs revision
├── README.md                  # landing page: status, layout, quick start
├── task.md                    # the original task definition
├── .githooks/
│   └── pre-commit             # update the status page before every commit
├── .github/workflows/
│   └── pipeline.yml           # CI: the syntax gate, the status page, the Pages deploy, the full check, and the two public Dosker jobs with an encrypted input asset and the image-store cache
├── docs/
│   ├── explanation/
│   │   ├── dosker-integration.md  # DOSker build and run substrate design
│   │   ├── findings.md        # evidence-backed observations and open questions
│   │   ├── roadmap.md         # milestones and next steps
│   │   ├── rebuild-quality-design.md         # rebuild quality improvement design
│   │   ├── rebuild-quality-roadmap.md        # the seven rebuild quality slices
│   │   ├── rebuild-quality-plan-baseline.md  # the truthful verification baseline plan
│   │   └── rebuild-quality-plan-oracle.md    # the reachable extent and symbol-aware oracle plan
│   └── reference/
│       ├── ci-parity.md       # the CI jobs, the runners, the cache, and the expected results
│       ├── distribution.md    # GOG package and installed bundle layout
│       ├── executables.md     # LE header metadata and runtime facts
│       ├── file-formats.md    # observed data formats
│       ├── inventory.md       # game files with sizes and SHA-256 digests
│       ├── program-map.md     # the recovered startup path and functions
│       ├── source-forms.md    # the source-form idiom catalogue
│       └── tooling.md         # tools, commands, host tools, and limits
├── tools/
│   ├── ci/
│   │   ├── seal_ci_inputs.sh  # seal the game, image store, and tools into the encrypted CI asset
│   │   └── publish_ci_inputs.sh # seal, publish, and wire the CI inputs
│   ├── cross_check.py         # compare four identity facts across three tools
│   ├── dosboxx_control.py     # drive the DOSBox-X debugger control socket
│   ├── ghidra/                # Ghidra loader install, decompile, and identity scripts
│   │   ├── identity.sh        # run the identity script or check the Ghidra setup
│   │   ├── LeIdentity.java    # the Ghidra headless identity script
│   │   └── ...                # the loader install and decompile scripts
│   ├── entry_probe.py         # find the program entry in a CPU log
│   ├── export_assets.py       # export the graphics assets as PNG files
│   ├── extract_cd_image.py    # extract the CD data track to a plain ISO
│   ├── gfx_container.py       # list and extract the members of a graphics container
│   ├── inventory.py           # build a file inventory with SHA-256 digests
│   ├── le.py                  # parse an LE image and disassemble x86 code
│   ├── member_probe.py        # hook the container member open at run time
│   ├── pipeline_check.py      # run the pipeline end to end
│   ├── sound_bank.py          # decode the ADLIB- banks, the samples, and the songs
│   ├── rebuild/               # the rebuild framework and the two toolchain harnesses
│   │   ├── store.py            # the function and module record store
│   │   ├── harness.py          # the pinned container and DOSBox-X harness
│   │   ├── dosker.py           # the Dosker CLI client
│   │   ├── dosker_setup.py     # the V2 and 10.0a volumes, the screamer-run:1 image, and the extender reuse
│   │   ├── doskerfiles/        # the four Doskerfile sources: base, v2, 10a, and run
│   │   ├── harness_dos.py      # the period Watcom 10.0a build under DOSBox-X or Dosker
│   │   ├── watcom10_setup.py   # fetch and extract the period Watcom 10.0a toolchain
│   │   ├── run.py              # run the declared checks and print progress
│   │   ├── oracle.py           # compare function bodies with relocations normalized
│   │   ├── diff_module.py      # diff one rebuilt module against the original
│   │   ├── first_difference.py # report the first oracle difference of a non-strict module
│   │   ├── image_compare.py    # compare a rebuilt whole image with the original
│   │   ├── image_plan.py       # the whole-image link plan, build, and coverage
│   │   ├── whole_image.py      # build the rebuilt whole image and its report
│   │   ├── link.json           # the module link order and the unmodeled ranges
│   │   ├── measure_run_parity.py # write the Docker and Dosker parity record
│   │   ├── ci_image_gate.py    # check the whole-image compare and coverage pair
│   │   ├── check_record_run.sh # check a record-run log against the known failure
│   │   ├── schema.py           # validate a record against the contract subset
│   │   ├── view.py             # render the five status-page views
│   │   ├── docs.py             # render the program-map tables
│   │   ├── callgraph.py        # build and check the named call graph
│   │   ├── callgraph.json      # the direct call edges between named records
│   │   ├── triage.py           # triage the records against the provenance evidence
│   │   ├── coverage.py         # report the byte coverage and the provenance counts
│   │   ├── library.py          # index the period libraries and verify their objects
│   │   ├── toolchain.py        # measure the candidate toolchains and write the manifest
│   │   ├── provenance.json     # the provenance evidence document
│   │   ├── library.json        # the link manifest of the verified library records
│   │   ├── toolchain.json      # the toolchain and flag manifest of the measured modules
│   │   ├── contracts/          # the JSON Schema contracts of the records
│   │   ├── functions/          # one record per function, 0x<address>.json
│   │   ├── modules/            # the five hundred and five module recipes
│   │   └── tests/              # the unittest suite of the pure logic
│   └── scripts/               # debugger session scripts (data, not code)
└── work/                       # extracted artifacts and output (not in git)
```

## Build And Test Commands

- **Build**: N/A for the tools.  The tools are plain Python scripts.  The
  module rebuild uses the OpenWatcom V2 container harness and needs Docker:

```sh
python3 tools/rebuild/dosker_setup.py --toolchain PATH --toolchain10 PATH
python3 tools/rebuild/dosker_setup.py --check
python3 tools/rebuild/harness.py build --module free
python3 tools/rebuild/harness.py build --module free --backend dosker
python3 tools/rebuild/harness.py run --module free
python3 tools/rebuild/harness.py run --module free --backend dosker
python3 tools/rebuild/run.py run --function 0x300ec --backend dosker --no-write
python3 tools/rebuild/run.py run --all
python3 tools/rebuild/run.py run --all --skip-unchanged
python3 tools/rebuild/run.py run --all --skip-unchanged --backend dosker --jobs 4 --toolchain-volumes "screamer-watcom-v2-tools,screamer-watcom-v2-tools-1,screamer-watcom-v2-tools-2,screamer-watcom-v2-tools-3"
python3 tools/rebuild/run.py run --all --strict
python3 tools/rebuild/run.py run --all --allow-shape
python3 tools/rebuild/run.py run --recheck-record 0x300ec
python3 tools/rebuild/store.py check
python3 tools/rebuild/whole_image.py --all
python3 tools/rebuild/image_compare.py --original ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE --rebuilt work/rebuild/STARTH.EXE
python3 tools/rebuild/image_plan.py seed
python3 tools/rebuild/image_plan.py seed --check
python3 tools/rebuild/image_plan.py build --check
python3 tools/rebuild/image_plan.py coverage --original ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE --rebuilt work/rebuild/STARTH.EXE
python3 tools/rebuild/whole_image.py --module free --module error_report --module exit --out work/rebuild/STARTH-focused.EXE --report work/rebuild/whole-image-focused.json
python3 tools/rebuild/docs.py render
python3 tools/rebuild/callgraph.py build
python3 tools/rebuild/callgraph.py check
python3 tools/rebuild/view.py html
```

The period build uses the Watcom 10.0a toolchain. The `legacy` value needs
DOSBox-X; the `dosker` value needs Dosker, not Docker:

```sh
python3 tools/rebuild/watcom10_setup.py
python3 tools/rebuild/harness_dos.py build --module free --backend legacy
python3 tools/rebuild/harness_dos.py build --module free --backend dosker
```

- **Test**: run the syntax gate and the tool checks:

```sh
python3 -m py_compile tools/le.py tools/inventory.py tools/extract_cd_image.py tools/dosboxx_control.py tools/entry_probe.py tools/gfx_container.py tools/export_assets.py tools/sound_bank.py tools/member_probe.py tools/cross_check.py tools/rebuild/diff_module.py tools/rebuild/oracle.py tools/rebuild/store.py tools/rebuild/schema.py tools/rebuild/image_compare.py tools/rebuild/image_plan.py tools/rebuild/harness.py tools/rebuild/dosker.py tools/rebuild/dosker_setup.py tools/rebuild/measure_run_parity.py tools/rebuild/ci_image_gate.py tools/rebuild/harness_dos.py tools/rebuild/watcom10_setup.py tools/rebuild/run.py tools/rebuild/view.py tools/rebuild/docs.py tools/rebuild/callgraph.py tools/rebuild/triage.py tools/rebuild/coverage.py tools/rebuild/library.py tools/rebuild/toolchain.py tools/rebuild/first_difference.py tools/rebuild/whole_image.py tools/pipeline_check.py
sh -n tools/rebuild/check_record_run.sh
sh -n tools/ci/seal_ci_inputs.sh
sh -n tools/ci/publish_ci_inputs.sh
python3 tools/le.py info ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE
python3 tools/inventory.py ~/Documents/Screamer.app/Contents/Resources/game
python3 tools/rebuild/triage.py check --original ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE
python3 tools/rebuild/triage.py check --original ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE --from 0x20000 --to 0x30000
python3 tools/rebuild/coverage.py report --original ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE
python3 tools/rebuild/library.py index --out work/rebuild/library-index.json
python3 tools/rebuild/library.py verify --address 0xd1f25 --address 0xc5fe5 --address 0xd429f --address 0x3009b --address 0x4bf64 --address 0x4d32c --address 0xd2008 --original ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE
python3 tools/rebuild/library.py apply --original ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE
python3 tools/rebuild/library.py manifest --out tools/rebuild/library.json
python3 tools/rebuild/library.py check-manifest --manifest tools/rebuild/library.json
python3 tools/rebuild/toolchain.py migrate
python3 tools/rebuild/toolchain.py matrix --module free --dry-run
python3 tools/rebuild/toolchain.py matrix --all --toolchain v2
python3 tools/rebuild/toolchain.py report
python3 tools/rebuild/toolchain.py manifest --report work/rebuild/toolchain-matrix.json
python3 tools/rebuild/toolchain.py check-matrix --manifest tools/rebuild/toolchain.json
python3 tools/rebuild/diff_module.py --original ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE --original-address 0x300ec --original-end 0x300f8 --rebuilt work/rebuild/free.exe --rebuilt-map work/rebuild/free.map --rebuilt-symbol free_
python3 tools/rebuild/diff_module.py --original ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE --original-address 0x300be --rebuilt work/rebuild/exitmod.exe --rebuilt-map work/rebuild/exit.map --rebuilt-symbol exit_
python3 tools/rebuild/diff_module.py --original ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE --original-address 0x300d6 --count 6 --rebuilt work/rebuild/exitmod.exe --rebuilt-map work/rebuild/exit.map --rebuilt-symbol exit_flush_
python3 tools/rebuild/diff_module.py --original ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE --original-address 0x3009b --rebuilt work/rebuild/prtfmod.exe --rebuilt-map work/rebuild/printf.map --rebuilt-symbol printf_
python3 tools/rebuild/diff_module.py --original ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE --original-address 0x8c150 --rebuilt work/rebuild/memmod.exe --rebuilt-map work/rebuild/memcpy.map --rebuilt-symbol memcpy_
python3 tools/rebuild/first_difference.py report --module error_report --out work/rebuild/first-error-report.json
```

The full check runs every stage in the `cross-check` shell.  It needs Docker,
DOSBox-X, a built driver artifact, and the installed Ghidra loader.  It reports
666 checks.  `--skip-cross` skips stage 8 and the tool preflight, so the run
reports 662 checks.  `--skip-runtime` skips stages 5, 6, 7, and 9 and still
runs stage 8, so the run reports 651 checks.  Both flags report 647 checks and
take about 18 minutes.  The whole-image build stales the record fingerprints,
because the module maps hold a build timestamp, so the record stage re-runs
every record.  Stage 11 runs four records in parallel with `--jobs 4`; a build
lock keeps the shared Docker work directory serial, and the behavior runs
overlap.  The full and `--skip-cross` checks take about 57 minutes.
Stage 11 always scores the rebuilt whole image, and the four counts include its
check.  A missing image is a failure, so
`python3 tools/rebuild/whole_image.py --all` runs before the full check:

```sh
nix develop .#cross-check --command sh tools/ghidra/install_loader.sh
python3 tools/rebuild/harness.py build --module driver
nix develop .#cross-check --command python3 tools/rebuild/whole_image.py --all
nix develop .#cross-check --command python3 tools/pipeline_check.py --game-dir ~/Documents/Screamer.app/Contents/Resources/game --record-timeout 7200
nix develop .#cross-check --command python3 tools/pipeline_check.py --game-dir ~/Documents/Screamer.app/Contents/Resources/game --skip-cross --record-timeout 7200
nix develop .#cross-check --command python3 tools/pipeline_check.py --game-dir ~/Documents/Screamer.app/Contents/Resources/game --skip-runtime --record-timeout 7200
python3 tools/pipeline_check.py --game-dir ~/Documents/Screamer.app/Contents/Resources/game --skip-runtime --skip-cross --record-timeout 7200
nix develop .#cross-check --command python3 tools/cross_check.py --original ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE --main 0x10020 --call-site 0xd4364 --work-root work
```

Check the Ghidra setup without a run:

```sh
nix develop .#cross-check --command sh tools/ghidra/install_loader.sh --check
nix develop .#cross-check --command sh tools/ghidra/identity.sh --check
```

- **Decompile**: run the Ghidra decompiler on the functions of interest:

```sh
nix develop .#ghidra --command sh tools/ghidra/install_loader.sh
nix develop .#ghidra --command sh tools/ghidra/decompile.sh 0x10020 0x2ecf8
```

- **Lint**: N/A.  The project configures no linter and no formatter.
  Use `py_compile` as the syntax gate.
- **Run**: run a tool with its documented arguments.  Run the game with:

```sh
open ~/Documents/Screamer.app
```

## Contribution Instructions

- You MUST verify every change with the syntax gate and the tool checks in
  Build And Test Commands.

  Use the following commands:
    - `python3 -m py_compile tools/le.py tools/inventory.py
      tools/extract_cd_image.py tools/dosboxx_control.py tools/entry_probe.py
      tools/gfx_container.py tools/export_assets.py tools/sound_bank.py
      tools/member_probe.py tools/cross_check.py
      tools/rebuild/diff_module.py
      tools/rebuild/oracle.py
      tools/rebuild/store.py tools/rebuild/schema.py
      tools/rebuild/image_compare.py tools/rebuild/image_plan.py tools/rebuild/harness.py
      tools/rebuild/dosker.py tools/rebuild/dosker_setup.py
      tools/rebuild/measure_run_parity.py tools/rebuild/ci_image_gate.py
      tools/rebuild/harness_dos.py tools/rebuild/watcom10_setup.py
      tools/rebuild/run.py tools/rebuild/view.py tools/rebuild/docs.py
      tools/rebuild/callgraph.py tools/rebuild/triage.py
      tools/rebuild/coverage.py tools/rebuild/library.py
      tools/rebuild/toolchain.py tools/rebuild/first_difference.py
      tools/rebuild/whole_image.py
      tools/pipeline_check.py` to check the syntax
    - `python3 tools/le.py info
      ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE` to check the
      LE parser
    - `python3 tools/inventory.py
      ~/Documents/Screamer.app/Contents/Resources/game` to check the inventory
      tool
    - `python3 tools/rebuild/diff_module.py --original
      ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE
      --original-address 0x300ec --original-end 0x300f8 --rebuilt work/rebuild/free.exe --rebuilt-map
      work/rebuild/free.map --rebuilt-symbol free_` to check the module diffs; the
      Build And Test Commands section holds the exit module commands
    - `python3 tools/rebuild/image_compare.py --original
      ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE --rebuilt
      ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE` to check the
      whole-image oracle against itself
    - `nix develop .#cross-check --command python3 tools/rebuild/whole_image.py --all`
      to build the whole image before the full check
    - `python3 tools/pipeline_check.py --game-dir
      ~/Documents/Screamer.app/Contents/Resources/game --record-timeout 7200`
      to check every stage

- You MUST run the changed tool against the shipped artifacts and
  confirm the output.
- You MUST enable the pre-commit hook in a new clone with
  `git config core.hooksPath .githooks`.  The hook regenerates
  `work/rebuild/status.html` before every commit.  The syntax gate, the unit
  suite, and the full check run in CI.
- You MUST record a new finding with its evidence in
  `docs/explanation/findings.md`.
- You MUST update the affected pages under `docs/` when a change affects
  what they describe.
- You MUST update the Project Structure section of `AGENTS.md` when the
  project structure changes.
- You MUST keep large artifacts out of git.  `work/` and `*.pkg` stay
  ignored.  Record a SHA-256 digest instead.
- If a prompt asks for a refactoring or an improvement, capture the
  resulting rule in the relevant Code Guidelines section of `AGENTS.md`.
- After completing a task, you MUST verify the code against the Code
  Guidelines in `AGENTS.md`.

## Code Guidelines

### System Design

- A tool runs and exits.  It holds no long-lived state and starts no
  background process.
- A tool prints its result to stdout and its errors to stderr.
- A tool exits with code 0 on success and a non-zero code on failure.
- A tool validates its inputs early and reports the first error with a clear
  message.
- A tool takes its paths and its addresses from the command line.  It reads
  no hidden configuration.
- A tool does not modify the shipped artifacts.  It writes only under
  `work/` or to an explicit output path.

### Architecture

- Separation of Concerns: each tool handles one aspect.  `le.py` parses and
  disassembles, `inventory.py` hashes, `extract_cd_image.py` converts.
- Single Responsibility Principle: one function has one task, for example
  `LinearExecutable.parse` parses the header and the tables.
- Dependency Direction: the tools depend on the shipped artifacts and on the
  Python standard library.  No module depends on `work/`.
- Explicit Boundaries: the tools expose functions and a command-line
  interface.  A caller does not reach into file parsing internals.
- Data Flow Clarity: data moves from the shipped artifact to the parser to
  the report.  `tools/le.py` follows this path.
- Minimize Coupling, Maximize Cohesion: `tools/le.py` holds all LE
  knowledge.  The other tools do not parse LE headers.
- Make Invalid States Impossible: `tools/le.py` rejects a non-MZ file, a
  non-LE image, and an unmapped address with a clear error.
- Observability Built-in: a tool reports its input path and its result
  counts, for example the page count and the object count.
- Keep It Boring: the tools use the standard library and one
  `ctypes` binding to capstone.
- Shared View Logic: every record element of the status page carries
  `data-key`, `data-address`, `data-name`, `data-module`, `data-status`,
  `data-stale`, and `data-match`. The filter and the selection use these
  attributes, so a new view adds no separate filter or selection code.
- Provenance: a function record holds a `provenance` value from `game`,
  `library`, `compiler_helper`, `not_a_function`, and `data`.  The value is a
  documentation field.  A `data` or `not_a_function` provenance requires the
  `not_a_function` status.
- Library Identity: a library record holds its original object in the
  `library` field.  The object bytes stay out of git.  The record keeps the
  library digest and the object digest instead.
- Module Toolchain: a module recipe holds an optional `toolchain` value,
  `v2` or `watcom10`.  The default is `v2`.  A measured module records its
  best measured toolchain and flags.  A module with no identity record is
  unmeasured and keeps its recipe.
- Source Forms: `docs/reference/source-forms.md` names the source-form
  idioms, and `first_difference.py` classifies the first oracle difference
  with the same names.  The shared names include `register save order`,
  `frame size`, and `instruction count`.  The catalogue sync test checks that
  the page holds every classifier name, so a new idiom name updates both the
  catalogue and the classifier.
- Whole-Image Build: the build keeps the original container and copies the
  exact original internal slot bytes into each rebuilt slot.  A strict padded
  body keeps the original body bytes in `reuse` mode.

Layers:

| Layer | Responsibility | Example |
| --- | --- | --- |
| Tools | parse, extract, and report | `tools/le.py` |
| Store | hold the identity, the status, and the evidence per function | `tools/rebuild/functions/` |
| Documentation | record findings and reference facts | `docs/reference/` |
| Work | hold extracted artifacts and generated output | `work/` |

```text
shipped artifacts -> tools -> stdout / work/ -> docs/
```

A function record lives at `tools/rebuild/functions/0x<address>.json`, and
`store.py` is the only writer.  Every other tool reads and writes a record
through the store.

### Code Quality

- Every tool file starts with a module docstring that holds the purpose
  and the usage.
- Every function carries type hints.  Every file uses
  `from __future__ import annotations`.
- Names: files and functions use `lower_case_with_underscores`, classes
  use `CamelCase`, constants use `UPPER_CASE`.
- An error raises `ValueError` with a clear message, for example
  `raise ValueError("not an MZ image")`.
- A parser returns parsed fields or raises.  It does not print and return
  `None` at the same time.
- The tools import only the standard library and `ctypes`.  Add no import
  without a recorded reason.

### Testing

- The rebuild framework uses the standard-library `unittest` suite under
  `tools/rebuild/tests/`.  Run it with
  `python3 -m unittest discover -s tools/rebuild/tests`.  Every test uses a
  temporary directory, so the suite needs no Docker, no DOSBox-X, and no game
  directory.
- The period harness `harness_dos.py` has a `legacy` default and a `dosker`
  value.  The `dosker` value uses the `screamer-watcom10-tools` volume.  The
  gate compares the identity verdict and the behavior markers, not the
  test-EXE bytes.
- The legacy V2 behavior run copies the DOS/4G 2.01a extender from
  `work/dosker/DOS4GW.EXE` when the image store has it, because the 2.01a
  accepts the V2 test stub; it falls back to the shipped 1.95 extender.
- The CI `dosker-linux` job runs the record checks, the free parity, and the
  image regression on Linux x86_64 on `ubuntu-latest`, and
  `dosker-macos-nightly` runs the record checks on macOS arm64 on `macos-15` at
  03:00 UTC, and on a `macos-nightly*` tag push or a manual dispatch, because
  the schedule fires only from the default branch.  Both decrypt one encrypted release asset per platform with the
  `SCREAMER_CI_PASSPHRASE` repository secret, restore the image store, and
  delete the decrypted game in an `if: always()` step.  Both link the default
  game directory to the decrypted game directory when the two differ, so the
  legacy harness finds the shipped `DOS4GW.EXE`.  The asset holds the game, the
  V2 and 10.0a toolchains, the extender, and the pinned tools; the Linux asset
  also holds the DOSBox-X data, and the job links it at `/usr/share/dosbox-x`,
  installs the DOSBox-X runtime libraries, and sets the SDL dummy video and audio
  drivers.  The Linux job installs capstone 5.0.9 from source, because the
  identity check loads it through `ctypes`, and the parity measure passes each
  log to `check_record_run.sh --allow-failures`, so the known compatibility
  failures do not block the DOSker run.  The owner seals and publishes the
  assets with `tools/ci/publish_ci_inputs.sh`.  A fork pull request gets no
  secret, so the Linux job skips it.  The Linux job writes `work/ci/parity.json`
  with the ratio, and the macOS nightly writes `work/ci/macos.json` with the
  record-run verdict and no ratio.
- The first-difference report (`python3 tools/rebuild/first_difference.py
  report ...`) needs Docker, DOSBox-X, the period toolchain, and the game
  directory, because it builds each selected module.  The pure tests in
  `tools/rebuild/tests/test_first_difference.py` need none of them, because
  they mock the build and the loader.
- The catalogue sync test `test_catalogue_holds_every_idiom_name` reads
  `docs/reference/source-forms.md` and checks every `IDIOMS` name.  The
  companion `test_catalogue_holds_the_known_source_forms` checks the known
  source-form headings.  A new idiom name or a renamed heading updates the
  catalogue before the suite passes.
- The source-form rule keeps C first.  Use assembly only after the exact
  toolchain, flags, and source forms fail, and record the reason.  Leave a
  module `rebuilt` when C is insufficient.  The module outcome rule keeps a
  strict form when the behavior check passes.  Otherwise it keeps the
  `same-shape` form with the higher `instructions_equal`, then the higher
  `bytes_equal`, and records the trait, the measured first difference, and the
  reason.  A recorded non-strict outcome is a pass.
- The full check reports 666 checks in the `cross-check` shell.  `--skip-cross`
  gives 662 checks, `--skip-runtime` gives 651 checks, and both flags give 647
  checks.  The whole-image stage adds one counted check.  `--skip-runtime` still
  runs stage 8.  `--skip-cross` skips stage 8 and the tool preflight.
- The whole-image build `whole_image.py` places the rebuilt module bodies at
  their original addresses, writes `work/rebuild/STARTH.EXE` and
  `work/rebuild/whole-image.json`, and writes no store record.  A module is
  patched when its instruction byte sum equals the record `size`, or when a
  shorter `ret` body keeps the record tail, its instruction count, sizes, and
  fixup slots align, and every absolute operand is relocated.  A strict padded
  body whose byte sum equals the original body and lies below the record size
  keeps the original body bytes in `reuse` mode, and the report counts it as
  `reused`.  A skipped module keeps the original bytes and records the reason.
  The report holds `runnable`, which is true only when the image is
  byte-identical, and the `relocation_incomplete` and `body_differences`
  module lists.  Stage 11 always scores the image and fails when it is missing
  or unreadable.
- Stage 12 checks the store, the seed, the provenance evidence, the library
  link manifest, the toolchain manifest, the program-map tables, the call
  graph, and the status page.  The call graph check needs capstone and the
  original executable.
- A function record holds a `provenance` value from `game`, `library`,
  `compiler_helper`, `not_a_function`, and `data`.  The value is a
  documentation field, so it stays out of the input fingerprint.  A `data` or
  `not_a_function` provenance requires the `not_a_function` status.
- The provenance evidence document `tools/rebuild/provenance.json` names the
  spans and the records whose provenance is not `game`.  `triage.py check`
  proves the evidence, and `triage.py apply` writes it into the records through
  `store.save_record`.  A record needs a `finding`, `file`, or `command` item.
- The analysis count is the `unknown` records with provenance `game`.  The
  progress total and the header count the game function records only.  A
  library or compiler-helper record without a name keeps the `unknown` status
  and stays out of the analysis count.
- `coverage.py report` prints one row per provenance with the record count, the
  unknown count, the byte span, the coverage, and the verified, rebuilt, and
  exact byte split.  The denominator is the code-object virtual size.  The
  status page shows the same provenance panel over the covered byte total.
- `library.py index` walks the OMF records of the three period libraries and
  writes `work/rebuild/library-index.json`.  The direct parser decodes LIDATA
  and LIDATA32, detects the PharLap class `AA` 4-byte fields, reads the
  dictionary size as 512-byte blocks, and masks the object fixup positions in
  the prefix filter.  The parser needs no DOSBox-X and no `wlib`.  The
  byte-decode tests skip when capstone is absent, so the syntax job runs
  without it.
- The library matcher tries the record symbol, the record name with a trailing
  underscore, the record name, and the prefix digest matches, in that order.
  The library identity gate is strict: only `exact-bytes` and
  `exact-relocations` pass, and `--allow-shape` does not relax it.  The gate
  masks the import target identity and still compares the slot offset and
  width.
- A library record holds its original object in the `library` field: `file`,
  `sha256`, `module`, `symbol`, and `object_sha256`.  `library.py manifest`
  writes `tools/rebuild/library.json`, the link manifest of the verified
  library records, and `library.py check-manifest` proves that the manifest
  agrees with the records.  Two identical entries for the same object are
  valid reuse.
- A module recipe holds an optional `toolchain` value from `v2` and
  `watcom10`.  The default is `v2`.  `toolchain.py migrate` writes the
  default into every recipe that has no field.  The module toolchain enters
  the recipe and the result mode, so the stored fingerprint covers it.
- The runner selects the build harness from the module toolchain: the V2
  harness for `v2` and the period harness for `watcom10`.  The behavior
  check always uses the V2 harness, because the period harness has no run
  command.  The selected toolchain enters the result mode and the input
  fingerprint.
- The matrix measures the existing flag set and the five default flag sets
  for each selected toolchain.  It tries `v2` first and `watcom10` second.
  The rank is the match value, then fewer differing bytes, then fewer
  differing instructions, then the earlier candidate.  The rank stays
  bytes-first.  A strict match is preferred but not required.  The merged tree
  added 96 migrated recipes, so the matrix now measures 484 recipes and the
  committed manifest holds 484 rows.
- `toolchain.py manifest` writes the committed manifest
  `tools/rebuild/toolchain.json`.  It holds one row per measured module and
  one `unmeasured` row for a module with an identity record and no measured
  result.  A module with no identity record has no row.  `toolchain.py
  check-matrix` is the stage-12 check, so it runs in CI without Docker or
  DOSBox-X.
- The matrix needs Docker, DOSBox-X, and the period toolchain.  The unit
  suite needs none of them, and the stage-12 check reads the committed
  manifest only.
- The input fingerprint of a library record covers the canonical `library`
  field and the `library.py` tool.  The library mode is
  `store.run_mode(True, False)`, so `--allow-shape` and `--skip-runtime` do not
  change the library fingerprint.
- The identity gate has two modes.  Strict is the default.  The strict gate
  accepts only the byte-identical verdict and the verdict whose differences are
  the link-time addresses.  `--allow-shape` restores the historical gate, which
  also accepts a shape match and a reordered instruction sequence.  `--strict`
  stays accepted and selects the default gate.  A reordered instruction
  sequence and a shape match are diagnostic, not exact.
- The identity check result holds a `match` value: `exact-bytes`,
  `exact-relocations`, `same-shape`, `same-mnemonics`, or `different`.  The
  report holds four buckets: `exact`, `relocation-only`, `shape`, and
  `behavior-only`.  The `same-shape` and `same-mnemonics` matches count in
  `shape`.  The status page shows one counter per bucket and updates the
  counters with the filter.
- A failed build or a failed behavior check demotes the record.  A failed build
  sets `named` when the record has a name, else `unknown`.  A failed behavior
  check sets `matching` when identity passes, else `named` or `unknown`.  The
  failed result stays on the record.  `store.py check` rejects a status that is
  stronger than the stored result supports.
- A behavior run deletes the old output first.  A marker matches a complete
  output line, so an embedded marker does not pass.
- `--skip-unchanged` prints the stored verdict of a record whose inputs are
  unchanged since the previous run.  A stored `fail` prints `FAIL`.  The `run
  --jobs N` option runs N records in parallel only with `--no-write`, and a
  build lock keeps the shared Docker work directory serial.
- `oracle.py` masks every byte that an LE fixup slot controls and every byte
  that encodes a direct branch target.  It compares the remaining bytes in
  instruction order.  An intra-function branch target compares by instruction
  position, and a target outside the body stays masked.  An internal target
  compares by symbol and addend when both sides resolve a symbol.  An imported
  target compares by module and ordinal or name offset.  A relocation-only
  difference passes `--strict`, and a reordered, inserted, or non-relocation
  difference does not.
- `le.read` stitches the LE pages: a zeroed page gives zeros, and a page
  without a file offset stops the read.  `function_body` follows every direct
  jump and loop target inside the bound, and it follows the compiler jump table.
  It does not follow a call target.
- `store.py check` validates every record against `contracts/record.schema.json`
  and every module against `contracts/module.schema.json`, in addition to the
  semantic checks.  The validator uses the standard library only.
- The whole-image build `whole_image.py` is an in-place relocating build.  It
  uses the original `STARTH.EXE` as the container and keeps the stub, the
  header, the data objects, and the library bytes.  It places each rebuilt
  module body at its original address in the original address order of the
  lowest identity record of each module.  The fit rule patches a module when
  the rebuilt instruction byte sum equals the record `size`, or when a shorter
  body ends in `ret` and the record tail stays original.  The
  relocation rule copies the original internal slot bytes.  It rewrites a
  direct relative branch or call from the rebuilt symbol at the target to the
  unique original symbol of the same name.  A duplicate original symbol, a
  missing symbol, a non-internal slot, a width other than 4, an instruction
  misalignment, or a difference outside a rewritten operand skips the module.
  A strict padded body whose byte sum equals the original body and lies below
  the record size keeps the original body bytes in `reuse` mode.  The original
  fixup section stays valid, so the build does not rewrite it.  A record that
  carries
  a `library` field is skipped, so the original library bytes stay in the
  image.  The library manifest `tools/rebuild/library.json` proves the verified
  records.  The whole-image oracle `image_compare.py` compares the
  stub, the header, the resident tables, the fixup section, every object, the
  non-resident name table, and the whole file.  Stage 11 runs it when
  `--rebuilt-image` exists and reports a skip when no whole image is built.
- `image_plan.py` owns the link plan (`link.json`), the best-effort whole-image
  build, and the coverage report.  `seed` derives the module order from the
  lowest record address of each module and the unmodeled ranges from the gaps
  between the module record extents and the data objects.  `build` compiles the
  non-harness sources of the plan on the Dosker V2 volume; a module recipe's
  `<module>_main` source is its stand-alone test harness, so the build excludes
  it.  The batch appends every compile and the link to `BUILD.LOG`, because
  `dosker exec` does not interpret `>` on the command line and the agent returns
  the batch output as one control line; the tool copies the log back on a
  failure.  `coverage` writes `work/rebuild/image_coverage.json` and prints a
  region table with the status `identical`, `different`, `absent`, or
  `unmodeled`.  A gap is a plan gap, so the tool reports it and does not claim a
  pass.
- The run-time clusters have no function record and no behavior check, so they
  do not enter the verified count.  `memory_runtime` holds the heap and memory
  helpers, including `release`; its allocator is a compatibility layer until
  the Watcom nheap is recovered.  `startup_runtime` holds the C startup, DPMI,
  port I/O, process terminator, and cleanup and teardown helpers; most are
  inert compatibility stubs.  `input_runtime` holds the keyboard, joystick,
  and mouse entry points and the input state globals; it is inert too.
  `sound_runtime` holds the sound and music entry points and the sound state
  globals; it is inert as well.  `game_runtime` holds the race flow, menu,
  network, overlay, track, and timer entry points; it is inert as well.
  `physics_runtime` holds the object list, map collision, player and opponent
  steps, traffic links, rotation helpers, and the vehicle state; it is inert as
  well.  `misc_runtime` holds the network race-screen cases, the CD check, the
  menu and loading helpers, the race state steps, the collision cell tests, the
  sound driver setup, and the volume bar; it is inert as well.
  `render_runtime` holds the drawing, palette, sprite, PCX, HUD, camera, panel,
  and view entry points; it is inert as well.  `files_runtime` holds the file
  and stream entry points and the resource and table helpers; it is inert as
  well.  `data_runtime` holds the global data definitions and
  `data_labels_runtime` holds the compiler data labels that the module sources
  address by name, and `compiler_runtime` holds the compiler and run-time
  labels: the C main entry, the two format entry points, the EFG table, the
  profiler pointer, the interrupt-7 handlers, and the DLL startup entry; all
  are compatibility layers as well.  Do not call these modules byte-faithful.  A new run-time module enters the plan only when it is
  listed in `image_plan.RUNTIME_MODULES`, which appends it to the seeded order.
  non-resident name table, and the whole file.  Stage 11 is a score gate: it
  always scores the image, passes on a byte score, and fails when the image is
  missing or unreadable.
- `tools/le.py` is a fingerprint input (`store.TOOL_FILES`).  The helper change
  updates every computed fingerprint, so the next verification run re-verifies
  every record once.  The record files stay unchanged.
- The pre-commit hook regenerates `work/rebuild/status.html`, and the CI
  `status` job regenerates the page into `_site/index.html` and publishes it as
  an artifact.  On a push to `master`, the `deploy` job publishes the packaged
  site to GitHub Pages after the syntax gate.  The page is generated output, so
  it stays out of git.
- The status page progress bar holds two fills on one track.  A legend names
  the fills.  The green verified fill comes first and the red rebuilt fill
  comes second.  The legend swatches are `aria-hidden`, so a screen reader
  announces only the labels.  The filter updates both fills.  `test_view.py`
  checks the two widths, their order, and the legend.
- Verify a tool by running it against the shipped artifacts.
- Record the exact tool command with every new finding in
  `docs/explanation/findings.md`.
- A harness output file name stays within the 8.3 limit (`name.ext`), because
  DOS truncates a longer name and the run check misses the file.  The store's
  module validation rejects a longer name and a redirect target that differs
  from the output.
- Compare a regenerated table with the table in
  `docs/reference/inventory.md` before a commit.
- Confirm every documented command runs before a commit.
- The verification run (`run.py run --all` and stage 11 of the pipeline) must
  skip a record whose inputs are unchanged since the previous run.  The input
  fingerprint of a record covers the module recipe, the module sources, the
  shared harness sources (`chk.asm`, `stack.asm`, `cstart.c`), the record
  fields that steer the checks (including `size`), the participating tools
  (`run.py`, `harness.py`, `diff_module.py`, `store.py`, `le.py`), the original
  image, the built artifacts, the four Doskerfile digests, the setup digests,
  the pinned Dosker version, and the linker map with its `Created on:` line
  normalized.  The fingerprint also covers the strict mode and the module
  toolchain.  It does not cover the runtime mode, so `--skip-runtime` does not
  invalidate a stored result.  The fingerprint lives in the
  `result.fingerprint` of the record, `store.compute_fingerprint` computes it,
  and `run.py --skip-unchanged` uses it.  `pipeline_check.py` verifies the
  stored fingerprint of an unchanged record itself.  A documentation-only
  change to a record (`evidence`, `notes`, `name`, `role`, `confidence`,
  `section`, `implementation`) must not invalidate a result.  The optional
  `implementation` field is `c` or `assembly`; the status page shows `asm` for
  `assembly` and `C` for `c`.
- A non-skip build or behavior result records the evidence line with `backend`,
  `image`, `image_digest`, `engine`, `agent_version`, `exit_code`,
  `duration_s`, `output_sha256`, and, for a run, `extender_digest`.
- A mutation that changes the record addresses must call `sync_extents()`.
  `save_record` marks a new address and `remove_record` marks a deletion, and
  the seed, the command dispatch, and the `atexit` hook call `sync_extents()`,
  so a later migration cannot leave a stale extent.
- A parallel verification run uses one V2 toolchain volume per worker, because
  Dosker attaches a named volume to one container.  `dosker_setup.py
  --workers N` creates the pool, `run.py --jobs N --toolchain-volumes ...`
  assigns one volume per worker, and the build mounts its volume read-only.
  The parent owns the record writes and the log, the worker does not print,
  and the container and host staging names carry a short name digest.  A
  worker holds a per-module lock, because two records of one module share the
  module EXE, the map, and the behavior output.
- The pipeline checks the debugger control port and the inputs before any
  stage.  When another process holds the port (`--port`, default 9876), when
  the game directory or the reference executable is missing, when the reference
  executable does not parse as an LE image, or when the work root cannot be
  created, it prints a clear error and exits with code 2, so a bad input cannot
  surface as a stage failure or a stage 9 bind error.

### Dependency Management

- Pin every dependency version explicitly.  Record the version in the docs.
  `flake.nix` with `flake.lock` pins the Python, capstone, and radare2
  versions.  Run the tools inside `nix develop`.  The `ghidra` dev shell
  pins Ghidra 12.0.4 through a second nixpkgs input, because the LX/LE
  loader extension is released for the 12.0.x series.
- Prefer the Python standard library.  Add a dependency only for
  significant value.
- Use reputable and maintained sources only.  capstone comes from
  Homebrew.
- Minimize the dependency count.  capstone is the only third-party
  dependency.
- Use the latest stable version.  Check the registry before an addition.

**Rationale**: fewer and well-vetted dependencies reduce security,
supply-chain, and maintenance costs.

### Configuration & Documentation

- The tools take their configuration from the command line.  They read no
  environment variable.
- Update `docs/reference/tooling.md` when a tool or a command changes.
- Update `docs/reference/file-formats.md` when a format fact changes.
- Update `docs/explanation/findings.md` when a finding or an open
  question changes.
- A CI job, cache-key, repository-variable, or extender change updates
  `docs/reference/ci-parity.md`.
- Record the SHA-256 digest of every large artifact.  Do not commit the
  artifact.
- Commit no secret.  The distribution holds none.

### Other

- Write all prose in ASD-STE100 Simplified Technical English.
- Separate observations, inferences, and unknowns.  Cite the evidence for
  every claim.
- Record a file format as unknown until a decoder confirms it.
- Keep `work/` disposable.  Regenerate it from the shipped artifacts.
- The period Watcom 10.0a toolchain stays alongside the pinned OpenWatcom V2
  harness.  The two harnesses serve two goals: V2 runs the declared checks, and
  10.0a targets the byte-for-byte match.  Do not replace one with the other.
- Prefer a C implementation.  Add an assembly implementation only when the C
  build cannot reproduce the original bytes, and record the reason in the
  finding and in the record.  Do not convert a module to assembly only to raise
  the verified count; leave it `rebuilt` when C is insufficient.  The FPU and
  math stubs are harness support, not module implementations.
