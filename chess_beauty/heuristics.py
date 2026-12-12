from __future__ import annotations

import chess

PIECE_VALUES = {
    chess.PAWN: 1.0,
    chess.KNIGHT: 3.1,
    chess.BISHOP: 3.3,
    chess.ROOK: 5.0,
    chess.QUEEN: 9.2,
    chess.KING: 0.0,
}

CENTER = {
    chess.D4,
    chess.E4,
    chess.D5,
    chess.E5,
}

EXTENDED_CENTER = {
    chess.C3,
    chess.D3,
    chess.E3,
    chess.F3,
    chess.C4,
    chess.D4,
    chess.E4,
    chess.F4,
    chess.C5,
    chess.D5,
    chess.E5,
    chess.F5,
    chess.C6,
    chess.D6,
    chess.E6,
    chess.F6,
}


def piece_value(piece: chess.Piece | None) -> float:
    if piece is None:
        return 0.0
    return PIECE_VALUES[piece.piece_type]


def material_value(board: chess.Board, color: chess.Color) -> float:
    total = 0.0
    for piece_type in (chess.PAWN, chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN):
        total += len(board.pieces(piece_type, color)) * PIECE_VALUES[piece_type]
    return total


def _mobility(board: chess.Board, color: chess.Color) -> int:
    total = 0
    for square in chess.SQUARES:
        piece = board.piece_at(square)
        if piece is not None and piece.color == color and piece.piece_type != chess.KING:
            total += len(board.attacks(square))
    return total


def _king_square(board: chess.Board, color: chess.Color) -> int | None:
    king = board.king(color)
    return king


def _pawns(board: chess.Board, color: chess.Color) -> set[int]:
    return set(board.pieces(chess.PAWN, color))


def _structure_bonus(board: chess.Board, color: chess.Color) -> float:
    pawns = _pawns(board, color)
    files: dict[int, int] = {}
    bonus = 0.0
    for sq in pawns:
        files[chess.square_file(sq)] = files.get(chess.square_file(sq), 0) + 1
    for file_name, count in files.items():
        if count > 1:
            bonus -= 0.35 * (count - 1)
        if file_name > 0 and file_name < 7 and (file_name - 1) not in files and (file_name + 1) not in files:
            bonus -= 0.25
    for sq in pawns:
        file_name = chess.square_file(sq)
        rank = chess.square_rank(sq)
        direction = 1 if color == chess.WHITE else -1
        enemy_pawns = _pawns(board, not color)
        passed = True
        for df in (-1, 0, 1):
            nf = file_name + df
            if 0 <= nf <= 7:
                for esq in enemy_pawns:
                    if chess.square_file(esq) == nf:
                        er = chess.square_rank(esq)
                        if (er - rank) * direction > 0:
                            passed = False
                            break
        if passed:
            advance = rank if color == chess.WHITE else 7 - rank
            bonus += 0.15 + 0.12 * advance
    return bonus


def _king_safety(board: chess.Board, color: chess.Color) -> float:
    king = _king_square(board, color)
    if king is None:
        return 0.0
    score = 0.0
    home_rank = 0 if color == chess.WHITE else 7
    if chess.square_rank(king) == home_rank:
        score += 0.15
    if king in (chess.C1, chess.G1, chess.C8, chess.G8):
        score += 0.35
    king_zone = chess.SquareSet(chess.BB_KING_ATTACKS[king]) | chess.SquareSet([king])
    enemy_attacks = 0
    for sq in king_zone:
        if board.attackers(not color, sq):
            enemy_attacks += 1
    score -= enemy_attacks * 0.10
    direction = 1 if color == chess.WHITE else -1
    shield = 0
    for df in (-1, 0, 1):
        nf = chess.square_file(king) + df
        nr = chess.square_rank(king) + direction
        if 0 <= nf <= 7 and 0 <= nr <= 7:
            piece = board.piece_at(chess.square(nf, nr))
            if piece is not None and piece.color == color and piece.piece_type == chess.PAWN:
                shield += 1
    score += shield * 0.08
    return score


def static_eval_cp(board: chess.Board) -> int:
    if board.is_checkmate():
        return -100000 if board.turn == chess.WHITE else 100000
    if board.is_stalemate() or board.is_insufficient_material():
        return 0

    score = material_value(board, chess.WHITE) - material_value(board, chess.BLACK)
    score += (_mobility(board, chess.WHITE) - _mobility(board, chess.BLACK)) * 0.014
    score += _structure_bonus(board, chess.WHITE) - _structure_bonus(board, chess.BLACK)
    score += _king_safety(board, chess.WHITE) - _king_safety(board, chess.BLACK)

    for color, sign in ((chess.WHITE, 1.0), (chess.BLACK, -1.0)):
        if len(board.pieces(chess.BISHOP, color)) >= 2:
            score += sign * 0.30
        for sq in board.pieces(chess.KNIGHT, color) | board.pieces(chess.BISHOP, color):
            if sq in CENTER:
                score += sign * 0.12
            elif sq in EXTENDED_CENTER:
                score += sign * 0.05
        for sq in board.pieces(chess.PAWN, color):
            rank = chess.square_rank(sq)
            advance = rank if color == chess.WHITE else 7 - rank
            if chess.square_file(sq) in (3, 4):
                score += sign * 0.03 * advance
        for sq in board.pieces(chess.ROOK, color):
            file_name = chess.square_file(sq)
            friendly_pawns = [p for p in _pawns(board, color) if chess.square_file(p) == file_name]
            enemy_pawns = [p for p in _pawns(board, not color) if chess.square_file(p) == file_name]
            if not friendly_pawns and not enemy_pawns:
                score += sign * 0.20
        for sq in board.pieces(chess.QUEEN, color):
            if chess.square_rank(sq) in (0, 7) and board.fullmove_number < 12:
                score -= sign * 0.10

    return int(round(score * 100))


def best_move_static(board: chess.Board) -> tuple[chess.Move | None, int, list[tuple[chess.Move, int]]]:
    if board.is_game_over(claim_draw=False):
        return None, static_eval_cp(board), []
    results: list[tuple[chess.Move, int]] = []
    sign = 1 if board.turn == chess.WHITE else -1
    for move in board.legal_moves:
        probe = board.copy(stack=False)
        probe.push(move)
        if probe.is_checkmate():
            value = sign * 100000
        elif probe.is_stalemate() or probe.is_insufficient_material():
            value = 0
        else:
            value = static_eval_cp(probe) * sign
        results.append((move, value))
    results.sort(key=lambda item: item[1], reverse=True)
    if not results:
        return None, static_eval_cp(board), []
    return results[0][0], results[0][1], results
