# Screamer Reverse Engineering

This project reconstructs the DOS game Screamer (1995) into rebuildable
source code.  The reference artifact is the GOG.com distribution for macOS.
The first target is the original DOS platform.  Later targets are modern
platforms, starting with the current host (macOS on arm64).

## Status

Initial reconnaissance is complete.  The project has:

- a documented inventory of the distribution and the installed game,
- a parser and disassembler for the DOS/4GW linear executables (`tools/le.py`),
- a CD image extractor (`tools/extract_cd_image.py`),
- an inventory generator (`tools/inventory.py`),
- a rebuild store with one record per function and its status
  (`tools/rebuild/store.py`),
- a check runner that builds and tests the declared checks
  (`tools/rebuild/run.py`),
- a strict identity gate by default and a whole-image oracle
  (`--allow-shape` restores the historical gate, `tools/rebuild/oracle.py`,
  and `tools/rebuild/image_compare.py`),
- a self-contained status page of the store (`tools/rebuild/view.py`), published
  to GitHub Pages at <https://i-zhirov.github.io/screamer_re/>,
- a generated program map with a drift check (`tools/rebuild/docs.py`),
- a named call graph with a drift check (`tools/rebuild/callgraph.py`),
- a provenance value on every function record, a triage evidence document, and
  a byte-coverage report (`tools/rebuild/triage.py` and
  `tools/rebuild/coverage.py`),
- a library object index, a strict library identity check, and a link manifest
  for the whole-image build (`tools/rebuild/library.py`),
- a toolchain matrix that records the best measured compiler and flags for each
  module (`tools/rebuild/toolchain.py`),
- decoders for the graphics assets and the sound formats,
- an investigation log with evidence and open questions.

Reconstructed module sources exist under `tools/rebuild/`.  The tree holds 505
module recipes.  One hundred and seventy-four records match the original byte for
byte: one hundred and forty-two verified library objects, three compiler
helpers, and twenty-nine game functions.  The rebuilt modules hold a recorded
difference or a shape match.  The full whole-image build writes
`work/rebuild/STARTH.EXE` and scores 1034923 of 1034923 bytes equal.  The build
has two row modes: `write` patches a fitted body with the exact original slot
bytes, and `reuse` keeps the original body bytes of a strict padded body.

## Repository layout

```text
AGENTS.md   conventions for AI agents
docs/       project documentation
  explanation/  findings and roadmap
  reference/    distribution, inventory, formats, executables, tooling
tools/      analysis tools
work/       extracted artifacts and generated output (not in git)
task.md     the original task definition
```

## Quick start

The game runs on the host through the installed GOG bundle:

```sh
open ~/Documents/Screamer.app
```

The bundle carries a universal DOSBox binary.  On Apple silicon it runs
through Rosetta 2.

Inspect a DOS/4GW linear executable:

```sh
python3 tools/le.py info ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE
python3 tools/le.py map  ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE 0x300f8
python3 tools/le.py disasm ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE 0x300f8
python3 tools/le.py calls ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE 0x300f8
python3 tools/le.py tree  ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE 0x300f8
python3 tools/le.py targets ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE 0x10020 0x300be
```

Run the strict byte gate and the whole-image oracle:

```sh
python3 tools/rebuild/run.py run --all
python3 tools/rebuild/run.py run --all --allow-shape
python3 tools/rebuild/run.py run --recheck-record 0x300ec
python3 tools/rebuild/whole_image.py --all
python3 tools/rebuild/image_compare.py \
  --original ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE \
  --rebuilt work/rebuild/STARTH.EXE
```

Find the program entry at run time.  The tool needs DOSBox-X:

```sh
python3 tools/entry_probe.py \
  --game-dir ~/Documents/Screamer.app/Contents/Resources/game
```

Extract the data track of the CD image:

```sh
python3 tools/extract_cd_image.py \
  ~/Documents/Screamer.app/Contents/Resources/game/SCREAM.DAT \
  work/screamer_data_track.iso
```

Build a file inventory with SHA-256 digests:

```sh
python3 tools/inventory.py \
  ~/Documents/Screamer.app/Contents/Resources/game
```

Run the full pipeline end to end.  The check needs Docker, DOSBox-X, a built
driver artifact, and the installed Ghidra loader.  The whole-image build stales
the record fingerprints, because the module maps hold a build timestamp, so the
record stage re-runs every record.  The run takes about 65 minutes:

```sh
python3 tools/rebuild/harness.py build --module driver
python3 tools/rebuild/whole_image.py --all
nix develop .#cross-check --command python3 tools/pipeline_check.py \
  --game-dir ~/Documents/Screamer.app/Contents/Resources/game \
  --record-timeout 7200
```

Run the three-tool cross-check alone.  It prints four fact lines and writes the
raw tool output under `work/cross-check/`:

```sh
nix develop .#cross-check --command python3 tools/cross_check.py \
  --original ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE \
  --main 0x10020 --call-site 0xd4364 --work-root work
```

## Development environment

