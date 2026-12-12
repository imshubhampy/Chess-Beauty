from __future__ import annotations

import io

import chess.pgn
import pytest

from chess_beauty.analysis import analyze_game
from chess_beauty.engine import find_stockfish

FOOLS_MATE = """
[Event "Engine test"]
[Result "0-1"]

1. f3 e5 2. g4 Qh4# 0-1
"""


def test_auto_mode_selects_an_engine():
    analysis = analyze_game(
        chess.pgn.read_game(io.StringIO(FOOLS_MATE)),
        engine_mode="auto",
        depth=4,
    )
    assert analysis.engine_source in {"stockfish", "heuristic"}
    assert analysis.cbi < 60.0


@pytest.mark.skipif(find_stockfish() is None, reason="Stockfish is not installed")
def test_stockfish_analysis_runs():
    analysis = analyze_game(
        chess.pgn.read_game(io.StringIO(FOOLS_MATE)),
        engine_mode="auto",
        depth=4,
    )
    assert analysis.engine_source == "stockfish"
    assert analysis.engine_path
    assert analysis.cbi < 60.0
