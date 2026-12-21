import io
import json
import os
import subprocess
import sys
from pathlib import Path

from kr_rfp_parser.cli import main
from kr_rfp_parser import __version__

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_parse_fixture_prints_json(fixtures_dir, capsys):
    code = main(["parse", str(fixtures_dir / "sample_software_bid.txt")])
    captured = capsys.readouterr()
    assert code == 0
    data = json.loads(captured.out)
    assert data["notice_id"] == "R26BK01548732-01"


def test_pretty_flag_indents_output(fixtures_dir, capsys):
    main(["parse", str(fixtures_dir / "sample_software_bid.txt"), "--pretty"])
    captured = capsys.readouterr()
    assert captured.out.startswith("{\n  \"schema_version\"")


def test_stdin_input(monkeypatch, capsys):
    text = (
        "공고번호: R26BK02011987\n"
        "공고명: 표준입력 테스트\n"
        "추정가격: 10,000,000원\n"
        "전자입찰서 제출 마감일시: 2026-12-30 10:00\n"
    )
    monkeypatch.setattr(sys, "stdin", io.StringIO(text))
    code = main(["parse", "-"])
    data = json.loads(capsys.readouterr().out)
    assert code == 0
    assert data["notice_id"] == "R26BK02011987"
    assert data["title"] == "표준입력 테스트"


def test_strict_exits_zero_for_valid_notice(fixtures_dir, capsys):
    code = main(["parse", str(fixtures_dir / "sample_software_bid.txt"), "--strict"])
    capsys.readouterr()
    assert code == 0


def test_strict_and_default_exit_codes(monkeypatch, capsys):
    text = "공고명: 제목만 있는 문서\n"
    monkeypatch.setattr(sys, "stdin", io.StringIO(text))
    assert main(["parse", "-", "--strict"]) == 1
    capsys.readouterr()

    monkeypatch.setattr(sys, "stdin", io.StringIO(text))
    assert main(["parse", "-"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert any(issue["level"] == "error" for issue in data["issues"])


def test_missing_file_returns_two(capsys, tmp_path):
    code = main(["parse", str(tmp_path / "does-not-exist.txt")])
    captured = capsys.readouterr()
    assert code == 2
    assert captured.err.strip()


def test_cp949_file_is_read(tmp_path, capsys):
    text = (
        "공고번호: R26BK02011987\n"
        "공고명: 한글 인코딩 테스트\n"
        "추정가격: 10,000,000원\n"
        "전자입찰서 제출 마감일시: 2026-12-30 10:00\n"
    )
    path = tmp_path / "cp949.txt"
    path.write_bytes(text.encode("cp949"))
    code = main(["parse", str(path)])
    data = json.loads(capsys.readouterr().out)
    assert code == 0
    assert data["title"] == "한글 인코딩 테스트"


def test_version_flag(capsys):
    try:
        main(["--version"])
    except SystemExit as exc:
        assert exc.code == 0
    captured = capsys.readouterr()
    assert __version__ in captured.out


def test_module_entrypoint(fixtures_dir):
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO_ROOT / "src")
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "kr_rfp_parser",
            "parse",
            str(fixtures_dir / "sample_noisy_notice.txt"),
        ],
        capture_output=True,
        text=True,
        env=env,
        check=False,
    )
    assert proc.returncode == 0
    data = json.loads(proc.stdout)
    assert data["notice_id"] == "R26BK03112233-02"
