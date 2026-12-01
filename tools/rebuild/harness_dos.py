"""Build one rebuilt module with the period Watcom C/C++ 10.0a toolchain.

The original game carries the Watcom 10.0a run-time banner, so the period build
uses the Watcom C/C++ 10.0a toolchain.  The DOS tools of that toolchain (wcc386,
wasm, wlink) run under DOSBox-X, because they are DOS programs.  This tool reads
the module record, compiles the sources with the period compiler, links the
executable and the map with the period linker, and writes them under
`work/rebuild/`.  The link uses the standard run-time library (the default
libs), because that is the flow that produces a runnable DOS/4G executable; the
module symbol comes from the linker map, so `tools/rebuild/diff_module.py` reads
it as usual.

The toolchain runs alongside the pinned OpenWatcom V2 container of
`tools/rebuild/harness.py`; it does not replace it.

The 10.0a `wasm` needs the `-fp3` level to assemble the FPU stubs, because the
assembly sources select `.386` without `.387`.

Usage:
    python3 tools/rebuild/harness_dos.py build --module NAME [--backend dosker|legacy]
        [--dosker PATH] [--data-root PATH] [--timeout SECONDS] [--recipe PATH]
    python3 tools/rebuild/harness_dos.py digest --module NAME

The `legacy` backend drives DOSBox-X with the extracted toolchain under
`work/watcom10`.  The `dosker` backend starts the `freedos:1.3` base with the
`screamer-watcom10-tools` volume read-only on `D:` and reads no `work/watcom10`.
The build command reads the stored module record by default.  With `--recipe`,
it reads the module recipe from the explicit path instead.  The command removes
the old outputs first, and it raises an error when the build log holds a compile
or a link failure, so a failed build cannot look like a pass.

Exit code 0 on success, 2 on a build failure (a compile or a link failure) or a
missing module record, and 3 when DOSBox-X, the period toolchain, the Dosker
binary, or the 10.0a volume is missing, because a missing engine is a skip.
"""
from __future__ import annotations

import argparse
import hashlib
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import dosker  # noqa: E402
import store  # noqa: E402

REPOSITORY_ROOT = Path(__file__).resolve().parent.parent.parent
REBUILD_DIR = Path(__file__).resolve().parent
WORK_DIR = REPOSITORY_ROOT / "work/rebuild"
TOOLCHAIN_DIR = REPOSITORY_ROOT / "work/watcom10"
DOSBOX = "dosbox-x"
CONF_NAME = "dos_build.conf"
RSP_NAME = "dos_link.rsp"
LOG_NAME = "dos_build.log"
MAP_NAME = "M.MAP"
WCC_FLAGS = ("-bt=dos", "-s", "-zq", "-i=C:\\WATCOM\\H")
WASM_FLAGS = ("-bt=dos", "-zq", "-fpi87")
DOSKER_TOOLCHAIN10_VOLUME = "screamer-watcom10-tools"
DOSKER_TOOLCHAIN_DRIVE = "D:"
DOSKER_TOOLCHAIN_ROOT = "D:\\WATCOM"
DOSKER_WORK_DIR = "C:\\WORK"
DOSKER_STAGE = REPOSITORY_ROOT / "work/dosker/stage"
DOSKER_WCC_FLAGS = ("-bt=dos", "-s", "-zq", "-i=D:\\WATCOM\\H")
DOSKER_WASM_FLAGS = ("-bt=dos", "-zq", "-fpi87")


def object_name(index: int) -> str:
    return f"O{index}.OBJ"


def remove_stale_artifacts(module: dict) -> None:
    """Remove a previous module artifact so a failed build cannot pass."""
    names = [module["exe"], MAP_NAME]
    if "map" in module:
        names.append(module["map"])
    for name in names:
        path = WORK_DIR / name
        if path.is_file():
            path.unlink()


def source_name(index: int, source: dict) -> str:
    """The DOS copy name of a source, safe for the 8.3 name limit.

    The DOS tools truncate a long name to eight characters.  A module source and its
    test harness, for example `shutdown.c` and `shutdown_main.c`, then share the name
    `SHUTDOWN.C`, and the compiler reads the first file twice.  The index prefix keeps
    the copy names unique.
    """
    suffix = ".ASM" if source["compiler"] == "wasm" else ".C"
    return f"S{index}{suffix}"


