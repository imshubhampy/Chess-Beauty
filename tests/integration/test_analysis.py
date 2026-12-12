from __future__ import annotations

import io

import chess.pgn

from chess_beauty.analysis import analyze_game

FOOLS_MATE = """
[Event "Fool's mate"]
[Result "0-1"]

1. f3 e5 2. g4 Qh4# 0-1
"""


def _game() -> chess.pgn.Game:
    return chess.pgn.read_game(io.StringIO(FOOLS_MATE))


def test_heuristic_analysis_structure():
    analysis = analyze_game(_game(), engine_mode="none")
    assert analysis.engine_source == "heuristic"
    assert analysis.engine_depth == 1
    assert analysis.total_plies == 4
    assert 0.0 <= analysis.cbi <= 100.0
    assert len(analysis.categories) == 8
    assert analysis.score_bar
    assert analysis.summary
    assert analysis.cbi < 50.0


def test_analysis_serializes_to_dict():
    analysis = analyze_game(_game(), engine_mode="none")
    data = analysis.to_dict(include_moves=True)
    assert data["cbi"] == analysis.cbi
    assert data["game"]["total_plies"] == 4
    assert len(data["categories"]) == 8
    assert len(data["moves"]) == 4
    assert "moments" in data


def test_analysis_can_omit_moves():
    analysis = analyze_game(_game(), engine_mode="none")
    data = analysis.to_dict(include_moves=False)
    assert "moves" not in data


def test_moments_have_explanations():
    analysis = analyze_game(_game(), engine_mode="none")
    assert analysis.moments
    for moment in analysis.moments:
        assert moment.explanation
        assert moment.sans
