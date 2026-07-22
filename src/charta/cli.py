"""Terminal interface for the ICD-10 validator.

Usage:
    python -m charta.cli I47.2 I47.1 J10.1 B01.1 A01.0
    python -m charta.cli --json A15.0 A15.4
    echo "A15.0, A15.4" | python -m charta.cli      # read from stdin
    python -m charta.cli                             # interactive REPL
"""
from __future__ import annotations

import json
import re
import sys

from .validator import Validator

_RESET = "\033[0m"
_RED = "\033[31m"
_YELLOW = "\033[33m"
_GREEN = "\033[32m"
_DIM = "\033[2m"


def _split(raw: str) -> list[str]:
    return [c for c in re.split(r"[,\s]+", raw.strip()) if c]


def _color(txt: str, code: str, use: bool) -> str:
    return f"{code}{txt}{_RESET}" if use else txt


def report(codes: list[str], findings, use_color: bool) -> None:
    print(_color(f"Validated {len(codes)} codes: {', '.join(codes)}", _DIM, use_color))
    errors = [f for f in findings if f.severity == "ERROR"]
    warnings = [f for f in findings if f.severity == "WARNING"]

    if not findings:
        print(_color("  ✓ No Excludes1/Excludes2 issues found.", _GREEN, use_color))
        return

    for f in errors:
        print(_color(f"  ✗ ERROR   [{f.rule}] {f.message}", _RED, use_color))
    for f in warnings:
        print(_color(f"  ⚠ WARNING [{f.rule}] {f.message}", _YELLOW, use_color))
    print(_color(f"  {len(errors)} error(s), {len(warnings)} warning(s).", _DIM, use_color))


def run_once(validator: Validator, codes: list[str], as_json: bool, use_color: bool) -> None:
    findings = validator.validate(codes)
    if as_json:
        print(json.dumps([f.as_dict() for f in findings], indent=2))
    else:
        report(codes, findings, use_color)


def main(argv: list[str]) -> int:
    as_json = "--json" in argv
    args = [a for a in argv if not a.startswith("--")]
    use_color = sys.stdout.isatty() and not as_json

    validator = Validator.from_index()

    if args:
        run_once(validator, [c.strip() for c in args], as_json, use_color)
        return 0

    if not sys.stdin.isatty():
        codes = _split(sys.stdin.read())
        run_once(validator, codes, as_json, use_color)
        return 0

    # interactive REPL
    print("ICD-10 validator (Excludes1/Excludes2). Enter codes, blank line to quit.")
    while True:
        try:
            line = input("codes> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not line:
            break
        run_once(validator, _split(line), as_json, use_color)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