def compile_line(source: dict, index: int) -> str:
    compiler = source["compiler"]
    flags = list(WCC_FLAGS if compiler == "wcc386" else WASM_FLAGS)
    flags += list(source.get("period_flags", source.get("flags", [])))
    return " ".join([compiler, *flags, f"-fo=D:\\{object_name(index)}", source_name(index, source)])


def link_rsp(module: dict, count: int) -> str:
    """The wlink response file: the standard run-time, one `file` per object.

    The wlink 10.0a `file` directive takes one object, so the objects are
    repeated.  The map name is short, because the linker truncates long names;
    the harness copies the map to the record name afterwards.
    """
    lines = ["system dos4g", "option quiet"]
    if "map" in module:
        lines.append(f"option map=D:\\{MAP_NAME}")
    lines.append(f"name {module['exe']}")
    lines += [f"file {object_name(index)}" for index in range(count)]
    return "\n".join(lines) + "\n"


def conf_text(module: dict, count: int) -> str:
    lines = [
        "[dosbox]",
        "machine=svga_s3",
        "memsize=32",
        "",
        "[dos]",
        "lfn = true",
        "",
        "[autoexec]",
        f"mount C {TOOLCHAIN_DIR}",
        f"mount D {WORK_DIR}",
        "C:",
        "PATH=C:\\WATCOM\\BIN;C:\\WATCOM\\BINB",
        "set WATCOM=C:\\WATCOM",
        "D:",
    ]
    for index, source in enumerate(module["sources"]):
        lines.append(f"{compile_line(source, index)} >> D:\\{LOG_NAME}")
    lines.append(f"C:\\WATCOM\\BIN\\WLINK @D:\\{RSP_NAME} >> D:\\{LOG_NAME}")
    lines.append("exit")
    return "\n".join(lines) + "\n"


def dosker_compile_line(source: dict, index: int) -> str:
    """One compile command for the Dosker batch, with 8.3 guest names."""
    compiler = source["compiler"]
    flags = list(DOSKER_WCC_FLAGS if compiler == "wcc386" else DOSKER_WASM_FLAGS)
    flags += list(source.get("period_flags", source.get("flags", [])))
    return " ".join(
        [
            compiler,
            *flags,
            f"-fo={DOSKER_WORK_DIR}\\{object_name(index)}",
            f"{DOSKER_WORK_DIR}\\{source_name(index, source)}",
        ]
    )


def dosker_link_rsp(module: dict, count: int) -> str:
    """The wlink response file for the period build on the volume.

    The period link uses the standard run-time libraries, so it holds no
    `nodefaultlibs` and no `start=` option.  The wlink 10.0a `file` directive
    takes one object, so the objects are repeated on their own lines.
    """
    lines = ["system dos4g", "option quiet"]
    if "map" in module:
        lines.append(f"option map={DOSKER_WORK_DIR}\\{MAP_NAME}")
    lines.append(f"name {DOSKER_WORK_DIR}\\{module['exe']}")
    lines += [
        f"file {DOSKER_WORK_DIR}\\{object_name(index)}" for index in range(count)
    ]
    return "\r\n".join(lines) + "\r\n"


def dosker_build_batch(module: dict) -> str:
    """The DOS batch that builds one module on the 10.0a toolchain volume."""
    lines = [
        "@ECHO OFF",
        f"SET WATCOM={DOSKER_TOOLCHAIN_ROOT}",
        f"SET PATH={DOSKER_TOOLCHAIN_ROOT}\\BIN;{DOSKER_TOOLCHAIN_ROOT}\\BINB",
        f"CD {DOSKER_WORK_DIR}",
    ]
    for index, source in enumerate(module["sources"]):
        lines.append(dosker_compile_line(source, index))
    lines.append(
        f"{DOSKER_TOOLCHAIN_ROOT}\\BIN\\WLINK.EXE @{DOSKER_WORK_DIR}\\LINK.RSP"
    )
    return "\r\n".join(lines) + "\r\n"


def dosker_stage_name(name: str) -> str:
    """The unique host staging directory of one period module.

    The stage is a host directory, so it is not bound by the guest 8.3 rule.  A
    short stable digest keeps two modules with the same eight-character prefix
    from sharing the stage.  The `period-` prefix keeps the period stage apart
    from the V2 stage of the same module.
    """
    digest = hashlib.sha1(name.encode("utf-8")).hexdigest()[:6]
    return f"period-{name[:24]}-{digest}"


