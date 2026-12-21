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
        "utf-8-sig/cp949", data, 0, len(data), "지원하는 인코딩으로 읽을 수 없습니다"
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="kr-rfp-parser",
        description="한국 공공입찰 공고문 텍스트에서 핵심 필드를 규칙 기반으로 추출합니다.",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    parse_cmd = sub.add_parser("parse", help="공고문 텍스트 파일 1건을 파싱합니다")
    parse_cmd.add_argument("input", help="텍스트 파일 경로 또는 표준입력('-')")
    parse_cmd.add_argument("--pretty", action="store_true", help="JSON을 들여쓰기해 출력")
    parse_cmd.add_argument(
        "--strict",
        action="store_true",
        help="검증 오류(error)가 있으면 종료 코드 1을 반환",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "parse":
        try:
            text = read_input(args.input)
        except OSError as exc:
            print(f"파일을 읽지 못했습니다: {exc}", file=sys.stderr)
            return 2
        except UnicodeDecodeError as exc:
            print(f"인코딩을 해석하지 못했습니다: {exc}", file=sys.stderr)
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
