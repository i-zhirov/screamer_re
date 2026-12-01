# Tooling

## Project tools

| Tool | Purpose |
| --- | --- |
| `tools/le.py` | parse an LE image and disassemble x86 code |
| `tools/extract_cd_image.py` | extract the data track of the CD image |
| `tools/inventory.py` | build a file inventory with SHA-256 digests |
| `tools/dosboxx_control.py` | drive the DOSBox-X debugger over its control socket |
| `tools/entry_probe.py` | find the program entry in a DOSBox-X instruction log |
| `tools/cross_check.py` | compare four identity facts across `le.py`, radare2, and Ghidra |
| `tools/pipeline_check.py` | run the pipeline end to end and check the stages agree |
| `tools/gfx_container.py` | list and extract the members of a graphics container |
| `tools/export_assets.py` | export the graphics assets as PNG files |
| `tools/sound_bank.py` | decode the sound formats: the banks, the samples, and the songs |
| `tools/member_probe.py` | hook the container member open and report the member names |
| `tools/rebuild/measure_run_parity.py` | write the Docker and Dosker parity record; exits 0 for a pass, 1 for a ratio above the limit, 2 for a bad input |
| `tools/rebuild/ci_image_gate.py` | check the whole-image compare and coverage pair; exits 0 for the known gap, 1 for a false pass or an error |
| `tools/rebuild/check_record_run.sh` | check a record-run log against the known failure; exits 0 for an acceptable run, 1 for an unacceptable run, 2 for a usage error |
| `tools/ci/seal_ci_inputs.sh` | seal the game, image store, extender, and pinned tools into one AES-256 encrypted asset for CI; prints the output path and the SHA-256 |
| `tools/ci/publish_ci_inputs.sh` | seal both platform assets, publish them to a release, set the passphrase secret and the four bundle variables, and optionally watch the run and download the parity artifact |
| `tools/ghidra/install_loader.sh` | install or check the LX/LE loader in Ghidra |
| `tools/ghidra/identity.sh` | run the Ghidra identity script or check the Ghidra setup |
| `tools/ghidra/LeIdentity.java` | the Ghidra headless identity script |
| `tools/ghidra/decompile.sh` | decompile functions by address with Ghidra |
| `tools/ghidra/DecompileFunctions.java` | the Ghidra headless decompile script |
| `tools/ghidra/FindReferences.java` | the Ghidra headless reference listing script |

### `tools/le.py`

The tool parses the MZ stub, the LE image header, the object table, and the
object page table.  It reports the header metadata, the objects, the entry
point, and the mapping from a linear address to a file offset.  The mapping
follows the LE page table, so the last page ends at the end of the file.

`LinearExecutable.read` stitches a run of bytes across the object pages.  A
zeroed page gives zeros.  A page without a file offset stops the read and keeps
the collected bytes.  The start address must be mapped.

The disassembly uses the capstone shared library through ctypes.  The tool
looks for the library in these paths:

- `/opt/homebrew/lib/libcapstone.5.dylib`
- `/opt/homebrew/lib/libcapstone.dylib`
- `/usr/local/lib/libcapstone.5.dylib`
- `/usr/local/lib/libcapstone.dylib`

```sh
python3 tools/le.py info   <file>
python3 tools/le.py map    <file> <linear-address>
python3 tools/le.py disasm <file> <linear-address> [--count N]
python3 tools/le.py calls  <file> <linear-address> [--max N]
python3 tools/le.py tree   <file> <linear-address> [--depth N] [--max-nodes N]
python3 tools/le.py funcs  <file> [--from ADDR] [--to ADDR] [--limit N]
python3 tools/le.py near   <file> <linear-address>
python3 tools/le.py targets <file> <linear-address> [<linear-address> ...] [--max N]
```

The `calls` command decodes one function body from its start and lists the call
sites.  A leading unconditional jump is followed, because the linker puts a jump
over
the run-time banner string at the entry point.  The `tree` command follows the
call
targets recursively.  The `funcs` command lists the candidate function starts
from
the Watcom prologue `push ebp; mov ebp, esp`.  It matches both encodings,
`55 89 e5` and `55 8b ec`.  The `near` command prints the candidate function
start nearest below an address.  The `targets` command lists every direct call
target reachable from the given roots.  A call target is a function entry even
when the function has no frame, so the store seed adds the targets of the
verified and rebuilt roots as candidates.

`function_body` decodes the reachable extent of a function.  The bound is the
half-open range `[address, end)`.  `end` is the argument when given, else the
next candidate function start, else the end of the object.  The walk follows
every direct jump and loop target inside the bound.  It does not follow a call
target.  A block stops at a terminator, at an address already in the body, at
the bound, and after an unconditional jump, so the code after a `ret` stays out.
A leading unconditional jump is kept and followed, because the linker puts a
jump over the run-time banner string at the entry point.  An indirect
unconditional jump follows the compiler jump table when the nearest preceding
`cmp` gives the entry count.  Duplicate instructions are removed, and the walk
stops after `--max` instructions.  An indirect call has no static target.  See
[Program map](program-map.md) for the recovered structure.

### `tools/extract_cd_image.py`

The tool reads the CUE sheet, keeps the data track, and writes a plain ISO
9660 image with 2048-byte sectors.  It strips the 16-byte sync and header
and the 288-byte EDC/ECC tail of each 2352-byte sector.

```sh
python3 tools/extract_cd_image.py <cue-file> <output-iso>
```

Mount the result with `hdiutil`:

```sh
mkdir -p work/mnt
hdiutil attach -readonly -nobrowse -mountpoint work/mnt work/screamer_data_track.iso
hdiutil detach work/mnt
```

### `tools/inventory.py`

The tool prints a Markdown table with path, size, SHA-256 digest, and a
coarse role for each file.

```sh
python3 tools/inventory.py <directory> [--title TITLE]
```

## gfx_container.py

`tools/gfx_container.py` lists and extracts the members of a Screamer graphics
container.  It parses the directory at the end of the file and reports the
member
names, offsets, sizes, end offsets, and flags.  The same container shape serves
the sound bank `DATA/SOUND.DAT`, whose 92 members are named `<name>.RAW`.

```sh
python3 tools/gfx_container.py info GFX/GAME.DAT
python3 tools/gfx_container.py info DATA/SOUND.DAT
python3 tools/gfx_container.py member DATA/SOUND.DAT CRY.RAW --out work/cry.raw
python3 tools/gfx_container.py member GFX/GAME.DAT GAMEL.SPR --out work/gamel.spr
python3 tools/gfx_container.py head GFX/GAME.DAT GAMEL.SPR
python3 tools/gfx_container.py font GFX/GRAF.DAT MENUL.FNT
python3 tools/gfx_container.py render GFX/GRAF.DAT MENUH.FNT 33
python3 tools/gfx_container.py lzw DATA/MAP1.DAT
python3 tools/gfx_container.py dump DATA/MAP1I.DAT --out work/map1i
python3 tools/gfx_container.py list DATA/MAP1I.DAT MAP1A.DTR OPPONENTS
```

`font` prints the font layout of a member: the count, the descriptors, the glyph
tables, and the tail.  `render` prints one glyph as characters in the confirmed
four bit format, with two pixels per byte and the high nibble first, so a zero
nibble is a transparent pixel.

`dump` writes every member under the output directory, expands the members
with the flag bit 1 set, and checks each expanded size against the recorded end
field.  It also parses the known lists of a text member into structured
records.

`list` parses one named list of a member and prints its field names, the record
size against the loader size, and every record.

`lzw` expands a plain LZW file and prints the text.  The `DATA` files
(`MAP*.DAT`, `GEN.DAT`, `LOCAL.DAT`) hold one LZW stream with no container
around it, and the reader is the one the graphics members use.

`export_assets.py` writes the graphics assets as PNG files and builds a
whiteboard
page that shows every asset with its name and its size:

```sh
python3 tools/export_assets.py --game-dir ~/Documents/Screamer.app/Contents/Resources/game
python3 tools/export_assets.py --game-dir GAME --out work/assets
python3 tools/export_assets.py --game-dir GAME --embed
```

The tool writes one PNG per sprite member, one glyph sheet per font member, and
one
PNG per PCX member, and then writes `index.html`.  The sprite sheets stack the
sprites of a member one under the other and use the `MENU.COL` palette.  The
font
sheets draw the four bit glyphs at 32 by 40 pixels per cell in grey.  The PCX
files
use the palette at the end of the file.  The page links the images by default
and
embeds them with `--embed`, which makes the page self contained and much larger.
`--scale` scales the sprite and font images by whole numbers and the default is
four.  `--font-scale` and `--font-cap` set the separate font page, which draws
every
font block in four readings and adds one image per descriptor at the width and
the
height of that descriptor.  The tool uses the standard library only.

`head` prints the first 16 bytes of a member and tests the sprite structure: the
count at `+0x00`, the pixel data size at `+0x04`, and whether
`8 + count * 0x14 + size` equals the member size.  The member data is
LZW-compressed, so the raw member does not match the plain structure.  The
expansion follows the instructions and is confirmed against the runtime records
of
`LOGOH.SPR`.

### `tools/sound_bank.py`

The tool decodes the three sound formats.  It uses the container and the list
parse of `tools/gfx_container.py`, so the two tools agree on the container shape
and the `SOUND_FX` list shape.

```sh
GAME=~/Documents/Screamer.app/Contents/Resources/game
python3 tools/gfx_container.py member "$GAME/DATA/MUSIC.DAT" DRUM.BNK --out work/DRUM.BNK
python3 tools/sound_bank.py bank work/DRUM.BNK
python3 tools/sound_bank.py samples "$GAME/DATA/SOUND.DAT" \
  --lists "$GAME/DATA/GEN.DAT" "$GAME/DATA/MAP1I.DAT" "$GAME/DATA/MAP2I.DAT" \
  "$GAME/DATA/MAP3I.DAT" "$GAME/DATA/MAP4I.DAT" "$GAME/DATA/MAP5I.DAT" "$GAME/DATA/MAP6I.DAT"
python3 tools/sound_bank.py samples "$GAME/DATA/SOUND.DAT" \
  --lists "$GAME/DATA/GEN.DAT" "$GAME/DATA/MAP1I.DAT" --out work/samples
python3 tools/gfx_container.py member "$GAME/DATA/MUSIC.DAT" MUSIC1.HMP --out work/MUSIC1.HMP
python3 tools/sound_bank.py song work/MUSIC1.HMP
python3 tools/sound_bank.py song work/MUSIC1.HMP --out work/midi
```

`bank` parses an `ADLIB-` instrument bank.  It reports the header, the
instrument table, and the instrument records.  Every record prints the eight OPL
register and value pairs in the driver write order: the register `0x20` at `+0x06`,
`0x40` at `+0x0A`, `0x60` at `+0x0D`, `0x80` at `+0x11`, `0xE0` at `+0x13`,
`0x23` at `+0x17`, `0x43` at `+0x1A`, and `0xC0` at `+0x1B`.

`samples` parses `DATA/SOUND.DAT` and the `SOUND_FX` lists of the list
containers.  It joins the list names with the members, prints the sample records,
and derives the runtime flags of the loader at `0x1f2e0`.  The `--out` option
writes one WAV file per sample.  The samples are 8-bit unsigned mono, and the
default rate is 11025, which the HMI digital driver init at `0x1f1fb` passes.

`song` parses an HMP song.  It reports the header, the instrument table, and the
chunks.  Every chunk prints the chunk number, the track number, the size, the event
count, the tick count, and the event mix.  The `--out` option writes one standard
MIDI file per chunk, and the delta converts from the LSB-first form of the game to
the standard MSB-first form.

### `tools/member_probe.py`

The tool hooks the container member open at run time and reports the member names.
The protected-mode and linear breakpoints watch a memory change and the `BP`
breakpoint is a real-mode breakpoint, so none of them fire at the protected-mode
member open.  The tool patches a copy of the game executable with the INT 3 opcode
`0xCC` at the file offset of the member open `FUN_0004C08D` and of its call site
in the sample loader, sets the `BPINT 3` breakpoint, runs the game, and reads the
member name from the stack at every stop.  When the game exits and closes the
control connection, or when a debugger read times out, the capture ends cleanly
before the member limit and the tool reports the members it observed.

```sh
python3 tools/member_probe.py --limit 40
```

The debugger consumes the INT 3 opcode, so the guest resumes at the next byte and
the patched `push esi` is skipped.  The tool repairs the Watcom frame: it decrements
the stack pointer by four and writes the `ESI` value at the new top, which is exactly
what the skipped `push esi` does.  The member open then runs with a correct frame,
and the opcode stays in place, so every member open fires the same breakpoint.

One run observes 55 member opens in the demo window.  The first is `MENU.dtr`, so the
menu space init loads the menu data first.  The sample loads are the `SFXSBASE`
records and the two `MAP1` records, 14 members from `skidfx.RAW` to `airplane.RAW`.
The five unlisted members `CRY.RAW`, `TOUR0.RAW`, `TOUR1.RAW`, `TOUR2.RAW`, and
`TRAIN.RAW` do not appear, so the run-time trace confirms the static conclusion.

The DOSBox-X control connection can close or time out when the game exits, after the
member list is complete.  The tool ends the run with the collected names when the
close or timeout follows the first member open; either before the first member open
is an error.  A close during the frame or game-copy restore keeps the collected
names, and the game copy is restored even when the child close raises.  A
non-connection exception from the restore still propagates; only the
control-connection errors are swallowed.  A generic `OSError` from the child
close propagates after the game copy is restored, and an `OSError` from the
game-copy restore propagates and leaves the copy patched.  A patch-write
failure restores the full backup before the error propagates, and a backup read
failure leaves the copy untouched.  The backup restore and the final restore
retry once after a partial write, so a transient partial failure still ends with
the original bytes.  The pipeline caps the probe at the 55-open demo window, and
it repeats the probe once when the connection closes or times out before the
first member.

