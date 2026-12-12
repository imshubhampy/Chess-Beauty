from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from chess_beauty import cli as cli_module
from chess_beauty.cli import build_parser, main

PGN = """
[Event "CLI test"]
[Result "0-1"]

1. f3 e5 2. g4 Qh4# 0-1
"""


def test_cli_writes_json_and_markdown(tmp_path: Path):
    pgn_path = tmp_path / "game.pgn"
    json_path = tmp_path / "report.json"
    markdown_path = tmp_path / "report.md"
    pgn_path.write_text(PGN, encoding="utf-8")

    code = main(
        [
            "analyze",
            str(pgn_path),
            "--engine",
            "none",
            "--no-console",
            "--json",
            str(json_path),
            "--markdown",
            str(markdown_path),
        ]
    )

    assert code == 0
    data = json.loads(json_path.read_text(encoding="utf-8"))
    assert data["game"]["total_plies"] == 4
    assert 0.0 <= data["cbi"] <= 100.0
    markdown = markdown_path.read_text(encoding="utf-8")
    assert "Chess Beauty Index" in markdown
    assert "Artistic scorecard" in markdown


def test_cli_rejects_missing_file(tmp_path: Path):
    code = main(
        [
            "analyze",
            str(tmp_path / "missing.pgn"),
            "--engine",
            "none",
            "--no-console",
        ]
    )
    assert code == 1


def test_cli_accepts_stdin(monkeypatch, tmp_path: Path, capsys):
    import io
    import sys

    monkeypatch.setattr(sys, "stdin", io.StringIO(PGN))
    code = main(
        [
            "analyze",
            "-",
            "--engine",
            "none",
            "--no-console",
        ]
    )
    assert code == 0


def test_cli_console_shows_metric_scorecard(tmp_path: Path, capsys):
    pgn_path = tmp_path / "game.pgn"
    pgn_path.write_text(PGN, encoding="utf-8")

    code = main(["analyze", str(pgn_path), "--engine", "none"])

    assert code == 0
    output = capsys.readouterr().out
    assert "Artistry scorecard" in output
    assert "Tactical" in output
    assert "Precision" in output


def test_cli_score_only_prints_final_score(tmp_path: Path, capsys):
    pgn_path = tmp_path / "game.pgn"
    pgn_path.write_text(PGN, encoding="utf-8")

    code = main(["analyze", str(pgn_path), "--engine", "none", "--score-only"])

    assert code == 0
    output = capsys.readouterr().out.strip()
    assert output.endswith("/100")
    assert "Artistry scorecard" not in output


def test_deterministic_option_uses_one_engine_thread(monkeypatch, tmp_path: Path):
    pgn_path = tmp_path / "game.pgn"
    pgn_path.write_text(PGN, encoding="utf-8")
    seen = {}

    def fake_analyze(game, **kwargs):
        seen.update(kwargs)
        return None

    monkeypatch.setattr(cli_module, "analyze_game", fake_analyze)
    code = main(["analyze", str(pgn_path), "--deterministic", "--no-console"])
    assert code == 0
    assert seen["threads"] == 1


def test_cli_exposes_threads_and_rejects_invalid_analysis_limits():
    parser = build_parser()
    args = parser.parse_args(["analyze", "game.pgn", "--threads", "4"])
    assert args.threads == 4
    with pytest.raises(SystemExit):
        parser.parse_args(["analyze", "game.pgn", "--depth", "0"])
    with pytest.raises(SystemExit):
        parser.parse_args(["analyze", "game.pgn", "--game", "-1"])


def test_cli_uninstall_runs_pip(monkeypatch, capsys):
    calls = []

    def fake_run(command, check=False):
        calls.append(command)
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(cli_module.subprocess, "run", fake_run)

    code = main(["uninstall", "--yes"])

    assert code == 0
    assert calls == [[sys.executable, "-m", "pip", "uninstall", "-y", "chess-beauty-index"]]
    assert "removed" in capsys.readouterr().out


def test_cli_uninstall_cancelled_by_default(monkeypatch):
    def fail_run(command, check=False):  # pragma: no cover - must not be called
        raise AssertionError("pip should not run when the user declines")

    monkeypatch.setattr(cli_module.subprocess, "run", fail_run)
    monkeypatch.setattr("builtins.input", lambda prompt="": "n")

    code = main(["uninstall"])

    assert code == 0