def container_name(prefix: str, name: str, limit: int) -> str:
    """A flat, unique container name for one module.

    The module name is truncated to the limit, underscores become hyphens, and
    a short stable digest of the full name is appended, so two long names that
    share a prefix cannot collide and the flat name holds no slash.
    """
    digest = hashlib.sha1(name.encode("utf-8")).hexdigest()[:6]
    base = name[:limit].replace("_", "-")
    return f"{prefix}-{base}-{digest}"


def build_dosker(module: dict, arguments: argparse.Namespace) -> int:
    """Build one module in a Dosker container with the period toolchain volume."""
    name = module["name"]
    client = dosker.DoskerClient(arguments.dosker, arguments.data_root, WORK_DIR)
    client.check_version()
    if not client.volume_exists(DOSKER_TOOLCHAIN10_VOLUME):
        raise dosker.DoskerMissing(
            f"the period toolchain volume {DOSKER_TOOLCHAIN10_VOLUME} is"
            " missing; run tools/rebuild/dosker_setup.py"
        )
    staging = DOSKER_STAGE / dosker_stage_name(name)
    shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir(parents=True)
    for index, source in enumerate(module["sources"]):
        shutil.copy2(
            REBUILD_DIR / source["file"],
            staging / source_name(index, source),
        )
    (staging / "BUILD.BAT").write_bytes(dosker_build_batch(module).encode())
    (staging / "LINK.RSP").write_bytes(
        dosker_link_rsp(module, len(module["sources"])).encode()
    )
    container = container_name("screamer-10a-build", name, 24)
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    try:
        client.start(
            dosker.DEBUG_IMAGE,
            container,
            volumes=[
                dosker.Volume(
                    DOSKER_TOOLCHAIN10_VOLUME,
                    DOSKER_TOOLCHAIN_DRIVE,
                    read_only=True,
                )
            ],
            engine="qemu",
        )
        client.exec(container, f"MD {DOSKER_WORK_DIR}", timeout=10)
        files = [staging / "BUILD.BAT", staging / "LINK.RSP"]
        files += [
            staging / source_name(index, source)
            for index, source in enumerate(module["sources"])
        ]
        for host in files:
            client.copy_in(container, host, f"{DOSKER_WORK_DIR}\\{host.name}")
        result = client.exec(
            container,
            f"{DOSKER_WORK_DIR}\\BUILD.BAT",
            workdir=DOSKER_WORK_DIR,
            timeout=arguments.timeout,
        )
        if result.exit_code != 0:
            sys.stdout.write(result.output)
            raise ValueError(f"the build of {name} failed\n{result.output}")
        artifacts = [(module["exe"].upper(), module["exe"])]
        if "map" in module:
            artifacts.append((MAP_NAME, module["map"]))
        for guest, host in artifacts:
            client.copy_out(
                container,
                f"{DOSKER_WORK_DIR}\\{guest}",
                WORK_DIR / host,
            )
    finally:
        client.remove(container)
    print(
        f"built {name}: "
        + ", ".join(str(WORK_DIR / host) for _, host in artifacts)
    )
    return 0


def artifacts_present(module: dict) -> bool:
    """True when the exe and, for a module with a map, the map are on disk."""
    if not (WORK_DIR / module["exe"]).is_file():
        return False
    return "map" not in module or (WORK_DIR / MAP_NAME).is_file()


def wait_for_artifacts(
    module: dict, timeout: int, process: subprocess.Popen | None = None
) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if artifacts_present(module):
            time.sleep(2)
            return True
        if process is not None and process.poll() is not None:
            if artifacts_present(module):
                time.sleep(2)
                return True
            return False
        time.sleep(2)
    return False


def load_recipe(name: str, recipe: Path | None) -> dict:
    """Read a module record from the store or from an explicit recipe path.

    Raise `ValueError` when the record name differs from `name`.
    """
    module = (
        store.load_module(name) if recipe is None else store.load_module_file(recipe)
    )
    if module.get("name") != name:
        raise ValueError(
            f"the recipe name {module.get('name')!r} differs from the"
            f" expected name {name!r}"
        )
    return module


def clear_artifacts(module: dict) -> None:
    """Delete the old outputs, so a failed build cannot keep an old artifact."""
    names = [module["exe"]]
    if "map" in module:
        names.append(module["map"])
    names.append(MAP_NAME)
    for name in names:
        (WORK_DIR / name).unlink(missing_ok=True)