The module base varies between runs, so the hook recognizes the stop by the patched
bytes and not by the module address.  The tool restores the game copy at the end of
every run.

## Debugger limits and the alternatives

The DOSBox-X debugger does offer more than the probes used.  `BP <seg>:<off>` is
a
real-mode breakpoint, which is why it never hit the protected-mode DOS/4GW code
of
this game.  The debugger also offers `BPLM <linear address>` for a linear memory
breakpoint, `BPPM <selector>:<off>` for a protected-mode memory breakpoint,
`BPM <seg>:<off>` for a memory change breakpoint, `MEMDUMPBIN` for a binary
memory
dump, `IV` to name a memory address, `SMV` to write memory at a linear address,
and
`LOG`, `LOGS`, `LOGL`, and `HEAVYLOG` for CPU logs.  The next probe should use
`BPLM` and `MEMDUMPBIN` rather than `BP` and the text `MEMDUMP`.

A memory watch reports a byte change in the emulator output:

```text
DEBUG: Memory breakpoint (Prot): <selector>:<offset> - <old> -> <new>
```

The `(%02X)` field in `BPLIST` is the new byte at the watched address.  A `show`
step prints the captured emulator output, so the fires of the window appear in
order.  The dump offset is the linear address, and the length is a hexadecimal
number.  The file offset of an object page maps to the linear address with the
offset plus `0x1B7800`.
Evidence: the watch-fire probe and the dump-base probe under `tools/scripts/`.

The alternatives, if DOSBox-X still falls short:

| Emulator | Debugger | Runs DOS/4GW | macOS arm64 | Cost |
| --- | --- | --- | --- | --- |
| DOSBox-X | the command set above; real-mode breakpoints and linear memory breakpoints | yes | yes, Homebrew | none, already in place |
| Bochs (`bochsdbg`) | the strongest: linear and physical breakpoints, watchpoints, memory dumps, a command file for scripts | yes, it boots DOS | yes, source or Homebrew | medium: a bootable DOS disk image and an install step |
| QEMU plus GDB | strong: the gdb stub with hardware breakpoints, memory dumps, and GDB Python scripting | yes, with FreeDOS | yes, Homebrew | medium: a bootable DOS image and a GDB script |
| 86Box | accurate hardware; the debugger is weaker than Bochs and QEMU | yes | yes, Homebrew | medium: a bootable DOS image |

The recommendation is to try `BPLM` and `MEMDUMPBIN` in DOSBox-X first, because
the
work is already in place.  Bochs is the fallback with the best debugger for
protected-mode DOS code, and QEMU with GDB is the fallback with the best
scripting.

## The rebuild harness

`tools/rebuild/` holds the rebuild framework, the module records, and the
rebuilt modules.  The build runs in a container, because the OpenWatcom V2
release has no macOS asset.  The container holds the extracted toolchain, so
no installer run is needed.

### The Dosker build backend

`tools/rebuild/dosker.py` is the only caller of the `dosker` CLI.
`harness.py build --backend dosker` uses the `freedos:1.3` base and the
`screamer-watcom-v2-tools` volume.  `harness_dos.py build --backend dosker`
uses the same `freedos:1.3` base and the `screamer-watcom10-tools` volume.
`tools/rebuild/dosker_setup.py` creates the two volumes and copies the
DOS-hosted V2 tree and the Watcom 10.0a tree with `mcopy` from mtools.  The V2
tree is 121 MiB and the 10.0a tree is 177 MiB, so they cannot live in the
32 MiB base image.  The 10.0a compiler is
`BINB/WCC386.EXE`.  The 8.3 check is case-insensitive, because the V2 tree uses
lowercase names.

The four Doskerfile sources are
`tools/rebuild/doskerfiles/base.Doskerfile`, `v2.Doskerfile`,
`10a.Doskerfile`, and `run.Doskerfile`.  `dosker_setup.py` builds the base
from `base.Doskerfile` and the run image from `run.Doskerfile`.
`v2.Doskerfile` and `10a.Doskerfile` pin the same `freedos:1.3` base and are
fingerprint inputs, not build inputs.  The toolchain lives in the volume.

An empty volume holder stops a start with `invalid volume holder`.  The client
removes the failed container, deletes an empty holder of each attached
volume, and retries at most three times.  It raises the Dosker error after the
last attempt.

Every build and run prints one `harness-evidence: {...}` line with the result
facts: `backend`, `image`, `image_digest`, `engine`, `agent_version`,
`exit_code`, `duration_s`, `output_sha256`, and, for a run,
`extender_digest`.  It also prints the human facts `evidence: image TAG
DIGEST engine ENGINE exit CODE` and `evidence: command ...`.

The fingerprint inputs are the four Doskerfile digests, the setup digests
(`dosker`, `base_digest`, `volume_digest`, `volume10_digest`,
`extender_digest`, `run_image_digest`, and the sorted pool names and digests),
the pinned version `dosker.PINNED_VERSION`, and the linker map with its
`Created on:` line normalized.

The `--backend dosker` behavior run uses the DOS/4G 2.01a extender.  The
setup extracts it from the pinned DOSBox-X at `0x7cfc67`, or reuses a
pre-placed file whose SHA-256 is the pinned value (353,668 bytes, SHA-256
`87cb2fb20a83adde247e08b2dd98c3001392e7f5cca1faa17277ccd75186b919`).
The setup also builds the `screamer-run:1` image with the extender.  The run
copies the 2.01a extender to `C:\DOS4GW.EXE` beside the module EXE, so the
run does not depend on the image tree projection.
The 2.01a accepts the V2 test stub in the FreeDOS base; the shipped 1.95 and
the V2 1.97 reject it with DOS/4GW error 1012.  The default Docker backend
keeps the DOSBox-X behavior run and copies the shipped `DOS4GW.EXE` beside the
module EXE.

