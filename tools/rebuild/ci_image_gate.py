"""Decide whether a whole-image check is a known gap or a false pass.

The tool combines the compare exit code with the coverage verdict of the
rebuilt image.  A known gap is the only pair the gate accepts: the compare
reports a difference and the coverage report names the difference unmodeled.
An identical compare or an identical coverage verdict is a false pass, because
the whole-image check cannot confirm the rebuilt image.  Any other pair is an
error.

Usage:
    python3 tools/rebuild/ci_image_gate.py --compare-code 1 \
        --coverage work/rebuild/image_coverage.json

Exit code 0 for a known gap and 1 for a false pass, an error, or an
unreadable coverage record.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

KNOWN_GAP = "known-gap"
FALSE_PASS = "false-pass"
ERROR = "error"
DEFAULT_COVERAGE = Path("work/rebuild/image_coverage.json")


def verdict(compare_code: int, coverage_verdict: str) -> str:
    """Return the gate verdict for the compare code and the coverage verdict."""
    if compare_code == 0 or coverage_verdict == "identical":
        return FALSE_PASS
    if compare_code == 1 and coverage_verdict == "unmodeled":
        return KNOWN_GAP
    return ERROR


def parse_arguments(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse the command-line arguments."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--compare-code",
        type=int,
        default=0,
        help="the exit code of the whole-image compare",
    )
    parser.add_argument(
        "--coverage",
        type=Path,
        default=DEFAULT_COVERAGE,
        help="the coverage record with a verdict field",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Read the coverage record, print the verdict, and return the exit code."""
    arguments = parse_arguments(argv)
    try:
        data = json.loads(arguments.coverage.read_text())
        coverage_verdict = data["verdict"]
        if not isinstance(coverage_verdict, str):
            raise ValueError("the verdict field is not a string")
    except FileNotFoundError:
        print(
            f"image gate: coverage record not found: {arguments.coverage}",
            file=sys.stderr,
        )
        return 1
    except json.JSONDecodeError as error:
        print(f"image gate: invalid coverage record: {error}", file=sys.stderr)
        return 1
    except OSError as error:
        print(f"image gate: cannot read coverage record: {error}", file=sys.stderr)
        return 1
    except (KeyError, TypeError, ValueError) as error:
        print(
            f"image gate: coverage verdict missing or invalid: {error}",
            file=sys.stderr,
        )
        return 1
    result = verdict(arguments.compare_code, coverage_verdict)
    print(f"image gate: {result}")
    return 0 if result == KNOWN_GAP else 1


if __name__ == "__main__":
    raise SystemExit(main())