The project tools run inside a Nix shell:

```sh
nix develop
r2 -v
```

`flake.nix` and `flake.lock` pin Python, capstone, and radare2.  DOSBox-X comes
from Homebrew.  The `ghidra` shell carries Ghidra with the LX/LE loader:

```sh
nix develop .#ghidra --command sh tools/ghidra/install_loader.sh
nix develop .#ghidra --command sh tools/ghidra/decompile.sh 0x10020 0x2ecf8
```

The `cross-check` shell carries Python, capstone, radare2, Ghidra, `curl`,
and `unzip`.  The full check runs there.  Install the loader once per user:

```sh
nix develop .#cross-check --command sh tools/ghidra/install_loader.sh
```

## Checks

The full check runs every stage in the `cross-check` shell and reports
666 checks.  `--skip-cross` skips stage 8 and the tool preflight, so the run
reports 662 checks.  `--skip-runtime` skips stages 5, 6, 7, and 9 and still
runs stage 8, so the run reports 651 checks.  Both flags report 647 checks.
The record run skips a record whose input fingerprint still matches its
recorded result, so after one full run the record run takes only the hashing
time for the unchanged modules.  Strict is the default identity gate: the
relocation-aware oracle normalizes the link-time addresses, compares an
intra-function branch target by instruction position, masks an outside target,
and compares an internal target by symbol, so `free` and `exit` pass, and a
reordered or shape-only match fails.
`--allow-shape` restores the historical gate, which accepts a shape match and a
reordered sequence.  `--recheck-record ADDR`
forces one fresh run and prints the full check output.  `store.py check`
validates every record and module against the JSON Schema contracts.  Stage 11
also runs the whole-image oracle when `--rebuilt-image` exists, and reports a
skip when no whole image is built.  CI runs the syntax gate and the unit suite
on every push and pull request.  The full check runs on a self-hosted macOS
runner.  The `dosker-linux` job runs the Dosker record checks, the free parity,
and the whole-image regression on `ubuntu-latest`, and `dosker-macos-nightly`
runs the Dosker record checks on `macos-14` at 03:00 UTC.  Both decrypt one
encrypted release asset per platform with the `SCREAMER_CI_PASSPHRASE`
repository secret, and both delete the decrypted game after the job.  The
[CI parity](docs/reference/ci-parity.md) page records the jobs, the asset, the
cache, and the repository variables.
always scores the rebuilt whole image and fails when it is missing or unreadable.
It passes on a byte score.  Run `python3 tools/rebuild/whole_image.py --all`
before the full check.  CI runs the syntax gate and the unit suite
on every push and pull request, and the full check on a self-hosted runner.
The pre-commit hook regenerates the status page; enable the hooks once per clone:

```sh
git config core.hooksPath .githooks
```

On a push to `master`, the `status` job packages the page for GitHub Pages, and
the `deploy` job runs after the syntax gate.  Pull requests upload the
`rebuild-status` artifact but do not deploy.  The published page is
<https://i-zhirov.github.io/screamer_re/>.  The Pages source is
`GitHub Actions` in the repository settings.

The full check needs the game directory, DOSBox-X, and the installed Ghidra
loader.  Set `SCREAMER_GAME_DIR` to use another game directory.

GitHub Actions runs the syntax gate on every push and pull request.  The full
check runs on a self-hosted runner that holds the game, DOSBox-X, Nix, and the
loader.  Register the runner with the labels `macOS` and `screamer-artifacts`,
and set the repository variable `SCREAMER_SELF_HOSTED` to `true` to enable that
job.  The two Dosker jobs run on the public `ubuntu-latest` and `macos-14`
runners.  They decrypt one encrypted release asset per platform with the
`SCREAMER_CI_PASSPHRASE` repository secret, restore the image store with
`actions/cache@v4`, and link the default game directory to the decrypted game
directory when the two differ.  Create and publish the assets with
`tools/ci/publish_ci_inputs.sh`; the assets hold the game, the V2 and 10.0a
toolchains, the extender, and the pinned tools.  The Linux job writes
`work/ci/parity.json`; the nightly writes `work/ci/macos.json`.  The
[CI parity](docs/reference/ci-parity.md) page lists the runners, the asset, the
cache, the secret, and the variables.

## Documentation

- [Findings](docs/explanation/findings.md) — evidence-backed observations
  and open questions.
- [Roadmap](docs/explanation/roadmap.md) — milestones and the
  reconstruction plan.
- [Distribution](docs/reference/distribution.md) — GOG package and
  installed bundle layout.
- [Inventory](docs/reference/inventory.md) — game files with sizes and
  SHA-256 digests.
- [Executables](docs/reference/executables.md) — linear executable
  metadata.
- [Program map](docs/reference/program-map.md) — the recovered startup
  path and the program functions.
- [Source forms](docs/reference/source-forms.md) — the source-form idiom catalogue.
- [File formats](docs/reference/file-formats.md) — observed data formats.
- [Tooling](docs/reference/tooling.md) — tools, commands, and limits.
