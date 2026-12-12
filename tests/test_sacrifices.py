from __future__ import annotations

import chess

from chess_beauty.sacrifices import (
    classify_sacrifice,
    immediate_evidence,
    see,
)


def _position(*sans: str) -> chess.Board:
    board = chess.Board()
    for san in sans:
        board.push_san(san)
    return board


def test_queen_sacrifice_is_detected():
    before = _position("e4", "e5", "Qh5", "Nc6")
    move = before.parse_san("Qxf7+")
    after = before.copy(stack=False)
    after.push(move)
    evidence = immediate_evidence(before, move, after, chess.WHITE)
    assert evidence is not None
    assert evidence["check_sacrifice"] is True
    assert evidence["material_given"] > 7.0
    assert evidence["attacked"] is True


def test_see_reports_lost_material_for_queen_sacrifice():
    before = _position("e4", "e5", "Qh5", "Nc6")
    move = before.parse_san("Qxf7+")
    assert see(before, move) < -7.0


def test_quiet_developing_move_is_not_a_sacrifice():
    before = chess.Board()
    move = before.parse_san("e4")
    after = before.copy(stack=False)
    after.push(move)
    assert immediate_evidence(before, move, after, chess.WHITE) is None


def test_classify_queen_sacrifice():
    before = _position("e4", "e5", "Qh5", "Nc6")
    move = before.parse_san("Qxf7+")
    after = before.copy(stack=False)
    after.push(move)
    assert classify_sacrifice(before, move, after, 8.0, [], 1.0) == "queen sacrifice"


def test_non_capture_has_zero_see():
    before = chess.Board()
    move = before.parse_san("e4")
    assert see(before, move) == 0.0
