"""Measure the record-run time against the recorded baseline.

The tool reads the recorded baselines in seconds, computes the ratio of the
Dosker run to the Docker run, and writes a small JSON record with the measured
fields.  A ratio at or below `RATIO_LIMIT` passes.  A ratio above the limit
fails.  A non-positive baseline is an input error.

Usage:
    python3 tools/rebuild/measure_run_parity.py \
        --docker-seconds 600 --dosker-seconds 900 \
        --host linux-x86_64 --command run --qemu qemu-test \
        --out work/ci/parity.json

Exit code 0 when the ratio passes, 1 when it fails, and 2 on a bad input.  The
tool writes no file on exit code 2.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

RATIO_LIMIT = 2.0
DEFAULT_OUT = Path("work/ci/parity.json")


def ratio(docker: float, dosker: float) -> float:
    """Return the Dosker seconds over the Docker seconds."""
    if docker <= 0:
        raise ValueError(f"docker seconds must be positive, got {docker}")
    return dosker / docker


def verdict(
    docker: float, dosker: float, limit: float = RATIO_LIMIT
) -> str:
    """Return `pass` when the ratio is within the limit, otherwise `fail`."""
    return "pass" if ratio(docker, dosker) <= limit else "fail"


def record(
    host: str, command: str, qemu: str, docker: float, dosker: float
) -> dict[str, object]:
    """Build the measured record with the ratio and the verdict."""
    return {
        "host": host,
        "command": command,
        "qemu": qemu,
        "docker_s": docker,
        "dosker_s": dosker,
        "ratio": ratio(docker, dosker),
        "verdict": verdict(docker, dosker),
    }


def parse_arguments(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse the command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--docker-seconds", type=float, required=True)
    parser.add_argument("--dosker-seconds", type=float, required=True)
    parser.add_argument("--host", required=True)
    parser.add_argument("--command", required=True)
    parser.add_argument("--qemu", required=True)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Measure the parity, write the record, and return the exit code."""
    args = parse_arguments(argv)
    try:
        entry = record(
            args.host,
            args.command,
            args.qemu,
            args.docker_seconds,
            args.dosker_seconds,
        )
    except ValueError as error:
        print(f"parity: {error}", file=sys.stderr)
        return 2
    print(f"parity: {entry['verdict']} ratio {entry['ratio']}")
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(entry, indent=2, sort_keys=True) + "\n")
    return 0 if entry["verdict"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