Dosker 0.1.5 rules: the image name is flat
(`[a-z0-9][a-z0-9_.-]{0,62}`).  The `COPY` source is a context path with `/`.
A line that ends with `\` is a line continuation.  A `COPY` that must reach
the image disk needs a following `RUN`.

```sh
python3 tools/rebuild/dosker_setup.py --toolchain PATH --toolchain10 PATH
python3 tools/rebuild/dosker_setup.py --check
python3 tools/rebuild/harness.py build --module free --backend dosker
python3 tools/rebuild/harness_dos.py build --module free --backend dosker
python3 tools/rebuild/run.py run --function 0x300ec --backend dosker --no-write
python3 tools/rebuild/harness.py run --module free --backend dosker
```

C is the default module implementation.  An assembly implementation is used
only when C cannot reproduce the original bytes; the finding records why.  Do
not add an assembly oracle only to raise the verified count.  The FPU and math
stubs are harness support, not module implementations.

| Item | Value |
| --- | --- |
| Container | `arlaneenalra/watcom-docker@sha256:16e4845ddd0df7bc877b45d103aacf66bc48aaab6d1c61d6bcaa9c1274f06a65` |
| OpenWatcom | V2.0 beta, the build date Oct 24 2026 |
| Container tools | `wcc386`, `wlink`, `wasm` in `/opt/watcom/binl64` |
| DOS-hosted asset | `open-watcom-2_0-c-dos.exe`, 127899553 bytes |
| Linux asset | `open-watcom-2_0-c-linux-x64`, 129121153 bytes, SHA-256 `74cee369f527889144fe840f8fff3df78ed541b907f624334c12248e1435b8b3` |
| Release tag | `Current-build` |

The files:

| File | Role |
| --- | --- |
| `driver.c` | the rebuilt driver: the eight register pairs as immediates, register first and data second, with no C run-time |
| `chk.asm` | the `__CHK` stack check helper and the `_cstart_` start symbol, which runs the segment guard, sets `ES` to `DS`, and then starts `main_` |
| `stack.asm` | the `STACK` segment that the DOS/4G extender needs (the error 1317) |
| `cstart.c` | the C start stub |
| `free.c` | the rebuilt `free` module, the smallest named module in the program map |
| `free_main.c` | the `free` test harness: the `main` markers and the stand-in `nfree` |
| `exit.c` | the rebuilt `exit` module and its helper |
| `exit_main.c` | the `exit` test harness: the hook slots and the terminator stub |
| `printf.c` | the rebuilt `printf` module, after the run-time file `bld/clib/streamio/c/printf.c` |
| `printf_main.c` | the `printf` test harness: the `__iob` table and the print-engine stub |
| `shutdown.asm` | the hand-written `engine_shutdown` module: the frame, the eight calls, and the data address; the source pins the original `mov ebp,esp` and `xor eax,eax` encodings |
| `shutdown.c` | the C reference version of the `engine_shutdown` module, kept alongside the assembly; the V2 `-of+` build adds `mov esp,ebp` |
| `shutdown_main.c` | the `engine_shutdown` test harness: the eight callee stubs and the `DAT_000062b0` data symbol |
| `memcpy.asm` | the rebuilt `memcpy` module, the only module with no call and no data reference |
| `memcpy_main.c` | the `memcpy` test harness: the source and target buffers |
| `error_report.c` | the rebuilt `error_report` module, the first game module, a switch over the codes -1 through 22 that prints the format strings of the data segment through a compiler jump table that the link does not relocate; built with `-of+ -ot`, a volatile parameter, and the `modify exact` printer pragma |
| `error_report_main.c` | the `error_report` test harness: the message table and the variadic printer stub |
| `bios_video.c` | the rebuilt `bios_video` module: the register sets and the interrupt 10h call |
| `bios_video_main.c` | the `bios_video` test harness: the fill and call markers |
| `list_destroy.asm` | the hand-written `list_destroy` module: the guard, the `free` call, the original local slots, and the return; the source pins the original encodings |
| `list_destroy.c` | the C reference version of the `list_destroy` module, kept alongside the assembly; the module builds the assembly because every tested C compiler changes the local slot order |
| `list_destroy_main.c` | the `list_destroy` test harness: the set pointer, the null pointer, and the markers |
| `memory_available.c` | the rebuilt `memory_available` module: the two heap probes and the sum |
| `memory_available_main.c` | the `memory_available` test harness: the probe stand-ins and the markers |
| `frame_step.asm` | the hand-written `frame_step` module: the frame, the three calls in call order, and the epilogue; the source pins the original `mov ebp,esp` encoding |
| `frame_step.c` | the C reference version of the `frame_step` module, kept alongside the assembly; the module builds the assembly because the V2 `-of+` epilogue adds `mov esp,ebp` |
| `frame_step_main.c` | the `frame_step` test harness: the three callee stubs |
| `video_fill.asm` | the hand-written `video_fill` module: the size pair 480 and 400, the video buffer pointer, and the copy call; the source pins the original `mov ebp,esp` encoding |
| `video_fill.c` | the C reference version of the `video_fill` module, kept alongside the assembly; the V2 `-of+` build adds `lea esp,[ebp-8]` |
| `video_fill_main.c` | the `video_fill` test harness: the copy stub and the pointer check |
| `memset.asm` | the rebuilt `memset` module, byte-identical to the original: the dword filler |
| `memset_main.c` | the `memset` test harness: the filled buffer check |
| `dpmi_fill_regs.asm` | the rebuilt `dpmi_fill_regs` module, byte-identical: the six segment words |
| `dpmi_fill_regs_main.c` | the `dpmi_fill_regs` test harness: the segment set check |
| `memmove.asm` | the rebuilt `memmove` module, byte-identical: the dword and byte copy |
| `memmove_main.c` | the `memmove` test harness: the copied buffer check |
| `fp_helper.asm` | the rebuilt `fp_helper` module, byte-identical: the FPU rounding helper |
| `fp_helper_main.c` | the `fp_helper` test harness: the run marker |
| `vesa_set_mode.asm` | the rebuilt `vesa_set_mode` module: the VBE mode set through the real-mode interrupt path |
| `vesa_set_mode_main.c` | the `vesa_set_mode` test harness: the data area and the run marker |
| `vesa_alloc.asm` | the `vesa_set_mode` harness allocator stub: the info block in `edi` |
| `memset_runtime.asm` | the rebuilt run-time `memset` module: the value replication and the core call |
| `memset_runtime_main.c` | the `memset_runtime` test harness: the core stub and the buffer check |
| `dpmi_call.asm` | the rebuilt `dpmi_call` module: the four arguments and the DPMI entry call |
| `dpmi_call_main.c` | the `dpmi_call` test harness: the DPMI entry stub and the result check |
| `fprintf.c` | the rebuilt `fprintf` module, after the run-time file `bld/clib/streamio/c/fprintf.c` |
| `fprintf_main.c` | the `fprintf` test harness: the `__iob` table and the print-engine stub |
| `fprtf.c` | the rebuilt `__fprtf` run-time stream formatter: the file flags, the buffer allocation, the format call, and the restore |
| `fprtf_main.c` | the `__fprtf` test harness: the file record, the allocate and format stubs, and the marker checks |
| `formatter.c` | the parser and conversion core of the rebuilt `formatter` at `0xd68c0`: the field parser, the conversions, the padding record, and the string sink |
| `formatter.asm` | the transliterated `formatter` driver and its sinks: the 223-instruction driver, the `format_convert` register shuffle, and the DOS handle write |
| `formatter_main.c` | the `formatter` test harness: the string sink and the 26 marker cases |
| `default_data_copy.asm` | the rebuilt `default_data_copy` module: the 32-dword default data copy |
| `default_data_copy_main.c` | the `default_data_copy` test harness: the source and target blocks |
| `hud_update.asm` | the hand-written `hud_update` module: the two guards on the session state and the three overlay calls; the source pins the original `mov ebp,esp` encoding |
| `hud_update.c` | the C reference version of the `hud_update` module, kept alongside the assembly; the V2 `-of+` build adds `mov esp,ebp` |
| `hud_update_main.c` | the `hud_update` test harness: the session state and the overlay stubs |
| `stream_status.asm` | the hand-written `stream_status` module: the word at `stream + 0x70`; the source pins the original `mov ebp,esp`, `mov esp,ebp`, and `sub esp,8` encodings |
| `stream_status.c` | the C reference version of the `stream_status` module, kept alongside the assembly; the V2 `-of+ -od` build changes the prologue order, the local offsets, and the epilogue |
| `stream_status_main.c` | the `stream_status` test harness: the stream record and the status check |
| `text_measure.asm` | the transliterated `text_measure` module at `0x254a8`: the `pushad` frame, the four BSS argument copies, the widest-glyph scan, and the text walk |
| `text_measure.c` | the C reference version of the `text_measure` module, kept alongside the assembly; the V2 build keeps the state in locals |
| `race_state_update.c` | the rebuilt `race_state_update` module: the state dispatch through an if-else chain |
| `race_state_update_main.c` | the `race_state_update` test harness: the state words and the step stubs |
| `fpu_stub.asm` | the FPU run-time stubs of the `race_state_update` harness |
| `music_bank_reset.asm` | the hand-written `music_bank_reset` module: the local argument slot, the three field stores of the music bank record, and the source pins the original `mov ebp,esp` and `mov esp,ebp` encodings |
| `music_bank_reset.c` | the C reference version of the `music_bank_reset` module, kept alongside the assembly; the V2 `-of+` build drops the argument slot and its reloads |
| `music_bank_reset_main.c` | the `music_bank_reset` test harness: the bank record check |
| `object_gear_state.c` | the rebuilt `object_gear_state` module: the gear state mapping through an if-else chain |
| `object_gear_state_main.c` | the `object_gear_state` test harness: the gear state and the field check |
| `sprintf.c` | the rebuilt `sprintf` module, after the run-time file `bld/clib/streamio/c/sprintf.c` |
| `sprintf_main.c` | the `sprintf` test harness: the `__iob` table and the format engine stub |
| `object_prepare.c` | the rebuilt `object_prepare` module: the three preparation calls |
| `object_prepare_main.c` | the `object_prepare` test harness: the step stubs and the state gate |
| `filter_update.c` | the rebuilt `filter_update` module: the one-pole filter with the table pointer |
| `filter_update_main.c` | the `filter_update` test harness: the stack-local filter table and the value check |
| `video_block_swap_b.asm` | the rebuilt `video_block_swap_b` module: the 200 by 160 dword swap |
| `video_block_swap_b_main.c` | the `video_block_swap_b` test harness: the video buffer and the swap check |
| `video_buf_load.c` | the rebuilt `video_buf_load` module: the `VIDEO_BUF` lookup and the two pointer stores |
| `video_buf_load_main.c` | the `video_buf_load` test harness: the lookup and release stubs |
| `menu_enter.c` | the rebuilt `menu_enter` module: the saved value and the two state stores |
| `menu_enter_main.c` | the `menu_enter` test harness: the state words and the frame stub |
| `player_update.c` | the rebuilt `player_update` module: the five step calls in call order |
| `player_update_main.c` | the `player_update` test harness: the five step stubs |
| `race_timeout.c` | the rebuilt `race_timeout` module: the frame delta and the timeout flag |
| `race_timeout_main.c` | the `race_timeout` test harness: the frame delta stub and the state check |
| `dpmi_int31_entry.asm` | the rebuilt `dpmi_int31_entry` module: the run-time DPMI INT 31h entry |
| `dpmi_int31_stub.asm` | the `dpmi_int31_entry` harness dispatcher stub: the register return path |
| `dpmi_int31_entry_main.c` | the `dpmi_int31_entry` test harness: the register blocks |
| `object_physics.c` | the rebuilt `object_physics` module: the gated and unconditional physics steps |
| `object_physics_main.c` | the `object_physics` test harness: the four step stubs and the state gate |
| `dpmi_real_int.asm` | the rebuilt `dpmi_real_int` module: the real-mode interrupt setup |
| `dpmi_real_int_main.c` | the `dpmi_real_int` test harness: the state words and the error path stubs |
| `object_player_input.c` | the rebuilt `object_player_input` module: the gated drive step and the revolution step |
| `object_player_input_main.c` | the `object_player_input` test harness: the input bits and the step stubs |
| `stream_layer_init.c` | the rebuilt `stream_layer_init` module: the stream layer setup calls |
| `stream_layer_init_main.c` | the `stream_layer_init` test harness: the six setup stubs |
| `sound_update.c` | the rebuilt `sound_update` module: the driver store, the reset call, the active-count clear, and the shared service body entry |
| `sound_update_main.c` | the `sound_update` test harness: the two globals, the two stubs, the call sequence, and the three paths |
| `view_move.c` | the rebuilt `view_move` module: the view helper and the position setters |
| `view_move_main.c` | the `view_move` test harness: the three view stubs |
| `video_block_swap_a.asm` | the rebuilt `video_block_swap_a` module: the byte-swap and dword swap |
| `video_block_swap_a_main.c` | the `video_block_swap_a` test harness: the video buffer and the swap check |
| `timing_update.c` | the rebuilt `timing_update` module: the timing advance and the filter entry |
| `timing_update_main.c` | the `timing_update` test harness: the replay stubs and the float check |
| `panel_show.c` | the rebuilt `panel_show` module: the panel state stores |
| `panel_show_main.c` | the `panel_show` test harness: the panel state and the update stub |
| `table_lookup.c` | the rebuilt `table_lookup` module: the table entry lookup |
| `table_lookup_main.c` | the `table_lookup` test harness: the lookup stub and the flag gate |
| `memory_alloc.c` | the rebuilt `memory_alloc` module: the allocator and the out-of-memory handlers |
| `memory_alloc_main.c` | the `memory_alloc` test harness: the allocator and the handler stubs |
| `sound_driver_set.asm` | the rebuilt `sound_driver_set` module: the HMI request block and the driver call |
| `sound_driver_set_main.c` | the `sound_driver_set` test harness: the request block and the driver stub |
| `main_invoker.asm` | the rebuilt `main invoker` module: the stack alignment and the startup calls |
| `main_invoker_main.c` | the `main invoker` test harness: the startup stubs |
| `graphics_load.c` | the rebuilt `graphics_load` module: the two name copies into the static name buffers |
| `graphics_load_main.c` | the `graphics_load` test harness: the two name buffers and the two copy checks |
| `stream_close.c` | the rebuilt `stream_close` module: the two buffer releases and the handle close |
| `stream_close_main.c` | the `stream_close` test harness: the stream record and the three tracking stubs |
| `memory_free.c` | the rebuilt `memory_free` module: the DPMI 0x0502 request block and the status |
| `memory_free_main.c` | the `memory_free` test harness: the two DPMI stubs and the request checks |
| `panel_draw_centered.c` | the rebuilt `panel_draw_centered` module: the measure, the centering, and the draw |
| `panel_draw_centered_main.c` | the `panel_draw_centered` test harness: the measure and draw stubs and the three width cases |
| `runtime_free.asm` | the rebuilt run-time `free` module: the free-list walk and the heap release call |
| `runtime_free_main.c` | the run-time `free` test harness: the free list and the heap stub with the `[eax] [ebx]` convention |
| `race_cleanup.c` | the rebuilt `race_cleanup` module: the twelve cleanup calls and the data addresses |
| `race_cleanup_main.c` | the `race_cleanup` test harness: the twelve stubs and the call-order check |
| `vis_tab_load.c` | the rebuilt `vis_tab_load` module: the `VIS.TAB` read and the error path |
| `vis_tab_load_main.c` | the `vis_tab_load` test harness: the file stubs and the two paths |
| `object_state_save.c` | the rebuilt `object_state_save` module: the four dword copies and the float copy |
| `object_state_save_main.c` | the `object_state_save` test harness: the object record and the five field checks |
| `input_poll.c` | the rebuilt `input_poll` module: the three gates, the counter, the read, and the apply |
| `input_poll_main.c` | the `input_poll` test harness: the five gate cases and the two stubs |
| `race_loop.c` | the rebuilt `race_loop` module: the race start, the frame loop, and the race end |
| `race_loop_main.c` | the `race_loop` test harness: the ten stubs and the explicit order checks |
| `setup_load.c` | the rebuilt `setup_load` module: the `setup.cfg` path, the read, and the error path |
| `setup_load_main.c` | the `setup_load` test harness: the format stub and the file stubs |
| `music_play.c` | the rebuilt `music_play` module: the request state machine and the three calls |
| `music_play_main.c` | the `music_play` test harness: the four state paths and the three stubs |
| `race_state_begin.c` | the rebuilt `race_state_begin` module: the five constants and the state copies |
| `race_state_begin_main.c` | the `race_state_begin` test harness: the nine state words and the bit-pattern checks |
| `net_race_screen.c` | the rebuilt `net_race_screen` dispatcher: the menu tables and the case switch |
| `net_race_screen_main.c` | the `net_race_screen` test harness: the menu record and the eighteen step stubs |
| `dos_memory_alloc.c` | the rebuilt `dos_memory_alloc` module: the DPMI 0x0100 request and the selector store |
| `dos_memory_alloc_main.c` | the `dos_memory_alloc` test harness: the two DPMI stubs and the request capture |
| `video_present.c` | the rebuilt `video_present` module: the palette scale and offset mapping |
| `video_present_main.c` | the `video_present` test harness: the palette stub and the three scale cases |
| `resource_free.c` | the rebuilt `resource_free` module: the record address and the two free paths |
| `resource_free_main.c` | the `resource_free` test harness: the record table and the two free stubs |
| `list_create.c` | the rebuilt `list_create` module: the allocation and the list stores |
| `list_create_main.c` | the `list_create` test harness: the list record and the three stubs |
| `pool_init.c` | the rebuilt `pool_init` module: the DPMI 0x0500 query and the page conversions |
| `pool_init_main.c` | the `pool_init` test harness: the pool record and the two DPMI stubs |
| `race_session_start.c` | the rebuilt `race_session_start` module: the two loads, the mode switch, and the frame setup |
| `race_session_start_main.c` | the `race_session_start` test harness: the state words and the twenty-four stubs |
| `music_start.c` | the rebuilt `music_start` module: the status chain, the six messages, and the exit |
| `music_start_main.c` | the `music_start` test harness: the nine status paths and the two stubs |
| `race_end.c` | the rebuilt `race_end` module: the thirteen teardown calls, the gated call, and the two copies |
| `race_end_main.c` | the `race_end` test harness: the thirteen stubs and the two flag paths |
| `controls_load.c` | the rebuilt `controls_load` module: the controls path, the open, and the three reads |
| `controls_load_main.c` | the `controls_load` test harness: the format stub, the file stubs, and the two handle paths |
| `memory_alloc_small.c` | the rebuilt `memory_alloc` module at `0x2f172`: the DPMI 0x0501 request and the address reassembly |
| `memory_alloc_small_main.c` | the `memory_alloc` test harness at `0x2f172`: the two DPMI stubs and the request checks |
| `overlay_dispatch.c` | the rebuilt `overlay_dispatch` module: the option flag, the mode, and the state dispatcher |
| `overlay_dispatch_main.c` | the `overlay_dispatch` test harness: the seven step stubs and the two stack paths |
| `palette_build.c` | the rebuilt `palette_build` module: the two loops and the power ramp table |
| `palette_build_main.c` | the `palette_build` test harness: the table, the three constants, and the power stub |
| `fade_update.c` | the rebuilt `fade_update` module: the state read, the two fade paths, the two clamps, and the `video_present` call |
| `fade_update_main.c` | the `fade_update` test harness: the state word, the rate, the fade value, and the seven paths |
| `persptab_load.c` | the rebuilt `persptab_load` module: the open, the resource read, the read, and the cell advance |
| `persptab_load_main.c` | the `persptab_load` test harness: the file stubs, the resource stub, and the three paths |
| `config_load.c` | the rebuilt `config_load` module: the `screamer.cfg` open, the three string reads, the two character reads, and the flag store |
| `config_load_main.c` | the `config_load` test harness: the file stubs and the three paths |
| `fopen.c` | the rebuilt `fopen` module: the container open, the two string copies, and the member search |
| `fopen_main.c` | the `fopen` test harness: the stream record, the three stubs, and the three paths |
| `resource_read.c` | the rebuilt `resource_read` module: the full-table test, the record select, the allocation, and the cache call |
| `resource_read_main.c` | the `resource_read` test harness: the resource record, the three stubs, and the four paths |
| `resource_find.c` | the rebuilt `resource_find` module: the record walk, the key test, the free call, and the array shift |
| `resource_find_main.c` | the `resource_find` test harness: the resource record, the four records, the two stubs, and the four paths |
| `resource_get.c` | the rebuilt `resource_get` module: the full-table test, the DOS allocation, the small fallback, and the cache call |
| `resource_get_main.c` | the `resource_get` test harness: the resource record, the four stubs, and the five paths |
| `motion_update.c` | the rebuilt `motion_update` module: the time guard, the three scaled values, the view move, the palette present, the advance, and the wrap |
| `motion_update_main.c` | the `motion_update` test harness: the time base, the frame value, the three position values, and the three paths |
| `race_panel_4.c` | the rebuilt `race_panel_4` module: the centered title, the name format, and the two draws |
| `race_panel_4_main.c` | the `race_panel_4` test harness: the title, the count, the name, and the three paths |
| `engine_interface_init.c` | the rebuilt `engine_interface_init` module: the object allocation, the list creation, the record clear loop, and the two state clears |
| `engine_interface_init_main.c` | the `engine_interface_init` test harness: the allocation and list stubs, the record table, and the two paths |
| `race_frame.c` | the rebuilt `race_frame` module: the buffer copy, the two swap flags, the frame updates, the overlay switch, the fade call, and the frame flag |
| `race_frame_main.c` | the `race_frame` test harness: the two buffers, the twelve stubs, and the five paths |
| `replay_read.c` | the rebuilt `replay_read` module: the record address, the two dword copies, the six 16-bit copies, the index advance, and the two end-marker tests |
| `replay_read_main.c` | the `replay_read` test harness: the three records, the replay globals, and the four paths |
| `game_main.c` | the rebuilt `main` module as `game_main`: the allocation, the list, the memory check, the two messages, the engine loop, the error path, and the cleanup |
| `game_main_main.c` | the `game_main` test harness: the two globals, the thirteen stubs, and the four paths |
| `frame_update.c` | the rebuilt `frame_update` module: the key-state clear, the memory probe, the menu calls, the frame loop, the input and music calls, and the exit path |
| `frame_update_main.c` | the `frame_update` test harness: the key state, the race context, the ten stubs, and the four paths |
| `object_slide_step.c` | the rebuilt `object_slide_step` module: the guard, the squared slide, the clamp, and the three filter calls |
| `object_slide_step_main.c` | the `object_slide_step` test harness: the object record, the four constants, the two stubs, and the four paths |
| `music_bank_load.c` | the rebuilt `music_bank_load` module: the bank field stores, the sound-system call, the driver open, the two member reads, the two installs, and the status stores |
| `music_bank_load_main.c` | the `music_bank_load` test harness: the bank record, the four globals, the state buffer, the eleven stubs, and the seven paths |
| `camera_update.c` | the rebuilt `camera_update` module: the transform and projection calls, the saved position, the two clears, and the nine scaled basis values |
| `camera_update_main.c` | the `camera_update` test harness: the camera record, the three globals, the two stubs, and the three paths |
| `stream_read.c` | the rebuilt `stream_read` module: the flag test, the expander call, the raw `fread` call, the position advance, and the two clamps |
| `stream_read_main.c` | the `stream_read` test harness: the stream record, the two buffers, the two stubs, and the five paths |
| `stream_read_text.c` | the rebuilt `stream_read_text` module: the size clamp, the buffered character loop, the carriage-return skip, the terminator store, and the `fgets`, `fscanf`, and `strlen` calls |
| `stream_read_text_main.c` | the `stream_read_text` test harness: the stream record, the source and expected buffers, the three stubs, and the ten paths |
| `race_view_reset.c` | the rebuilt `race_view_reset` module: the five per-car view loops, the seven view slot clears, and the five shared cell clears |
| `race_view_reset_main.c` | the `race_view_reset` test harness: the four car records, the shared counter, the five cells, the seven view slots, and the four paths |
| `race_clock_update.c` | the rebuilt `race_clock_update` module: the two input gates, the total and lap clock advance, the traffic scan, the remaining-time countdown, and the throttle-cut control bit |
| `race_clock_update_main.c` | the `race_clock_update` test harness: the player object, three traffic records, the input bytes, the mode word, the saved word, the count, the player index, the frame delta, and the ten paths |
| `font_load.c` | the rebuilt `font_load` module: the member open, the font count, the descriptor table, the bitmap table, the `FONTS` tail, and the stream close |
| `font_load_main.c` | the `font_load` test harness: the count, the two tables, the tail size, the tail pointer, the engine pointer, and the three paths |
| `background_scale.c` | the rebuilt `background_scale` module: the row and column offsets, the negative and wrapped source row, the doubled byte rows, and the fill |
| `background_scale_main.c` | the `background_scale` test harness: the source buffer, the video buffer, the camera record, the four input globals, the two output globals, and the four paths |
| `malloc_rt.c` | the rebuilt `malloc` module as `malloc_rt`: the size checks, the round-up, the free-list walk, the cursor and largest-free update, the three helper calls, and the heap-flag clear |
| `malloc_rt_main.c` | the `malloc_rt` test harness: the three free-list blocks, the four globals, the three stubs, and the nine paths |
| `replay_write.c` | the rebuilt `replay_write` module: the enable guard, the record address, the two float copies, the six 16-bit copies, the index advance, the wrap, and the second-marker update |
| `replay_write_main.c` | the `replay_write` test harness: the five records, the replay globals, and the four paths |
| `object_load.c` | the rebuilt `object_load` module: the free-slot walk, the record walk, the `%s.3DX` name build, the member open, the `3D_HEADER` read, the `3D_BLKOBJ` look-up, the six block-word clears, the handle store, the block bind, and the chunk link |
| `object_load_main.c` | the `object_load` test harness: the four object records, the eight-slot handle table, the two name buffers, the seven stubs, and the six paths |
| `mouse_init.c` | the rebuilt `mouse_init` module: the timer rate, the two timer installs, the mouse system start, the mouse handler install, the two exit paths, and the epilogue |
| `mouse_init_main.c` | the `mouse_init` test harness: the setup word, the two state areas, the three timer ids, the far timer callback, the seven stubs, and the five paths |
| `sound_effects_update.c` | the rebuilt `sound_effects_update` module: the driver store, the setup calls, the two guards, the voice mix, the song and frame stores, the per-frame event loop, and the event stores |
| `sound_effects_update_main.c` | the `sound_effects_update` test harness: the ten globals, the ten stubs, the call sequence, and the five paths |
| `input_map.c` | the rebuilt `input_map` module: the exit request, the input mask, the overlay update, the gear counter, and the reset gate |
| `input_map_main.c` | the `input_map` test harness: the input word, the exit byte, the overlay state, the two stubs, and the eight paths |
| `object_proximity_check.c` | the rebuilt `object_proximity_check` module: the two distance guards, the truncated deltas, the squared sum, the `sqrt` call, and the gate store |
| `object_proximity_check_main.c` | the `object_proximity_check` test harness: the object record, the two references, the three constants, the `sqrt` stub, and the six paths |
| `object_proximity_check_fpu.asm` | the `object_proximity_check` FPU run-time stubs: the no-op init and the truncating `__CHP` |
| `object_transform.c` | the rebuilt `object_transform` module: the two callee calls, the two position sums, the conditional height copy, the three float sums, the height minus two store, and the vertical sum |
| `object_transform_main.c` | the `object_transform` test harness: the object record, the two callee stubs, the float bit patterns, and the three paths |
| `race_start.c` | the rebuilt `race_start` module: the screen rectangle, the choice load, the five state copies, the context reads, the `MAP%d` build, the mode stores, and the `race_session_start` call |
| `race_start_main.c` | the `race_start` test harness: the screen and state globals, the race context, the car table, the three stubs, and the two paths |
| `engine_init.c` | the rebuilt `engine_init` module: the configuration and list load, the setup, controls, and mouse calls, the DPMI flag, the music bank block, the palette, keyboard, engine interface, stream, video, and VESA calls, and the rectangle stores |
| `engine_init_main.c` | the `engine_init` test harness: the flag word, the two setup words, the engine list, the rectangle words, the sixteen stubs, and the four paths |
| `memory_error_report.c` | the rebuilt `memory_error_report` module: the status read, the six message bodies, the comparison tree, and the `exit(-1)` call |
| `memory_error_report_main.c` | the `memory_error_report` test harness: the record stub, the printer stub, the exit stub, and the seven paths |
| `object_drive_step.c` | the rebuilt `object_drive_step` module: the mode guard, the target and the bound, the accelerate branch, the brake branch, and the two clamps |
| `object_drive_step_main.c` | the `object_drive_step` test harness: the object record, the two globals, the float bit patterns, and the eight paths |
| `frame_timer.c` | the rebuilt `frame_timer` module: the frame counter wait, the raw and smooth deltas, the two clamps, the filter table pointer, and the phase word |
| `frame_timer_fpu.asm` | the `frame_timer` FPU run-time stubs: the no-op init and the truncating `__CHP` |
| `frame_timer_main.c` | the `frame_timer` test harness: the counter, the five timing floats, the eight constants, and the six paths |
| `object_update_all.c` | the rebuilt `object_update_all` module: the five record passes, the 0x590-byte stride, the shared counter, and the seven subsystem calls |
| `object_update_all_main.c` | the `object_update_all` test harness: the record count, the counter, the record storage, the twelve stubs, the sequence check, and the three paths |
| `keyboard_hook.c` | the rebuilt `keyboard_hook` module: the controller command and acknowledge loop, the LED data, the BIOS keyboard flag clear, the get-vector call, and the install and restore set-vector calls |
| `keyboard_hook_main.c` | the `keyboard_hook` test harness: the register block, the segment set, the saved vector, the controller stub, the DPMI stub, and the five paths |
| `object_integrate.c` | the rebuilt `object_integrate` module: the two truncated position sums, the factor damping, the factor threshold, the target compare, the dwell timer, and the two snap stores |
| `object_integrate_main.c` | the `object_integrate` test harness: the object record, the frame delta, the damping table, the two constants, and the eight paths |
| `object_integrate_fpu.asm` | the `object_integrate` FPU run-time stubs: the no-op init and the truncating `__CHP` |
| `race_panel_0.c` | the rebuilt `race_panel_0` module: the two centered axis targets, the two smoothed positions, the x offset, the two truncating conversions, the two panel calls, and the state title |
| `race_panel_0_main.c` | the `race_panel_0` test harness: the race object, the two axis positions, the three constants, the two title pointers, the two stubs, and the five paths |
| `race_panel_0_fpu.asm` | the `race_panel_0` FPU run-time stubs: the no-op init and the truncating `__CHP` |
| `net_player_add.c` | the rebuilt `net_player_add` module: the slot call, the 0x38-byte record stores, the name copy, the context and lookup reads, the two cell stores, the default block copy, and the register call |
| `net_player_add_main.c` | the `net_player_add` test harness: the record array, the context pointer, the lookup table, the three stubs, and the three paths |
| `object_init_from_file.c` | the rebuilt `object_init_from_file` module: the index bound, the message call, the handle table read, the object field stores, the 0x20-byte chunk records, and the end marker |
| `object_init_from_file_main.c` | the `object_init_from_file` test harness: the file record, the object record, the 1002-slot handle table, the message stub, and the four paths |
| `pcx_load.c` | the rebuilt `pcx_load` module: the path build, the open, the two seeks, the palette read and the 6-bit shift, the header read, the size arithmetic, and the RLE decode |
| `pcx_load_main.c` | the `pcx_load` test harness: the base path, the simulated PCX member, the stream stubs, the open and error stubs, and the four paths |
| `race_panel_3.c` | the rebuilt `race_panel_3` module: the two title calls, the measured row text, the signed halving, the centered doubled position, the second title, and the two status panels |
| `race_panel_3_main.c` | the `race_panel_3` test harness: the 0x34-byte record table, the row cells, the 0.6 threshold, the four stubs, and the six paths |
| `overlay_queue_update.c` | the rebuilt `overlay_queue_update` module: the gated source loop, the five-slot queue with the next-slot clear, the nine-record key compare, the store or xor through the value pointer, and the mismatch clear |
| `overlay_queue_update_main.c` | the `overlay_queue_update` test harness: the source list, the enable bytes, the pending flags, the queue, the nine records, the table stub, and the seven paths |
| `opponent_update.c` | the rebuilt `opponent_update` module: the flag gate, the 0xbc-byte record loop, the range test, the three callee calls, the motion copy, the target pointer table, and the three scaled angles |
| `opponent_update_main.c` | the `opponent_update` test harness: the record list, the camera position, the two constants, the pointer table, the three stubs, and the ten paths |
| `opponent_update_fpu.asm` | the `opponent_update` FPU run-time stubs: the no-op init and the truncating `__CHP` |
| `loading_screen.c` | the rebuilt `loading_screen` module: the screen selector, the resource call, the pixel load, the palette, the message, the two swaps, the centered title, the map name, the published fields, the record table, and the error report |
| `loading_screen_main.c` | the `loading_screen` test harness: the context, the record table, the two buffers, the resource record, the nineteen stubs, and the ten paths |
| `race_heading_update.c` | the rebuilt `race_heading_update` module: the four scaled angles, the two heading wraps, the power flag, the four interpolations, the frame-step advance, and the base-angle reset |
| `race_heading_update_main.c` | the `race_heading_update` test harness: the four angles, the three integer pairs, the six outputs, the four constants, the `pow` stub, and the ten paths |
| `race_heading_update_fpu.asm` | the `race_heading_update` FPU run-time stubs: the no-op init and the truncating `__CHP` |
| `menu_frame.c` | the rebuilt `menu_frame` module: the menu background load, the two draws, the copy, the two swaps, the menu constants, the two screen offsets, the longest string, the run init, and the table lookup |
| `menu_frame_main.c` | the `menu_frame` test harness: the race object, the pixel and video buffers, the three strings, the menu globals, the nine stubs, and the six paths |
| `list_file_load.c` | the rebuilt `list_file_load` module: the two name builds, the member open, the line and token search, the `*` skip, the `d`, `f`, `x`, and `s` fields, the record stride, and the stream close |
| `list_file_load_main.c` | the `list_file_load` test harness: the base path, the destination table, the text script, the ten stubs, and the three paths |
| `object_revolution_step.c` | the rebuilt `object_revolution_step` module: the fraction accumulation, the 1.0 wrap, the gear toggle, the two table index updates, the two truncations, the position shift, and the angle call |
| `object_revolution_step_main.c` | the `object_revolution_step` test harness: the object record, the two globals, the gear table, the four stubs, and the six paths |
| `object_revolution_step_fpu.asm` | the `object_revolution_step` FPU run-time stubs: the no-op init and the truncating `__CHP` |
| `startup.c` | the rebuilt `startup` module: the DOS version check, the four extender paths, the command-line copy, the `no87=` scan, the program-name copy, the BSS clear, and the exit chain |
| `startup_main.c` | the `startup` test harness: the DOS and DPMI service stubs, the extender record, the command line, the environment, and the seven paths |
| `joystick_update.c` | the rebuilt `joystick_update` module: the control record walk, the duplicate search, the axis scaling, the two raw button paths, and the button state path |
| `joystick_update_main.c` | the `joystick_update` test harness: the six control records, the axis table, the port table, the two stubs, and the twelve paths |
| `joystick_update_fpu.asm` | the `joystick_update` FPU run-time stubs: the no-op init and the truncating `__CHP` |
| `object_gear_step.c` | the rebuilt `object_gear_step` module: the state branches, the two initialization blocks, the two integration blocks, the position compare, the counter, and the two vector clears |
| `object_gear_step_main.c` | the `object_gear_step` test harness: the object record, the two globals, the damping table, the four constants, and the eight paths |
| `object_gear_step_fpu.asm` | the `object_gear_step` FPU run-time stubs: the no-op init and the truncating `__CHP` |
| `object_collision.c` | the rebuilt `object_collision` module: the gate, the target scan over the 0x590-byte records, the two default ids, the rotation, the three formed values, the truncated distance store, and the release |
| `object_collision_main.c` | the `object_collision` test harness: the object record, the record array, the six constants, the two default ids, the seven stubs, and the ten paths |
| `object_collision_fpu.asm` | the `object_collision` FPU run-time stubs: the no-op init and the truncating `__CHP` |
| `object_car_link.c` | the rebuilt `object_car_link` module: the two table pointers, the position copy, the five scaled and truncated values, the render array stores, and the flags |
| `object_car_link_main.c` | the `object_car_link` test harness: the object record, the three table entries, the render arrays, the four constants, and the seven paths |
| `object_car_link_fpu.asm` | the `object_car_link` FPU run-time stubs: the no-op init and the truncating `__CHP` |
| `race_panel_2.c` | the rebuilt `race_panel_2` module: the two measured table texts, the `A` buffer, the three title texts, the `%d KMH` value, the two text panels, and the two state panels |
| `race_panel_2_main.c` | the `race_panel_2` test harness: the 0x44-byte record table, the indirect text table, the row cells, the five stubs, and the four paths |
| `ai_update.c` | the rebuilt `ai_update` module: the record loop, the motion advance, the three angle turns, the speed fall, the collision branch, the vertical clamp, the stopped branch, and the publish block |
| `ai_update_main.c` | the `ai_update` test harness: the four records, the target table, the collision outputs, the constants, the two stubs, and the eleven paths |
| `ai_update_fpu.asm` | the `ai_update` FPU run-time stubs: the no-op init and the truncating `__CHP` |
| `sound_bank_load.c` | the rebuilt `sound_bank_load` module: the setup gate, the path build, the sample record loop, the 0x74-byte template copy, the resource read, the type map, and the flags |
| `sound_bank_load_main.c` | the `sound_bank_load` test harness: the setup word, the sample count, the base path, the eight input records, the eight result records, the six stubs, and the five paths |
| `car_setup.c` | the rebuilt `car_setup` module: the index store, the load-flag gate, the slot counter clamp, the SHADOW load, the model index choice, and the model load |
| `car_setup_main.c` | the `car_setup` test harness: the four globals, the 0x590-byte car record, the load stub, and the seven paths |
| `file_error_report.c` | the rebuilt `file_error_report` module: the status read at `+0xac`, the six engine file messages, the interface name at `+0x78`, and the `exit(-2)` call; the if-chain avoids the compiler jump table that the link does not relocate |
| `file_error_report_main.c` | the `file_error_report` test harness: the interface record, the printer stub, the exit stub, and the eight paths |
| `player_car_init.c` | the rebuilt `player_car_init` module: the record copy, the cockpit name build, the cockpit resource load, the cars list read, and the SHADOW and animation object loads |
| `player_car_init_main.c` | the `player_car_init` test harness: the record table, the selected index, the player object, the four stubs, and the six paths |
| `body_point_collision_detect.c` | the rebuilt `body_point_collision_detect` module: the two absolute cosines, the four body slots, the two scaled and truncated offsets, the rotation, the two screen positions, and the contact flags |
| `body_point_collision_detect_main.c` | the `body_point_collision_detect` test harness: the player object, the four body slots, the two cosines, the yaw, the two view offsets, the two position globals, the two stubs, and the six paths |
| `body_point_collision_detect_fpu.asm` | the `body_point_collision_detect` FPU run-time stubs: the no-op init, the truncating `__CHP`, `cos`, and `fabs` |
| `modules/*.json` | the five hundred and five module records: the sources, the compiler, the link, and the run expectations |
| `store.py` | the record store: the schema, the read, the write, the validation, the seed, the edits, the input fingerprint, the provenance field and its status rule, the library field, the extent guard, the optional implementation marker, and the 8.3 output-name check |
| `schema.py` | validate a record against the subset of JSON Schema used by the contracts |
| `harness.py` | the pinned container build and the DOSBox-X run of one module |
| `run.py` | select the records, run the declared checks, print the progress, and write the results |
| `oracle.py` | compare two function bodies with the fixup slots and the direct branch targets normalized |
| `image_compare.py` | compare a rebuilt whole image with the original by region and by byte, and report the coverage |
| `image_plan.py` | derive the whole-image link plan, build the image on the Dosker V2 volume, and write the coverage report |
| `whole_image.py` | build the rebuilt whole image from the original image and the rebuilt module bodies, and write its report |
| `link.json` | the module link order and the unmodeled address ranges of the whole-image plan |
| `view.py` | render the self-contained status page of the store: the provenance panel, the board, the table, the address-space map, the treemap, and the call graph |
| `docs.py` | render the `program-map.md` tables and check the drift |
| `callgraph.py` | build the named call graph from the store and the original executable, and check the drift |
| `callgraph.json` | the direct call edges between named records |
| `triage.py` | triage the records against the provenance evidence, and write it into the records |
| `coverage.py` | report the byte coverage and the record counts by provenance |
| `library.py` | index the period OMF libraries, verify the records, and write the link manifest |
| `library.json` | the link manifest of the verified library records |
| `toolchain.py` | measure the toolchain and flag candidates of each module and write the manifest |
| `toolchain.json` | the toolchain and flag manifest of the measured modules |
| `provenance.json` | the provenance evidence document: the spans and the non-game record entries |
| `diff_module.py` | the module diff; it calls the oracle on the rebuilt and original code |
| `first_difference.py` | build the selected non-strict module-backed records and report the first oracle difference with its source-form idiom |

```sh
python3 tools/rebuild/harness.py build --module free
python3 tools/rebuild/harness.py run --module free
python3 tools/rebuild/run.py run --all
python3 tools/rebuild/run.py run --all --backend dosker --jobs 8 --toolchain-volumes "screamer-watcom-v2-tools,screamer-watcom-v2-tools-1,screamer-watcom-v2-tools-2,screamer-watcom-v2-tools-3,screamer-watcom-v2-tools-4,screamer-watcom-v2-tools-5,screamer-watcom-v2-tools-6,screamer-watcom-v2-tools-7" --original ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE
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
python3 tools/rebuild/docs.py render
python3 tools/rebuild/callgraph.py build
python3 tools/rebuild/callgraph.py check
python3 tools/rebuild/view.py html
python3 tools/rebuild/first_difference.py report --module error_report --out work/rebuild/first-error-report.json
```

The first full pass after a fingerprint change re-verifies every record once.
The `--skip-unchanged` pass then skips every unchanged record.  `store.py
check` validates the refreshed store.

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
`harness.py run` deletes the old output file before the DOSBox-X launch, so a
stale file cannot pass.  A marker matches a complete output line, so an
embedded marker does not pass.

`view.py html` writes five views. The board groups the records by the
program-map section. The table lists one row per record. The map places each
function on an axis of the module address space and groups the functions by
section. The treemap sizes each section and function by the byte span. The call
graph places the named functions in columns by call depth. The five views share
the filters, the selection, and the detail pane.

The page holds a provenance panel above the views. The panel shows one row per
provenance with the record count, the unknown count, the byte bar, and the
verified, rebuilt, and exact byte split. The panel uses the covered byte total,
because the page renders without the game image. The progress bar and the header
count the game function records only. A library, compiler-helper, data, or
not-a-function record stays in its provenance row and out of the game
denominator. The filter row holds a provenance filter. The match counters stay
over every row whose status is not `not_a_function` and that has a result, so a
library record with a result stays in its match bucket. The status page marks a
library record stale by the library source digest, not by the module source
digest.

`callgraph.py build` scans the body of each named record and resolves each
direct call target to the record that starts at or before it. `check` writes
nothing and exits 1 when `callgraph.json` differs from the scan. The view reads
the committed file, so it needs no game image. Run `callgraph.py build` after a
record gains a name or moves.

The seed unions four candidate sources: the `funcs` prologue scan, the direct
call targets of the verified and rebuilt roots, the entry jump at `0x300f8`,
and the exit helper at `0x300d6`.  The target scan uses the capstone
disassembly, so the seed needs the capstone library.

`run.py` uses the strict identity gate by default.  The strict gate accepts an
identity verdict only when the bytes are exact or the only differences are the
link-time addresses.  `--allow-shape` restores the historical gate, which also
accepts a shape match and a reordered instruction sequence.  `--strict` stays
accepted and selects the default gate.  The identity check result holds a
`match` value: `exact-bytes`, `exact-relocations`, `same-shape`,
`same-mnemonics`, or `different`.  The report holds four buckets: `exact`,
`relocation-only`, `shape`, and `behavior-only`.  The `same-mnemonics` match
counts in `shape`.  The input fingerprint covers the record fields that steer
the checks (`address`, `symbol`, `count`, `size`, `checks`, `module`), the
strict mode, and the module toolchain.  The result records the runtime mode.
The runtime mode does not enter the fingerprint, so `--skip-runtime` does not
invalidate a stored result.
`--skip-unchanged` prints the stored verdict, so a stored `fail` prints `FAIL`.
`--recheck-record ADDR`
forces one fresh run and prints the full check output.  `store.py check`
validates every record and module against the JSON Schema contracts, in addition
to the semantic checks.  `store.py set --function 0x2ed77 --implementation
assembly` marks the source language of one record.  The value is `c` or
`assembly`.  The status page shows `asm` for `assembly` and `C` for `c`.  A
function record holds a `provenance` field.  The value is a documentation
field, so it stays out of the input fingerprint.  A `data` or `not_a_function`
provenance requires the `not_a_function` status.

A record with a `library` field holds its original object in that field: the
file, the library digest, the module, the symbol, and the object digest.  The
input fingerprint of a library record covers the canonical `library` field and
the `library.py` tool.  The library mode is `store.run_mode(True, False)`, so
`--allow-shape` and `--skip-runtime` do not change the library fingerprint.

A module recipe holds an optional `toolchain` value, `v2` or `watcom10`.  An
absent value means `v2`.  The value enters the recipe and the input fingerprint.
The period harness tools `harness_dos.py`, `watcom10_setup.py`, and
`toolchain.py` are tool inputs of the fingerprint.

### The provenance triage

The evidence document `tools/rebuild/provenance.json` names the spans and the
records whose provenance is not `game`.  A span holds the address fields `from`
and `to`.  A record entry names the address and carries a `provenance`, a
`reason`, and at least one `finding`, `file`, or `command` evidence item.

The provenance value is one of `game`, `library`, `compiler_helper`,
`not_a_function`, and `data`.

```sh
python3 tools/rebuild/triage.py check --original ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE
python3 tools/rebuild/triage.py check --original ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE --from 0x20000 --to 0x30000
python3 tools/rebuild/triage.py apply --original ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE
```

`check` proves the evidence document and every record.  The bounded form checks
only the records inside `[--from, --to)` and the entries and spans that
intersect the range.  `apply` runs only after a clean `check` and writes the
provenance and the entry evidence into the records through
`store.save_record`.  The analysis count is the `unknown` records with
provenance `game`.  A library or compiler-helper record without a name keeps
the `unknown` status and stays out of the analysis count.

### The coverage report

`coverage.py report` reads the function records and the original image.  It
prints one row per provenance with the columns `provenance`, `records`,
`unknown`, `bytes`, `coverage`, `verified`, `rebuilt`, and `exact`, and one
total line.  The byte span of a record reaches the next record, and the last
record uses its `size`, or one byte.  The denominator is the virtual size of
the code object in the original image.

```sh
python3 tools/rebuild/coverage.py report --original ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE
```

`image_compare.py` is the whole-image gate.  It reports the equal byte count,
one score per region (stub, header, loader tables, fixup section, object pages,
and non-resident names), the differing header and table fields, and the whole
file verdict.  The whole file is exact only when every byte is equal.
`--coverage` prints the coverage table instead: the linked code bytes, the code
gap, the data gap, and the unmodeled ranges.  A row is `identical`, `different`,
`absent`, or `unmodeled`.  With `--plan` it reads the unmodeled ranges from the
link plan.

`image_plan.py` owns the whole-image link plan, the build, and the coverage
report.  `seed` writes `tools/rebuild/link.json`: the module order is the
lowest record address of each module, and the unmodeled ranges are the code
gaps between the module record extents plus the data objects.  `build` compiles
the non-harness sources of the plan on the Dosker V2 toolchain volume and links
`work/rebuild/STARTH.EXE` and `work/rebuild/STARTH.MAP`; a module recipe's
`<module>_main` source is its stand-alone test harness, so the build excludes
it.  The batch writes every compile and the link to `BUILD.LOG`, because
`dosker exec` does not interpret `>` on the command line and the agent returns
the batch output as one control line; the tool copies the log back on a
failure.  The batch sets `DOS4G=QUIET`, because the DOS/4GW banner of every
compile would otherwise exceed the control-line limit.  `coverage` writes
`work/rebuild/image_coverage.json` and prints the region table.  The link now
resolves every symbol, including the compiler and run-time labels, and writes
`work/rebuild/STARTH.EXE`.  The whole image has no data model yet and the module
recipes are stand-alone test units, so the image is a compatibility build: the
coverage verdict is `unmodeled`, the report names the code and data gaps, and
the tool does not claim a pass.  Stage 11 prints the same report when the
rebuilt image and the link plan exist; the report adds no check, so the
pipeline count does not change.  The image check itself runs when the rebuilt
image exists and fails for the compatibility image.  The CI runs the image plan
seed, build, and coverage as a regression.  The `ci_image_gate.py` gate fails
on a false pass and reports the `unmodeled` gap; it accepts only a compare exit
1 with the coverage verdict `unmodeled`.

`memory_runtime.c` and `memory_runtime.asm` hold the first run-time cluster: the
heap and memory helpers that the rebuilt modules call (`heap_alloc`, `heap_free`,
`heap_grow`, `heap_expand`, `probe_free`, `probe_size`, `dos_memory_free`,
`nfree`, `release`, `memset_core`, and the two stack-grow helpers).  The module
has no function record and no behavior check, so it does not enter the verified
count.
The allocator is a compatibility layer until the Watcom nheap is recovered; do
not call it byte-faithful.  A new run-time module enters the link plan only when
it is listed in `image_plan.RUNTIME_MODULES`.

`startup_runtime.c` and `startup_runtime.asm` hold the second run-time cluster:
the C startup helpers, the DPMI polling helpers, the port I/O, the process
terminator, and the cleanup and teardown call sites.  The module is a
compatibility layer too, so it does not enter the verified count.

`input_runtime.c` holds the third run-time cluster: the input apply, read, and
refresh entry points, the joystick and mouse helpers, `wait_for_input`, and the
nine input state globals.  The entry points are inert, so the module does not
enter the verified count either.

`sound_runtime.c` holds the fourth run-time cluster: the ADLIB driver, music
player, sample mixer, and CD audio entry points and the 41 sound state globals.
The entry points are inert, so the module does not enter the verified count.

`game_runtime.c` holds the fifth run-time cluster: the race flow, menu and
overlay dispatch, network lobby, frame and track helpers, and the timer layer.
The entry points are inert, so the module does not enter the verified count.

`physics_runtime.c` holds the sixth run-time cluster: the object list, the map
collision layer, the player and opponent steps, the traffic links, the rotation
helpers, and the vehicle state.  The entry points are inert, so the module does
not enter the verified count.

`misc_runtime.c` holds the seventh run-time cluster: the network race-screen
cases, the CD check, the menu and loading helpers, the race state steps, the
collision cell tests, the sound driver setup, and the volume bar.  The entry
points are inert, so the module does not enter the verified count.

`render_runtime.c` holds the eighth run-time cluster: the drawing, palette,
sprite, PCX, HUD, camera, panel, and view entry points.  The entry points are
inert, so the module does not enter the verified count.

`files_runtime.c` holds the ninth run-time cluster: the file open and close,
the member open, the rename and delete, the resource cache and release, the
stream alloc, release, restore, and seek, the stream setup cases, the replay
helpers, and the table entry and read helpers.  The entry points are inert, so
the module does not enter the verified count.

`data_runtime.c` holds the global data definitions that the whole-image link
reports as undefined: the scalars, the arrays, the pointers, the structures,
the three exit hooks, and the four cdecl functions.  The definitions come from
the top-level declarations of the module test harnesses.  The module is a
compatibility layer, so it does not enter the verified count.

`data_labels_runtime.c` holds the compiler data labels that the module sources
declare `extern`: 684 `DAT_*` address labels, one `PTR_DAT_*` label, and eight
labels whose C identifier starts with an underscore.  Each label is one object.
Its byte size is the widest size that any module declaration or harness
definition needs, and its element width is the widest access, so a scalar view
and an array view share one object and a `double` access starts at an
eight-byte boundary.  Every object starts at zero, so the module is a
compatibility layer and does not enter the verified count.

`formatter.asm` transliterates the Watcom format driver at `0xd68c0`: the
format loop, the field parser call, the conversion call, the padding order,
and the sink loop.  `formatter.c` holds the parser and conversion core behind
the driver: the field parser, the `s`, `c`, `d`, `i`, `u`, `x`, `X`, `o`, and
`p` conversions, the flags, the width, and the precision.  The string sink
writes through the record cursor, and the stream sink writes each byte through
the `FILE` handle.  The `__vsprintf` and `__doformat` labels in
`compiler_runtime.c` call the driver with the two sinks.  The driver matches
223 of 223 instructions and 635 of 641 bytes; the remaining bytes are the
link-time call targets, so the record is `verified` under the strict gate.

`compiler_runtime.c` and `compiler_runtime.asm` hold the compiler and run-time
labels that the module sources and CLIB3R reference: the C main entry `main_`,
the two format entry points `__vsprintf_` and `__doformat_`, the conversion
helper `__cnvs2d_`, the EFG table `_EFG_Format_`, the profiler pointer
`__LpDllName`, the interrupt-7 handlers `__int7` and `__int7_pl3`, and the DLL
startup entry `__DLLstart_` that the V2 startup chain exposes.  The C main
entry calls the rebuilt main invoker; the format and conversion entries return
zero; the table and the pointer start at zero; the interrupt handlers end in
`iret`; the DLL entry reports success.  The module is a compatibility layer, so
it does not enter the verified count.

The link needs `system dos4g`, `option start=_cstart_`, and the `STACK` segment.
The driver output holds the eight register pairs `20 0F`, `40 3F`, `60 01`, `80 3E`,
`E0 0F`, `23 3F`, `43 01`, and `C0 01`, which match the original driver
sequence at `0x14157`.

### The library index

`library.py index` reads the three period libraries `CLIB3R.LIB`,
`MATH387R.LIB`, and `EMU387.LIB`, and writes
`work/rebuild/library-index.json`.  `MATH387R.LIB` is in `LIB386`, not
`LIB386/DOS`, so the tool resolves a library in `--library-dir` and then in
its parent.  The parser walks the OMF records directly, so it needs no
DOSBox-X and no `wlib`.  It decodes LIDATA and LIDATA32, detects the PharLap
class `AA` 4-byte fields, reads the dictionary size as 512-byte blocks, and
masks the object fixup positions in the prefix filter.

The index holds the library digest, the size, the page length, the dictionary
metadata, the module count, and the public symbol count.  An entry holds the
module, the symbol, the segment, the offset, the size, the object digest, the
prefix digest, and the fixups.

The matcher tries the record symbol, the record name with a trailing
underscore, the record name, and the prefix digest matches, in that order.
The identity gate is strict: only `exact-bytes` and `exact-relocations` pass,
and `--allow-shape` does not relax it.  The gate masks the import target
identity and compares the slot offset and the width.  The library bytes stay
out of git.  The index and the records keep the digests instead.

```sh
python3 tools/rebuild/library.py index --out work/rebuild/library-index.json
python3 tools/rebuild/library.py verify --address 0xd1f25 --address 0xc5fe5 --address 0xd429f --address 0x3009b --address 0x4bf64 --address 0x4d32c --address 0xd2008 --original ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE
python3 tools/rebuild/library.py apply --original ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE
```

The apply pass writes a strict library result into the record through
`store.save_record`.  It sets the name, the `library` field, the identity
check, the `verified` status, the result, the source digest, and the input
fingerprint.  A target without a strict pass keeps its stored result.

### The link manifest

`library.py manifest` writes `tools/rebuild/library.json`.  The document holds
`libraries` and `entries`.  `libraries` maps each library file to its digest.
`entries` maps each record address with a `library` field to the five keys
`file`, `sha256`, `module`, `symbol`, and `object_sha256`.

`library.py check-manifest` proves that the manifest agrees with the records.
Every library record has one entry and every entry has a record.  The five keys
and the library digests agree.  Two entries that name the same object hold the
same five keys.  Each library record is `verified`.  Two identical entries for
the same object are valid reuse, because the original links four objects
twice.  The records hold their original library object, the manifest proves
them, and the whole-image build keeps the original bytes of a library-backed
record.

```sh
python3 tools/rebuild/library.py manifest --out tools/rebuild/library.json
python3 tools/rebuild/library.py check-manifest --manifest tools/rebuild/library.json
```

## The period toolchain

The original build uses the Watcom C/C++ 10.0a toolchain.  The game carries the
run-time banner `WATCOM C/C++32 Run-Time system. (c) Copyright by WATCOM
International Corp. 1988-1994.`, which matches the 10.0a run-time library byte
for byte, and the embedded stub is byte-identical to the 10.0a `WSTUB.EXE`
(the marker `WATCOM patch level .a`).  The 10.5 run-time banner ends in
`1988-1995`, so 10.5 is excluded.  The period toolchain runs alongside the
pinned OpenWatcom V2 container; it does not replace it.

| Item | Value |
| --- | --- |
| Source | the Internet Archive item `watcomcc10.0cd-rom`, image `WATCOM_C10A.ISO` |
| Image | 303226880 bytes, SHA-256 `f51ed9358e7eaf6a0d292268bbbc15832530489dd8239a98f6938c244f1736fc` |
| Compiler | `WATCOM C32 Optimizing Compiler Version 10.0a` |
| Host | DOSBox-X, because the tools are DOS programs |
| Layout | `BINB` holds `wcc386`, `wasm`, `wpp386`, `wmake`, `wlib`; `BIN` holds `wlink`, `wstub`, `w32run`, `dos4gw`; `LIB386/DOS` holds `clib3r.lib`; `H` holds the headers |

Setup (writes only under `work/`):

```sh
python3 tools/rebuild/watcom10_setup.py
```

Build one module with the period toolchain:

```sh
python3 tools/rebuild/harness_dos.py build --module free --backend legacy
python3 tools/rebuild/harness_dos.py build --module free --backend dosker
```

The `legacy` value builds under DOSBox-X and reads `TOOLCHAIN_DIR`. The
`dosker` value uses the `freedos:1.3` base and the `screamer-watcom10-tools`
volume read-only on `D:`, sets `WATCOM=D:\WATCOM` and `PATH` to
`D:\WATCOM\BIN;D:\WATCOM\BINB`, stages the sources in `C:\WORK`, links with
`D:\WATCOM\BIN\WLINK.EXE`, and copies the EXE and map out with uppercase 8.3
names. The tool takes no `--toolchain` option. The `dosker` path does not read
`work/watcom10`. The exit codes are 0 on success, 2 for a build failure or a
bad argument or a missing record, and 3 for an absent environment; the tool
does not use 1.

The period link uses the standard run-time library (the default libs), because
that is the flow that produces a runnable DOS/4G executable.  The module symbol
comes from the linker map, so the diff reads it as usual.  The period link
takes one `file` directive per object, and the response file is generated by the
harness.  The harness copies each source to an indexed 8.3 name (`S0.C`, `S1.C`,
...), because the DOS tools truncate a long name to eight characters and a
module source and its test harness would otherwise share one name.  A source
may hold a `period_flags` list, which replaces its `flags` for the period
harness; the V2 harness keeps `flags`.  No record needs it now:
`memory_available` uses `-od` for both harnesses, and both harnesses match the
original instruction sequence.  The `list_destroy` module uses the hand-written
`list_destroy.asm` with `wasm` instead of the C source, because every tested
compiler (9.01d, 9.5, 10.0, and 10.0a) puts the return temporary in the highest
local slot.  The assembly pins `list` at `[ebp-8]`, `unused` at `[ebp-4]`, and
the return temporary at `[ebp-0xc]`, and it reaches 25 of 25 instructions and 51
of 54 bytes; the three differing bytes are the `free` call displacement, a
link-time address that the oracle normalizes.  The C source stays alongside as
the reference version.  See the findings sections "The list_destroy local slot
order under the period 10.0a compiler", "The initial 10.0 compiler and the
list_destroy slot order", "The Watcom 9.5 compiler and the list_destroy slot
order", "The Watcom 9.01d compiler and the list_destroy slot order", and "The
hand-written list_destroy assembly matches the original".  `error_report` uses
`-of+ -ot` for both harnesses, because the original keeps an EBP frame and
expands every case body.  The `frame_step` module uses the hand-written
assembly, because the V2 `-of+` epilogue adds `mov esp,ebp`; see the finding
"The hand-written frame_step assembly matches the original".  The `video_fill`
module uses the hand-written assembly for the same reason, because the V2
`-of+` epilogue adds `lea esp,[ebp-8]`; see the finding "The hand-written
video_fill assembly matches the original".  The `hud_update` module uses the
hand-written assembly for the same reason, because the V2 `-of+` epilogue adds
`mov esp,ebp`; see the finding "The hand-written hud_update assembly matches
the original".  The `music_bank_reset` module uses the hand-written assembly
because the V2 `-of+` build drops the argument slot and its reloads; see the
finding "The hand-written music_bank_reset assembly matches the original".  The
`stream_status` module uses the hand-written assembly because the V2 `-of+ -od`
build changes the prologue order, the local offsets, and the epilogue; see the
finding "The hand-written stream_status assembly matches the original".  The
`engine_shutdown` module uses the hand-written assembly because the V2 `-of+`
epilogue adds `mov esp,ebp`; see the finding "The hand-written engine_shutdown
assembly matches the original".

The module rebuild:

```sh
python3 tools/rebuild/diff_module.py \
    --original ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE \
    --original-address 0x300ec \
    --original-end 0x300f8 \
    --rebuilt work/rebuild/free.exe \
    --rebuilt-map work/rebuild/free.map \
    --rebuilt-symbol free_

python3 tools/rebuild/diff_module.py \
    --original ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE \
    --original-address 0x300be \
    --rebuilt work/rebuild/exitmod.exe \
    --rebuilt-map work/rebuild/exit.map \
    --rebuilt-symbol exit_

python3 tools/rebuild/diff_module.py \
    --original ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE \
    --original-address 0x300d6 --count 6 \
    --rebuilt work/rebuild/exitmod.exe \
    --rebuilt-map work/rebuild/exit.map \
    --rebuilt-symbol exit_flush_

python3 tools/rebuild/diff_module.py \
    --original ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE \
    --original-address 0x3009b \
    --rebuilt work/rebuild/prtfmod.exe \
    --rebuilt-map work/rebuild/printf.map \
    --rebuilt-symbol printf_
```

The diff reads the original address from the command line and the rebuilt
address from the linker map.  `--original-end ADDR` bounds the original body at
a half-open address, so the body covers every reachable instruction.  The
record `size` supplies the bound: the end is the record address plus the size.
The tool exits with code 0 when the default gate passes.  The `run.py` identity
gate is separate: it uses the strict list by default and the historical list
under `--allow-shape`.  `diff_module.py` still exits 0 when
`oracle.passes_default` is true.  The oracle exposes `passes_strict` and
`passes_default`.
`oracle.py` masks every byte that an LE fixup slot controls and every byte that
encodes a direct branch target.  It compares the remaining bytes in instruction
order.  An intra-function branch target compares by instruction position, and a
target outside the body stays masked.  An internal fixup target compares by
symbol and addend when both sides resolve a symbol, and by kind and width
otherwise.  A one-sided symbol is a limitation: the two images have no common
symbol table for it.  An imported target compares by module and ordinal or name
offset.  A relocation-only difference passes the strict gate.  A reordered,
inserted, or non-relocation difference does not.

The rebuilt `free` holds `85 c0`, `0f 85 <rel32>`, and `c3`; the original holds
`85 c0`, `0f 85 14 1f 0a 00`, and `c3`.  The direct branch target is masked, so
the verdict is `the instruction sequences match; the differing operands are the
link-time addresses`, and the strict gate passes.  The `exit` function and its
helper match in the same way: 8 of 8 instructions and 6 of 6 instructions, and
the two hook slots are relocation slots.

The rebuilt `printf` holds 34 bytes and 13 instructions, the same as the original,
and no EBP frame.  Three instructions come in a different order, because the V2
register allocator spills the argument list before it loads the arguments.  The
oracle reports `the instruction shapes match; the differing bytes are not
relocations`.  The `diff_module.py` default gate passes the record, and the
strict gate fails it.

The `exit` test program carries the name `exitmod.exe`, because the DOS shell reads
`exit` as its own command and leaves the session.  The `printf` test program carries
the name `prtfmod.exe`, and its output file carries the name `prtf_out.txt`, because
DOS keeps only the first eight characters of a file name.  The store rejects a
module whose `run.output` does not fit 8.3, and it rejects a `run.command` whose
redirect target differs from the output.  The unit suite checks every shipped
recipe.

## The toolchain matrix

`toolchain.py` records the best measured compiler and flags for each module.  A
module recipe holds an optional `toolchain` value: `v2` for the pinned OpenWatcom
V2 harness and `watcom10` for the period harness.  An absent value means `v2`.
The runner selects the harness from this field.  The behavior check always uses
the V2 harness, because the period harness has no run command.

The matrix tries the existing source flags first, then five default flag sets:
`-of+`, `-od`, `-of+ -oi`, `-of+ -ot`, and the empty set.  It drops a duplicate
of the existing per-source flag list.  It tries `v2` first and `watcom10`
second, and it stops a toolchain at the first byte-identical match.

The rank is the match value, then fewer differing bytes, then fewer differing
instructions, then the earlier candidate.  The rank stays bytes-first.  A strict
match is preferred but not required, so a shape or different row can win when
it is the best measured row.  A failed or skipped build ranks after every
measured identity result.  The matrix writes the winner through
`store.save_module`.  The merged tree added 96 recipes with no `toolchain`
field; `migrate` writes the default `v2` value into them, so the matrix now
measures 484 recipes.

The full report stays under `work/rebuild/toolchain-matrix.json`.  The committed
manifest is `tools/rebuild/toolchain.json`.  It holds 484 rows after the
follow-up: one row per measured module and one `unmeasured` row for a module
with an identity record and no measured result.  A module with no identity
record has no row.  Stage 12 runs `toolchain.py check-matrix`, so it needs no
Docker, no DOSBox-X, and no period toolchain.

The matrix needs Docker, DOSBox-X, and the period toolchain.  Use `--only-missing`
with `--resume MANIFEST` to continue an interrupted pass.  `--dry-run` writes the
report and no module.

```sh
python3 tools/rebuild/toolchain.py migrate [--check]
python3 tools/rebuild/toolchain.py matrix (--module NAME | --all) \
    [--toolchain NAME] [--manifest PATH] [--only-missing] [--resume PATH] \
    [--original PATH] [--timeout SECONDS] [--dry-run] [--out PATH]
python3 tools/rebuild/toolchain.py report
python3 tools/rebuild/toolchain.py manifest --report work/rebuild/toolchain-matrix.json
python3 tools/rebuild/toolchain.py check-matrix --manifest tools/rebuild/toolchain.json
```

## The first-difference report

`first_difference.py` selects the module-backed function records whose identity
check is not strict.  It builds each selected module, compares the rebuilt body
with the original body through `oracle.py`, and reports the first difference
with its source-form idiom.

[Source forms](source-forms.md) is the source-form idiom catalogue.  It holds
one section per known source form with the compiler and flag condition, the
object-code effect, the census, the evidence, and the first-difference
signature.

The report document holds the date, the original path and its SHA-256 digest,
one row per selected module, and a `summary`.  A row holds the module, the
record address, the symbol, the toolchain, the sources, the build verdict, the
match, the four counts, the first difference, the sequence index, the idiom,
the original and rebuilt instruction pair, `record_size`, `original_size`,
`rebuilt_size`, and the `family`.  The first difference is the true sequence
difference: the tool walks the two instruction lists in order and reports the
first index where the text differs.  An insertion or a removal therefore shows
the measured pair at that point, not an empty difference list.  The row holds a
null pair when the first difference has no instruction index.

The `family` value classifies the body size: `unmeasured` when the record has
no `size`, `aligned` when the rebuilt byte sum equals the record span, `smaller`
and `larger` against the original byte sum, and `padding` when the rebuilt body
equals the original body below the record span.  A failed or skipped build
holds the `unmeasured` family and the `other` idiom.

The `summary` holds the module count, the family counts, the idiom counts, the
first-index-zero count, and the instruction-count difference count.

The eleven idiom names are `local slot order`, `constant operand`,
`instruction encoding`, `instruction selection`, `basic-block order`,
`relocation target`, `register save order`, `frame size`, `instruction count`,
`match`, and `other`.  A `mask:` difference is a `constant operand`, and a
relocation-slot difference also produces a `mask:` difference.  That overlap
is a limitation of the classification.  The three newer names are `register
save order` for a `byte 0:` difference on two 32-bit `push` instructions,
`frame size` for a `byte 2:` difference on two `sub esp, imm` instructions,
and `instruction count` for an `instruction count:` difference.

The report skips a record that carries a `library` field, a record with no
identity result, a strict record, and a record with no module or symbol.  The
library exclusion keeps the verified library objects out of the source-form
census.

The tool writes `work/rebuild/first-differences.json` by default.  It writes no
store record.  It is not a stage, so it adds no stage check.  The tool enters
the syntax gate only.

```sh
python3 tools/rebuild/first_difference.py report \
    (--module NAME | --all) [--original PATH] [--out PATH]
```

Exit code 0 when every selected row builds, 1 when a selected row fails or
skips its build, and 2 on a bad input.

## The whole-image build

`whole_image.py` builds the rebuilt whole image from the original image and the
rebuilt module bodies.  It is an in-place relocating build.  It uses the
original `STARTH.EXE` as the container and keeps the stub, the header, the data
objects, and the library bytes.  It places each rebuilt module body at its
original address.

The module order is the original address order of the lowest identity record of
each module.  A module with no symbol record is excluded.

The fit rule patches a module when the sum of the rebuilt instruction sizes
equals the record `size`, or when a shorter body ends in `ret` and the record
tail keeps its original bytes, and every absolute operand relocates.  The
relocation rule copies the original internal 4-byte slot bytes.  It rewrites a
direct relative branch or call from the rebuilt symbol at the target to the
unique original symbol of the same name.  An unmapped or ambiguous branch
symbol keeps the original branch target.  A non-internal slot, a width other
than 4, an instruction misalignment, or a difference outside a rewritten
operand skips the module as a body difference.  The original fixup section
stays valid, so the build does not rewrite it.

A strict padded body whose byte sum equals the original body byte sum and lies
below the record size keeps the original body bytes.  The build starts that row
in `reuse` mode, holds `fit` false, and counts it as `reused`.  The `mode` and
`outcome` fields carry the acceptance: `write` with `patched`, or `reuse` with
`reused`.

A record that carries a `library` field keeps the original library bytes.  The
build skips it with the reason `the original library bytes stay` and does not
read `library.json`, because the record field is the evidence and
`library.py check-manifest` proves the records.

A skipped module keeps the original bytes and records its reason.  The row holds
`reason` with the fit text, the shape text, the library text, or the error text.
A patched row holds no `reason`.

The build writes `work/rebuild/STARTH.EXE` and `work/rebuild/whole-image.json`.
The report holds the date, the original path and digest, the image path and
digest, one row per module, the `patched`, `reused`, `skipped`, and
`relocated` counts, the byte `score`, the `relocation_incomplete` and
`body_differences` module lists, and `runnable`.  The `runnable` value is true
only when the image is byte-identical.  A row holds the module, the address,
the size, the toolchain, the sources, the build verdict, the fit, the fit
reason, the rebuilt size, the original size, the relocated count, the mode, the
outcome, and the reason of a skipped row.  The build writes no store record.

Stage 11 is a score gate.  It always scores the rebuilt image and fails when the
image is missing or unreadable.  It passes on a byte score, including when the
images differ.  The exact oracle remains the tool exit code.

```sh
python3 tools/rebuild/whole_image.py --all
python3 tools/rebuild/whole_image.py --module NAME [--module NAME]
```

## The compiler options

The original game files were built with the Watcom stack-frame option `-of+`, and the
run-time library files were not.  A game file rebuild therefore adds `-of+`:

```sh
wcc386 -bt=dos -s -zq -of+ -fo=/w/module.obj module.c
```

The option reproduces the original `push ebp`, `mov ebp,esp` frame.  One difference
stays: for a function that does not change ESP, OpenWatcom V2 adds `mov esp,ebp` to the
epilogue, and the original compiler omits it.  A run-time or library file rebuild
takes the default, no frame, because those modules carry a register-save prologue.

The `engine_shutdown` module is the first game file to test the option:

```sh
python3 tools/rebuild/diff_module.py \
    --original ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE \
    --original-address 0x128ac \
    --rebuilt work/rebuild/shutmod.exe \
    --rebuilt-map work/rebuild/shutdown.map \
    --rebuilt-symbol engine_shutdown_
```

The rebuild holds 54 bytes and 15 instructions against the original 52 bytes and 14
instructions, and the diff names the difference: `the rebuilt module holds one
instruction the original does not: mov esp, ebp`.  The frame and the eight calls match,
the run writes the markers `1` to `8` in order, and no compiler option removes the
restore, so the C rebuild stays open as a byte-level match.  The hand-written
assembly source `shutdown.asm` holds the original body exactly, and the module is
`verified`; see the finding "The hand-written engine_shutdown assembly matches the
original".

The `memcpy` module is the first exact match:

```sh
python3 tools/rebuild/diff_module.py \
    --original ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE \
    --original-address 0x8c150 \
    --rebuilt work/rebuild/memmod.exe \
    --rebuilt-map work/rebuild/memcpy.map \
    --rebuilt-symbol memcpy_
```

The diff reports 14 of 14 bytes equal and the verdict `the modules are
byte-identical`.  The module copies through `rep movsd`, which reads through `DS:ESI`
and writes through `ES:EDI`, so the harness start code sets `ES` to `DS`; without that
step the copy reads the source and writes to the wrong segment, and the target stays
zero.  The run then prints the target bytes `A` to `H` and the flag `Y`.

The start stub also runs a segment guard before `main_`.  The guard writes a pattern to
the stack through `ES:EDI` and reads it back through `DS:ESI` and through `SS:ESP`.  When a
read differs, the segments do not describe the same memory, so the harness spells
`SEGFAIL` on the screen through the BIOS teletype, which needs no segment setup, and exits
with the code 1.  The guard is silent when the segments agree.

## Host tools

| Tool | Version | Use |
| --- | --- | --- |
| `python3` | 3.14.7 | project tools |
| `capstone` | 5.0.9 | x86 disassembly library |
| `dosbox-x` | 2026.10.01 | DOS emulator with a debugger |
| `dosker` | 0.1.5 | DOS container runtime |
| `qemu-system-i386` | 11.1.3 | the Dosker QEMU engine |
| `mcopy`, `mdir` | mtools | the V2 toolchain volume |
| `objdump` | LLVM 21.1.8 | object inspection |
| `otool`, `nm`, `strings`, `xxd` | macOS | binary inspection |
| `hdiutil` | macOS 15.5 | ISO mount |
| `xar`, `tar` | macOS | package extraction |

## Debugger control

The bundled DOSBox 0.74-2 carries no debugger.  The project uses DOSBox-X
from Homebrew.  DOSBox-X connects to a control socket on `127.0.0.1:<port>`
when the `[dosbox] mcp_server` option is set.  The protocol is line based:

```text
REQ <id> PING                 -> BEGIN <id> OK / PONG / END <id>
REQ <id> BREAK                -> break into the debugger
REQ <id> EXEC <debug command>  -> run one debugger command
```

`tools/dosboxx_control.py` is the server side of the protocol.  It listens
on the port, sends requests, and prints the responses.  It holds three
commands:

```sh
python3 tools/dosboxx_control.py listen --port 9876
python3 tools/dosboxx_control.py run --port 9876 \
  --command BREAK --command "EV CS EIP"
python3 tools/dosboxx_control.py script --file SCRIPT \
  --port 9876 --cwd WORKDIR \
  --launch "dosbox-x -nogui -break-start -conf probe.conf -conf game.conf"
```

The `script` command runs a session script.  It starts DOSBox-X when
`--launch` is given, and it attaches to a running DOSBox-X when `--launch`
is absent.  The script holds one command per line:

| Command | Effect |
| --- | --- |
| `break` | break into the debugger |
| `clear` | clear the captured emulator output |
| `exec <command>` | run one debugger command |
| `expect <text>` | fail when the last response lacks the text |
| `note <text>` | print a note |
| `read <register> ...` | read registers |
| `show` | print the captured emulator output |
| `sleep <seconds>` | wait |
| `stop` | end the script |
| `wait <marker> [timeout]` | wait for a marker in the emulator output |

The tool exits with code 0 when every step succeeds.  It exits with code 1
when a step fails.  `tools/scripts/example_session.dbg` is a working example.

```sh
python3 tools/dosboxx_control.py script \
  --file tools/scripts/example_session.dbg \
  --port 9876 --cwd work/entry/run \
  --launch "dosbox-x -nogui -break-start -conf ../probe.conf -conf game/dosboxScreamer_single.conf"
```

`tools/entry_probe.py` runs the game in DOSBox-X, breaks into the debugger,
sets an interrupt breakpoint on the game stub's DOS4GW exec call
(`BPINT 21 "4B"`), and starts a CPU instruction log.  The tool reads the
growing log, reports the first game instruction, and then stops the emulation.
The log scan skips each run of equal lines, because the debugger repeats an
instruction a varying number of times.  The log budget is 0x400000
instructions, because a smaller budget can stop in the DOS/4GW loader before
the game entry.  The tool needs a terminal for the
DOSBox-X debugger, so it runs the emulator under a pseudo terminal.  It writes
only under `work/`.  It exits with code 0 when it finds the entry and code 1
when it does not.

```sh
python3 tools/entry_probe.py \
  --game-dir ~/Documents/Screamer.app/Contents/Resources/game
```

A run takes about 15 seconds.  It reports the entry, for example:

```text
found: True
selector: 0150
eip: 1F20F8
instruction: jmp  short 001F2170 ($+76)
```

Useful debugger commands: `EV CS EIP` reads the current address, `CPU` shows
the CPU state, `GDT` lists the descriptors, `BPLIST` lists breakpoints,
`BPDEL *` removes all breakpoints, `LOGS <count>` writes an instruction log
to `LOGCPU.TXT` in the DOSBox-X working directory.

### `tools/pipeline_check.py`

The tool runs every stage of the pipeline and checks that the stages agree: the
syntax gate, the inventory, the CD image, the LE parser, the entry probe, the
debugger session script, the cross-check between the file view and the run-time
view, the three-tool cross-check, the container member probe, the sound bank
decode, the record run, and the store check.  Stage 8 compares the entry, the
page-0 mapping, the main function, and the main caller from `le.py`, radare2,
and Ghidra.  It adds exactly four checks.  The check pins the reference values
from the reference pages.  The tool exits with code 0 when every check passes.
The record run is skipped when Docker is missing.  Stage 11 accepts a stored
`fail` as the expected result and still shows `FAIL`.  After the record run,
stage 11 always scores the rebuilt whole image.  A missing or unreadable image
is a failure.  Exit code 0 or 1 passes with the score, and exit 2 fails with
the error line.
The member probe stage
caps the probe at the 55-open demo window and repeats it once when the control
connection closes or times out before the first member, because that failure is
transient.  It also repeats the probe once when a mid-run timeout ends the run
before the sample loads, because the fallback then makes the run look
successful.  The tool checks the debugger control port before the run-time
stages: when another process holds the port, it prints a clear error and exits
with code 2 before any stage.  Before any stage it also refuses a missing game
directory, a missing reference executable, a reference executable that does not
parse as an LE image, and a work root it cannot create, with the same exit
code.  Use `--port` to pick another port.  It also refuses a missing capstone
library, radare2, or Ghidra setup, unless `--skip-cross` is set.

```sh
python3 tools/rebuild/harness.py build --module driver
nix develop .#cross-check --command python3 tools/rebuild/whole_image.py --all
nix develop .#cross-check --command python3 tools/pipeline_check.py \
  --game-dir ~/Documents/Screamer.app/Contents/Resources/game \
  --record-timeout 7200
```

The record run of stage 11 builds and runs every module record.  It runs four
records in parallel with `--jobs 4`; a build lock keeps the shared Docker work
directory serial, and the behavior runs overlap.  Use `--record-timeout` to
raise the budget of that one subprocess; the default is 3000 seconds:

```sh
python3 tools/pipeline_check.py \
  --game-dir ~/Documents/Screamer.app/Contents/Resources/game \
  --record-timeout 7200
```

A full run in the `cross-check` shell reports 666 checks.  `--skip-cross` skips
stage 8 and the tool preflight, so the run reports 662 checks.  `--skip-runtime`
skips stages 5, 6, 7, and 9 and still runs stage 8, so the run reports 651
checks.  Both flags report 647 checks and take about 18 minutes.  The
whole-image build stales the record fingerprints, because the module maps hold
a build timestamp, so the record stage re-runs every record.  The full and
`--skip-cross` checks take about 57 minutes.  The whole-image stage adds one
counted check.

The checks and the status page run in these places:

- the `.githooks/pre-commit` hook regenerates `work/rebuild/status.html` before
  every commit,
- the CI `status` job regenerates the page into `_site/index.html` on every push
  and pull request, publishes it as the `rebuild-status` artifact, and packages
  the site for GitHub Pages on a push to `master`,
- the CI `deploy` job publishes the packaged site to GitHub Pages after the
  syntax gate passes on `master`.  The page is
  <https://i-zhirov.github.io/screamer_re/>.  The Pages source is
  `GitHub Actions`.
- GitHub Actions runs the syntax gate and the unit suite on every push and pull
  request,
- GitHub Actions runs the full check on a self-hosted runner that holds the
  game and DOSBox-X.  Register the runner with the labels `macOS` and
  `screamer-artifacts`, and set the repository variable `SCREAMER_SELF_HOSTED`
  to `true` to enable the job.
- The CI `dosker-linux` job runs on a self-hosted Linux x86_64 runner with the
  labels `linux` and `screamer-artifacts`.  It installs the pinned Dosker and
  QEMU, seeds `work/dosker/DOS4GW.EXE` from the repository variable
  `SCREAMER_EXTENDER_URL` on a cache miss, restores the image store with
  `actions/cache@v4` over `work/dosker/root`, `work/dosker/setup.json`, and
  `work/dosker/DOS4GW.EXE`, and runs the record checks, the free parity, and
  the whole-image regression.  The cache key is
  `dosker-${{ runner.os }}-0.1.5-` plus the digests of the four Doskerfile
  sources, and the restore prefix is `dosker-${{ runner.os }}-0.1.5-`.
- The CI `dosker-macos-nightly` job runs on the macOS arm64 runner at 03:00 UTC
  and runs the record checks.  It restores the same image store.
- Both jobs link `$HOME/Documents/Screamer.app/Contents/Resources/game` to the
  game directory when the two differ, because `harness.py` reads the shipped
  `DOS4GW.EXE` from `store.DEFAULT_ORIGINAL.parent`.  The Linux job requires
  DOSBox-X 2026.10.01 on the runner and verifies it with `dosbox-x --version`;
  the extender setup does not need it.  The repository variables hold the
  release, the toolchains, the game directory, and the extender.  See
  [CI parity](ci-parity.md).

The Linux runner installs `qemu-system-x86` at the repository variable
`SCREAMER_QEMU_VERSION` and uses `curl`, `tar`, and `sha256sum`.  The macOS
runner uses Homebrew QEMU.  Both verify `qemu-system-i386 --version`.  The
recorded Linux QEMU version is in `work/ci/parity.json` and
[`ci-parity.md`](ci-parity.md).  The Linux runner provides DOSBox-X 2026.10.01
and the job verifies `dosbox-x --version`; the Docker baseline and the legacy
free run need it.

The `dosbox-debugger` agent skill carries the generic workflow: the
connection direction, the terminal requirement, the command list, and the
common traps.  Use the skill for another DOS program.  Use this page for the
project commands.

## Development environment

`flake.nix` pins the project tools for a Nix shell:

```sh
nix develop
r2 -v
```

The shell provides Python 3.14.8, capstone 5.0.9, and radare2 6.2.4.
`flake.lock`
pins the nixpkgs revision.  DOSBox-X stays on Homebrew, because the run-time
probe depends on the debugger control socket of the tested version.

The full check runs in the `cross-check` shell.  It carries Python, capstone,
radare2, Ghidra, `curl`, and `unzip`:

```sh
nix develop .#cross-check --command sh tools/ghidra/install_loader.sh
python3 tools/rebuild/harness.py build --module driver
nix develop .#cross-check --command python3 tools/rebuild/whole_image.py --all
nix develop .#cross-check --command python3 tools/pipeline_check.py \
  --game-dir ~/Documents/Screamer.app/Contents/Resources/game \
  --record-timeout 7200
```

## Static cross-check with radare2

radare2 carries a native LE parser (`bin_le`).  Use it to cross-check the
project
parser and to recover functions that the `le.py` prologue scan misses:

```sh
r2 -A -q -c "ie" -c "iS" -c "afl" -c "q" STARTH.EXE
r2 -A -q -c "s 0x10020; pdf" -c "q" STARTH.EXE
```

The addresses are module addresses.  They agree with `tools/le.py` and with the
run-time log.  Stage 8 now enforces the three views.  It compares the entry,
the page-0 mapping, the main function, and the main caller from `le.py`,
radare2, and Ghidra.  See
[Program map](program-map.md) for the recovered structure and
[Findings](../explanation/findings.md) for the cross-check table.

The cross-check writes `r2.txt`, `r2.err`, `ghidra.txt`, `ghidra.err`, and
`ghidra.log` under `<work-root>/cross-check/`.  The stderr files and the
Ghidra log stay after a failed run.  `identity.sh --log PATH` selects the
Ghidra log path.

## Decompilation with Ghidra

Ghidra needs an LX/LE loader for the DOS/4GW executables.  Without the loader,
Ghidra reads the file as a 16-bit MZ image and misses the 32-bit code.  The
`ghidra` dev shell pins Ghidra 12.0.4, because the loader extension is released
for the 12.0.x series.  Ghidra 12.1.x removed an API the loader uses.

Install the loader once per user:

```sh
nix develop .#ghidra --command sh tools/ghidra/install_loader.sh
```

Check the installed loader without a download:

```sh
nix develop .#cross-check --command sh tools/ghidra/install_loader.sh --check
```

Check the full Ghidra setup:

```sh
nix develop .#cross-check --command sh tools/ghidra/identity.sh --check
```

The script downloads the `yetmorecode/ghidra-lx-loader` release into
`work/ghidra/`
and installs it into the Ghidra user directory.  The Nix store is read-only, so
the
extension lives outside the store.  The user directory is
`~/Library/ghidra/ghidra_12.0.4_NIX` on this host.

Decompile the functions that contain the given addresses:

```sh
nix develop .#ghidra --command sh tools/ghidra/decompile.sh 0x10020 0x2ecf8
```

The script imports the executable into the `work/ghidra/proj` project, runs the
`tools/ghidra/DecompileFunctions.java` script, and writes the decompiled C to
`work/ghidra/decompiled.txt`.  Set `SCREAMER_EXE` to use another executable.

List every reference to an address, for example to resolve a string that a fixup
points at:

```sh
nix develop .#ghidra --command analyzeHeadless work/ghidra/proj Screamer \
  -import ~/Documents/Screamer.app/Contents/Resources/game/STARTH.EXE -overwrite \
  -scriptPath tools/ghidra \
  -postScript FindReferences.java 0x1000a3
```

The loader applies the LE fixups, so a reference that is a low offset in the
file
resolves to the full address.  radare2 needs `-e bin.relocs.apply=true` for the
same
result.

The loader reports the same addresses as `tools/le.py` and radare2, so the three
views agree.  Stage 8 now enforces the three views on every full run.  See
[Program map](program-map.md) for the named functions.

## Run the game

The installed bundle runs the game:

```sh
open ~/Documents/Screamer.app
```

The bundle carries a universal DOSBox binary with `x86_64`, `i386`, and
`ppc7400` slices.  On Apple silicon the `x86_64` slice runs through
Rosetta 2.  The host accepts x86_64 binaries, and the bundled DOSBox runs.

The single-player path runs:

```sh
cd ~/Documents/Screamer.app/Contents/Resources
DYLD_LIBRARY_PATH=./dosbox ./dosbox/dosbox \
  -conf game/dosboxScreamer.conf \
  -conf game/dosboxScreamer_single.conf
```

## REA status

REA opens Mach-O targets, for example
`~/Documents/Screamer.app/Contents/MacOS/Launcher`.  REA does not open the
DOS LE executables.  Each `open_binary` call on `STARTH.EXE` and
`DOS4GW.EXE` fails with this error:

```text
MCP error -32602: Structured content does not match the tool's output schema
```

REA also reports the PKG root hash only.  The package child inventory
requires a native macOS adapter.

The project therefore carries its own LE parser in `tools/le.py`.  Use REA for
Mach-O targets and for package identity; use the project tools for DOS LE
targets.

## Limits

- The capstone bindings load through ctypes.  A host without the capstone
  library cannot disassemble.
- `tools/le.py` covers LE images only.  It rejects LX images and does not
  decode the embedded HMI drivers.
- The tool does not apply fixups.  It decodes the fixup records into
  `Relocation` slots through `relocations()` and exposes the raw fixup section
  through `fixup_section()`.
- The tool does not decompress iterated pages.
