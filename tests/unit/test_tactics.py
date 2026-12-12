from __future__ import annotations

import chess
import pytest

from chess_beauty import tactics
from chess_beauty.features import _apply_windmill, _beauty_value
from chess_beauty.models import MoveRecord


def _play(fen: str, san: str) -> tuple[list[str], chess.Board, chess.Board]:
    before = chess.Board(fen)
    move = before.parse_san(san)
    after = before.copy(stack=False)
    after.push(move)
    motifs, _ = tactics.detect_motifs(before, move, after)
    return motifs, before, after


def test_deflection_capture_removing_sole_defender():
    # Nbd5 captures the knight that solely defended the pawn on f4, and the
    # capturing knight now attacks f4 with no defender left.
    motifs, _, _ = _play("6k1/8/8/3n4/1N3p2/8/8/6K1 w - - 0 1", "Nxd5")
    assert "deflection" in motifs


def test_zwischenzug_check_before_pending_recapture():
    # Black's pawn on e4 has just captured; Qxe4 was available, but Qe7+
    # inserts a forcing check first.
    board = chess.Board("4k3/8/8/3p4/4P2Q/8/8/5NK1 b - - 0 1")
    board.push_san("dxe4")
    move = board.parse_san("Qe7+")
    after = board.copy(stack=False)
    after.push(move)
    motifs, _ = tactics.detect_motifs(board, move, after)
    assert "zwischenzug" in motifs


def test_queen_trap():
    # b2-b3 newly attacks the a4 queen; every queen escape is covered or
    # defended and every capture loses the queen.
    motifs, _, _ = _play(
        "7k/1P6/1P6/1P6/qPP5/P1P5/PP6/2B3K1 w - - 0 1", "b3"
    )
    assert "queen_trap" in motifs


def test_mate_threat_opera_qb8():
    board = chess.Board()
    for san in (
        "e4 e5 Nf3 d6 d4 Bg4 dxe5 Bxf3 Qxf3 dxe5 Bc4 Nf6 Qb3 Qe7 "
        "Nc3 c6 Bg5 b5 Nxb5 cxb5 Bxb5+ Nbd7 O-O-O Rd8 Rxd7 Rxd7 "
        "Rd1 Qe6 Bxd7+ Nxd7"
    ).split():
        board.push_san(san)
    move = board.parse_san("Qb8+")
    after = board.copy(stack=False)
    after.push(move)
    motifs, _ = tactics.detect_motifs(board, move, after)
    assert "mate_threat" in motifs
    assert "checkmate" not in motifs


def test_quiet_brilliancy_helper():
    before = chess.Board()
    move = before.parse_san("e4")
    after = before.copy(stack=False)
    after.push(move)
    assert tactics.is_quiet_brilliancy(
        before, move, after,
        forcing=False, in_top_moves=True, winprob_loss_pp=2.0, strategic_delta=15.0,
    )
    # A capture is never quiet, however good it is.
    assert not tactics.is_quiet_brilliancy(
        before, move, after,
        forcing=True, in_top_moves=True, winprob_loss_pp=2.0, strategic_delta=15.0,
    )
    # A merely adequate move with no strategic improvement is not brilliant.
    assert not tactics.is_quiet_brilliancy(
        before, move, after,
        forcing=False, in_top_moves=True, winprob_loss_pp=2.0, strategic_delta=1.0,
    )


def test_plain_check_is_not_zwischenzug():
    board = chess.Board()
    for san in ("e4", "e5", "Qh5", "Nc6"):
        board.push_san(san)
    move = board.parse_san("Bb5")
    after = board.copy(stack=False)
    after.push(move)
    motifs, _ = tactics.detect_motifs(board, move, after)
    assert "zwischenzug" not in motifs


def test_underpromotion_is_detected():
    board = chess.Board("7k/P7/8/8/8/8/8/K7 w - - 0 1")
    move = board.parse_san("a8=N")
    after = board.copy(stack=False)
    after.push(move)
    motifs, _ = tactics.detect_motifs(board, move, after)
    assert "underpromotion" in motifs


def test_stalemate_position_is_terminal_draw_without_check():
    board = chess.Board("7k/5K2/8/6Q1/8/8/8/8 w - - 0 1")
    move = board.parse_san("Qg6")
    after = board.copy(stack=False)
    after.push(move)
    assert after.is_stalemate()


def _record(ply: int, color: str, motifs: list[str]) -> MoveRecord:
    return MoveRecord(
        ply=ply, move_number=(ply + 1) // 2, color=color, san="x",
        uci="a1a2", fen_before="", fen_after="", phase="middlegame",
        motifs=list(motifs), tactical=20.0, details={"outcome_sound": True},
    )


def test_windmill_boost_survives_beauty_recomputation():
    records = [
        _record(1, "white", ["discovered_check"]),
        _record(2, "black", []),
        _record(3, "white", ["discovered_check"]),
        _record(4, "black", []),
        _record(5, "white", ["discovered_check"]),
    ]
    _apply_windmill(records)
    assert "windmill" in records[0].motifs
    assert records[0].tactical >= 82.0
    # The final beauty recomputation in build_records must keep the windmill
    # value instead of overwriting it.
    for record in records:
        record.beauty = _beauty_value(record)
    assert records[0].beauty >= 65.0
