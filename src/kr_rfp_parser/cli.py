"""Command line interface for kr-rfp-parser."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .parser import parse_notice


def read_input(path: str) -> str:
    """Read UTF-8 (with BOM) or CP949 text. ``-`` reads stdin."""
    if path == "-":
        return sys.stdin.read()
    data = Path(path).read_bytes()
    for encoding in ("utf-8-sig", "cp949"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise UnicodeDecodeError(
        "utf-8-sig/cp949", data, 0, len(data), "unsupported encoding"
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="kr-rfp-parse",
        description="Extract key fields from Korean public-procurement bid notices with fixed rules.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    parse_cmd = sub.add_parser("parse", help="Parse one bid notice text file")
    parse_cmd.add_argument("input", help="Path to a text file, or '-' for stdin")
    parse_cmd.add_argument("--pretty", action="store_true", help="Indent JSON output")
    parse_cmd.add_argument(
        "--strict",
        action="store_true",
        help="Exit with code 1 if any error-level issue is found",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "parse":
        try:
            text = read_input(args.input)
        except OSError as exc:
            print(f"Could not read file: {exc}", file=sys.stderr)
            return 2
        except UnicodeDecodeError as exc:
            print(f"Could not decode file: {exc}", file=sys.stderr)
            return 2

        notice = parse_notice(text)
        output = json.dumps(
            notice.to_dict(),
            ensure_ascii=False,
            indent=2 if args.pretty else None,
        )
        print(output)
        if args.strict and notice.has_errors():
            return 1
        return 0

    parser.print_help()
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
