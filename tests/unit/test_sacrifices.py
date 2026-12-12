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


def test_pawn_sacrifice_is_reachable():
    # e5 offers the pawn to ...dxe5 with no recapture available.
    before = chess.Board("6k1/8/3p4/8/4P3/8/8/6K1 w - - 0 1")
    move = before.parse_san("e5")
    after = before.copy(stack=False)
    after.push(move)
    evidence = immediate_evidence(before, move, after, chess.WHITE)
    assert evidence is not None
    assert evidence["material_given"] >= 0.9
    assert classify_sacrifice(before, move, after, evidence["material_given"], [], 0.0) == "pawn sacrifice"


def test_defended_pawn_offer_is_not_a_sacrifice():
    # dxe5 dxe5 is an even exchange, so offering the pawn loses nothing.
    before = chess.Board("6k1/8/3p4/8/3PP3/8/8/6K1 w - - 0 1")
    move = before.parse_san("e5")
    after = before.copy(stack=False)
    after.push(move)
    assert immediate_evidence(before, move, after, chess.WHITE) is None


def test_non_capture_has_zero_see():
    before = chess.Board()
    move = before.parse_san("e4")
    assert see(before, move) == 0.0
