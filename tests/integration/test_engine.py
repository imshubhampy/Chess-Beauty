from __future__ import annotations

import io

import chess.pgn
import pytest

from chess_beauty.analysis import analyze_game
from chess_beauty.engine import _adaptive_depth, find_stockfish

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


def test_adaptive_depth_only_increases_for_tactical_positions():
    assert _adaptive_depth(chess.Board(), 10) == 10
    capture = chess.Board("4k3/8/8/8/3p4/4P3/8/4K3 w - - 0 1")
    assert _adaptive_depth(capture, 10) == 11
    check = chess.Board("4k3/8/8/8/8/8/4r3/4K3 w - - 0 1")
    assert check.is_check()
    assert _adaptive_depth(check, 10) == 12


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
