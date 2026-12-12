from __future__ import annotations

import chess

from chess_beauty.models import MoveRecord
from chess_beauty.moments import select_moments


def _record(ply: int, beauty: float) -> MoveRecord:
    return MoveRecord(
        ply=ply,
        move_number=(ply + 1) // 2,
        color="white" if ply % 2 == 1 else "black",
        san="e4",
        uci="e2e4",
        fen_before=chess.Board().fen(),
        fen_after=chess.Board().fen(),
        phase="opening",
        beauty=beauty,
    )


def test_low_moves_close_a_cluster():
    records = [_record(1, 90.0)] + [_record(ply, 0.0) for ply in range(2, 9)] + [
        _record(9, 80.0)
    ]
    moments = select_moments(records)
    assert len(moments) == 2
    assert moments[0].end_ply >= moments[1].end_ply or moments[0].start_ply == 1
    spans = {(moment.start_ply, moment.end_ply) for moment in moments}
    assert spans == {(1, 1), (9, 9)}


def test_adjacent_high_moves_form_one_moment():
    records = [_record(1, 90.0), _record(2, 80.0), _record(3, 85.0)]
    moments = select_moments(records)
    assert len(moments) == 1
    assert moments[0].start_ply == 1
    assert moments[0].end_ply == 3
