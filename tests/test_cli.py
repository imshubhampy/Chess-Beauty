from __future__ import annotations

import json
from pathlib import Path

from chess_beauty.cli import main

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
            "--quiet",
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
            "--quiet",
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
            "--quiet",
            "--no-console",
        ]
    )
    assert code == 0
