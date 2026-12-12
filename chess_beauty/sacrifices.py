from __future__ import annotations

import chess

from .heuristics import piece_value

SACRIFICE_BASE = {
    "queen sacrifice": 96.0,
    "exchange sacrifice": 80.0,
    "piece sacrifice": 74.0,
    "greek gift sacrifice": 84.0,
    "clearance sacrifice": 68.0,
    "pawn sacrifice": 42.0,
    "underpromotion sacrifice": 88.0,
    "positional sacrifice": 58.0,
}


def _promotion_piece(move: chess.Move) -> chess.PieceType:
    return move.promotion if move.promotion is not None else chess.QUEEN


def _capture_gain(board: chess.Board, square: int, side: chess.Color) -> float:
    target = board.piece_at(square)
    if target is None:
        return 0.0
    if board.turn != side:
        board = board.copy(stack=False)
        board.turn = side
    attackers = board.attackers(side, square)
    if not attackers:
        return 0.0
    best = 0.0
    for from_square in sorted(attackers, key=lambda sq: piece_value(board.piece_at(sq))):
        promotion = None
        attacker = board.piece_at(from_square)
        if attacker is not None and attacker.piece_type == chess.PAWN:
            to_rank = chess.square_rank(square)
            if (side == chess.WHITE and to_rank == 7) or (side == chess.BLACK and to_rank == 0):
                promotion = chess.QUEEN
        move = chess.Move(from_square, square, promotion=promotion)
        if move not in board.legal_moves:
            continue
        probe = board.copy(stack=False)
        probe.push(move)
        gain = piece_value(target) - _capture_gain(probe, square, probe.turn)
        if gain > best:
            best = gain
    return best


def see(board: chess.Board, move: chess.Move) -> float:
    if not board.is_capture(move):
        return 0.0
    target_square = move.to_square
    target = board.piece_at(target_square)
    captured_value = piece_value(target)
    if board.is_en_passant(move) and target is None:
        captured_value = piece_value(chess.Piece(chess.PAWN, not board.turn))
    probe = board.copy(stack=False)
    try:
        probe.push(move)
    except ValueError:
        return 0.0
    return captured_value - _capture_gain(probe, target_square, probe.turn)


def max_capture_gain(board: chess.Board, side: chess.Color) -> tuple[float, chess.Move | None]:
    probe = board.copy(stack=False)
    probe.turn = side
    best_gain = 0.0
    best_move: chess.Move | None = None
    for move in probe.legal_moves:
        if not probe.is_capture(move):
            continue
        gain = see(probe, move)
        if gain > best_gain:
            best_gain = gain
            best_move = move
    return best_gain, best_move


def captured_value(before: chess.Board, move: chess.Move) -> float:
    target = before.piece_at(move.to_square)
    if target is not None:
        return piece_value(target)
    if before.is_en_passant(move):
        return 1.0
    return 0.0


def immediate_evidence(
    before: chess.Board,
    move: chess.Move,
    after: chess.Board,
    mover: chess.Color,
) -> dict[str, object] | None:
    moved_piece = before.piece_at(move.from_square)
    if moved_piece is None:
        return None
    # A pawn is worth 1.0, so the generic 1.5 floor made pawn sacrifices
    # unreachable. Pawns use their own floor; every other piece keeps 1.5.
    is_pawn = moved_piece.piece_type == chess.PAWN and move.promotion is None
    floor = 0.9 if is_pawn else 1.5
    taken = captured_value(before, move)
    moved_value = piece_value(moved_piece)
    direct_give = max(0.0, moved_value - taken)
    destination_gain = _capture_gain(after, move.to_square, not mover)
    attacked = bool(after.attackers(not mover, move.to_square))
    check_sacrifice = after.is_check() and attacked and direct_give >= floor
    if direct_give < floor:
        return None
    if destination_gain <= 0.01 and not check_sacrifice:
        return None
    giving = min(direct_give, destination_gain) if destination_gain > 0.01 else direct_give
    if giving < floor:
        return None
    return {
        "material_given": round(giving, 2),
        "moved_value": moved_value,
        "captured_value": taken,
        "destination_gain": round(destination_gain, 2),
        "attacked": attacked,
        "check_sacrifice": check_sacrifice,
    }


def classify_sacrifice(
    before: chess.Board,
    move: chess.Move,
    after: chess.Board,
    material_given: float,
    motifs: list[str],
    ate_value: float,
) -> str:
    piece = before.piece_at(move.from_square)
    if piece is None:
        return "positional sacrifice"
    if move.promotion is not None and move.promotion != chess.QUEEN:
        return "underpromotion sacrifice"
    if "greek_gift" in motifs:
        return "greek gift sacrifice"
    if piece.piece_type == chess.QUEEN:
        return "queen sacrifice"
    if piece.piece_type == chess.ROOK and ate_value <= 3.5:
        return "exchange sacrifice"
    if piece.piece_type in (chess.BISHOP, chess.KNIGHT) and ate_value <= 1.5:
        return "piece sacrifice"
    if piece.piece_type == chess.PAWN and material_given >= 0.9:
        return "pawn sacrifice"
    if "discovered_check" in motifs or "discovered_attack" in motifs:
        return "clearance sacrifice"
    return "positional sacrifice"


def sacrifice_score(
    kind: str,
    material_given: float,
    sound: bool,
    is_best: bool,
    mate: bool,
    attacking: float,
) -> float:
    base = SACRIFICE_BASE.get(kind, 55.0)
    factor = 1.0 if sound else 0.55
    score = base * factor + min(12.0, material_given * 1.5) + attacking * 0.12
    if is_best:
        score += 5.0
    if mate:
        score += 8.0
    return max(0.0, min(100.0, score))