def log_failures(text: str) -> list[str]:
    """Return the build log lines that hold a compile or a link failure.

    A line is a failure when it starts with `error` or holds `error!`.  A
    warning line is not a failure.
    """
    failures = []
    for line in text.splitlines():
        lowered = line.lower()
        if lowered.startswith("error") or "error!" in lowered:
            failures.append(line.strip())
    return failures


def command_build(
    name: str,
    arguments: argparse.Namespace | int,
    recipe: Path | None = None,
) -> int:
    if not hasattr(arguments, "backend"):
        arguments = argparse.Namespace(
            timeout=arguments,
            recipe=recipe,
            backend=None,
            dosker="dosker",
            data_root=REPOSITORY_ROOT / "work/dosker/root",
        )
    module = load_recipe(name, getattr(arguments, "recipe", None))
    if getattr(arguments, "backend", None) == "dosker":
        return build_dosker(module, arguments)
    if shutil.which(DOSBOX) is None:
        print(f"skip: the {DOSBOX} command is missing; install DOSBox-X to build {name}")
        return 3
    if not (TOOLCHAIN_DIR / "WATCOM/BINB/WCC386.EXE").is_file():
        print(
            "skip: the period toolchain is missing; run"
            " tools/rebuild/watcom10_setup.py to install it",
            file=sys.stderr,
        )
        return 3
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    clear_artifacts(module)
    for stale in WORK_DIR.glob("O*.OBJ"):
        stale.unlink()
    for index, source in enumerate(module["sources"]):
        shutil.copy2(
            REBUILD_DIR / source["file"], WORK_DIR / source_name(index, source)
        )
    (WORK_DIR / RSP_NAME).write_text(link_rsp(module, len(module["sources"])))
    (WORK_DIR / CONF_NAME).write_text(conf_text(module, len(module["sources"])))
    log_path = WORK_DIR / LOG_NAME
    log_path.unlink(missing_ok=True)
    process = subprocess.Popen(
        [DOSBOX, "-nogui", "-conf", CONF_NAME],
        cwd=WORK_DIR,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    try:
        completed = wait_for_artifacts(module, arguments.timeout, process)
        text = ""
        if log_path.is_file():
            text = log_path.read_text(errors="replace")
        if not completed:
            if process.poll() is not None:
                raise ValueError(f"the build of {name} failed\n{text}")
            raise ValueError(f"the build of {name} timed out\n{text}")
        failures = log_failures(text)
        if failures:
            raise ValueError(
                f"the build of {name} failed\n" + "\n".join(failures)
            )
    finally:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
    if "map" in module:
        target = WORK_DIR / module["map"]
        (WORK_DIR / MAP_NAME).replace(target)
    artifacts = [module["exe"]]
    if "map" in module:
        artifacts.append(module["map"])
    print(f"built {name}: " + ", ".join(str(WORK_DIR / a) for a in artifacts))
    return 0


def command_digest(name: str) -> int:
    print(store.source_digest(store.load_module(name)))
    return 0


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Build one rebuilt module with the period toolchain."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    build_parser = subparsers.add_parser(
        "build", help="build one module with the period toolchain"
    )
    build_parser.add_argument("--module", required=True, help="the module record name")
    build_parser.add_argument(
        "--backend",
        choices=("legacy", "dosker"),
        default="legacy",
        help="the build environment (default: legacy)",
    )
    build_parser.add_argument(
        "--dosker",
        default="dosker",
        help="the dosker binary (default: dosker)",
    )
    build_parser.add_argument(
        "--data-root",
        type=Path,
        default=REPOSITORY_ROOT / "work/dosker/root",
        help="the Dosker store (default: work/dosker/root)",
    )
    build_parser.add_argument(
        "--timeout",
        type=int,
        default=600,
        help="the build timeout in seconds (default: 600)",
    )
    build_parser.add_argument(
        "--recipe",
        type=Path,
        default=None,
        help="build an explicit module recipe instead of the stored record",
    )
    digest_parser = subparsers.add_parser(
        "digest", help="print the source digest of one module"
    )
    digest_parser.add_argument("--module", required=True, help="the module record name")
    return parser.parse_args()


def main() -> int:
    arguments = parse_arguments()
    try:
        if arguments.command == "build":
            return command_build(arguments.module, arguments)
        return command_digest(arguments.module)
    except dosker.DoskerMissing as error:
        print(f"skip: {error}", file=sys.stderr)
        return 3
    except dosker.DoskerError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    except ValueError as error:
        print(f"error: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
