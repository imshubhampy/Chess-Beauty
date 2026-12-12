from __future__ import annotations

import chess

from chess_beauty.features import build_records
from chess_beauty.models import PositionEval
from chess_beauty.scoring import build_categories
from chess_beauty.strategy import phase_of


def _eval(board: chess.Board, cp_white: float, best_move: chess.Move) -> PositionEval:
    return PositionEval(
        cp_white=cp_white,
        mate_white=None,
        best_move_uci=best_move.uci(),
        source="heuristic",
        depth=1,
        multipv=[{"move": best_move.uci(), "cp_white": cp_white, "mate_white": None}],
    )


def test_stalemate_saving_a_lost_position_gets_credit():
    before = chess.Board("7k/5K2/8/6Q1/8/8/8/8 w - - 0 1")
    move = before.parse_san("Qg6")
    after = before.copy(stack=False)
    after.push(move)
    assert after.is_stalemate()

    evals = {
        before.fen(): _eval(before, -600.0, move),
        after.fen(): PositionEval(0.0, None, None, "heuristic", 1, terminal="stalemate"),
    }
    record = build_records([move], [before, after], evals)[0]
    assert "stalemate_save" in record.motifs
    assert record.creative >= 18.0


def test_stalemate_from_winning_position_gets_no_saving_bonus():
    before = chess.Board("7k/5K2/8/6Q1/8/8/8/8 w - - 0 1")
    move = before.parse_san("Qg6")
    after = before.copy(stack=False)
    after.push(move)
    evals = {
        before.fen(): _eval(before, 600.0, move),
        after.fen(): PositionEval(0.0, None, None, "heuristic", 1, terminal="stalemate"),
    }
    record = build_records([move], [before, after], evals)[0]
    assert "stalemate_save" not in record.motifs
    assert record.creative < 18.0


def test_underpromotion_bonus_requires_a_sound_result():
    before = chess.Board("7k/P7/8/8/8/8/8/K7 w - - 0 1")
    underpromotion = before.parse_san("a8=N")
    best = before.parse_san("a8=Q+")
    after = before.copy(stack=False)
    after.push(underpromotion)
    evals = {
        before.fen(): _eval(before, 500.0, best),
        after.fen(): PositionEval(-500.0, None, None, "heuristic", 1),
    }
    record = build_records([underpromotion], [before, after], evals)[0]
    assert "underpromotion" in record.motifs
    assert record.creative < 22.0


def test_synthetic_endgame_position_is_scored():
    before = chess.Board("6k1/8/8/4p3/4P3/8/8/R5K1 w - - 0 1")
    assert phase_of(before) == "endgame"
    move = before.parse_san("Kf2")
    after = before.copy(stack=False)
    after.push(move)
    evals = {
        before.fen(): _eval(before, 200.0, move),
        after.fen(): PositionEval(210.0, None, None, "heuristic", 1),
    }
    records = build_records([move], [before, after], evals)
    assert records[0].endgame is not None
    category = next(item for item in build_categories(records) if item.key == "endgame_mastery")
    assert category.applicable
