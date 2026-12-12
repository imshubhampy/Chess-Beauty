from __future__ import annotations

import chess

from .heuristics import piece_value

MOTIF_WEIGHTS = {
    "check": 4,
    "capture": 2,
    "checkmate": 34,
    "back_rank_mate": 32,
    "smothered_mate": 34,
    "fork": 18,
    "double_attack": 10,
    "pin": 9,
    "absolute_pin": 14,
    "skewer": 13,
    "discovered_attack": 16,
    "discovered_check": 21,
    "double_check": 26,
    "greek_gift": 28,
    "promotion": 12,
    "underpromotion": 30,
    "en_passant": 7,
    "hanging_piece": 7,
    "winning_capture": 9,
    "deflection": 12,
    "zwischenzug": 15,
    "windmill": 36,
    "queen_trap": 18,
    "mate_threat": 10,
    "quiet_brilliancy": 16,
}

DIAGONALS = ((1, 1), (1, -1), (-1, 1), (-1, -1))
ORTHOGONALS = ((1, 0), (-1, 0), (0, 1), (0, -1))


def _onboard(file_name: int, rank: int) -> bool:
    return 0 <= file_name <= 7 and 0 <= rank <= 7


def _ray(board: chess.Board, square: int, directions: tuple[tuple[int, int], ...]) -> list[tuple[int, chess.Piece]]:
    found: list[tuple[int, chess.Piece]] = []
    file_name = chess.square_file(square)
    rank = chess.square_rank(square)
    for df, dr in directions:
        current_file = file_name + df
        current_rank = rank + dr
        while _onboard(current_file, current_rank):
            current = chess.square(current_file, current_rank)
            piece = board.piece_at(current)
            if piece is not None:
                found.append((current, piece))
                break
            current_file += df
            current_rank += dr
    return found


def _fork_targets(board: chess.Board, square: int) -> set[int]:
    piece = board.piece_at(square)
    if piece is None:
        return set()
    targets: set[int] = set()
    for target in board.attacks(square):
        victim = board.piece_at(target)
        if victim is not None and victim.color != piece.color:
            if victim.piece_type == chess.KING or piece_value(victim) >= 3.0:
                targets.add(target)
    return targets


def _slider_motifs(board: chess.Board, square: int) -> set[str]:
    piece = board.piece_at(square)
    if piece is None or piece.piece_type not in (chess.BISHOP, chess.ROOK, chess.QUEEN):
        return set()
    directions: tuple[tuple[int, int], ...]
    if piece.piece_type == chess.BISHOP:
        directions = DIAGONALS
    elif piece.piece_type == chess.ROOK:
        directions = ORTHOGONALS
    else:
        directions = DIAGONALS + ORTHOGONALS
    labels: set[str] = set()
    file_name = chess.square_file(square)
    rank = chess.square_rank(square)
    for df, dr in directions:
        current_file = file_name + df
        current_rank = rank + dr
        first: chess.Piece | None = None
        second: chess.Piece | None = None
        while _onboard(current_file, current_rank):
            current = chess.square(current_file, current_rank)
            occupant = board.piece_at(current)
            if occupant is not None:
                if occupant.color == piece.color:
                    break
                if first is None:
                    first = occupant
                else:
                    second = occupant
                    break
            current_file += df
            current_rank += dr
        if first is None or second is None:
            continue
        first_value = piece_value(first)
        second_value = piece_value(second)
        if second.piece_type == chess.KING:
            labels.add("absolute_pin")
            labels.add("pin")
        elif first_value < second_value:
            labels.add("pin")
        elif first_value > second_value:
            labels.add("skewer")
    return labels


def _between(a: int, b: int) -> list[int]:
    af, ar = chess.square_file(a), chess.square_rank(a)
    bf, br = chess.square_file(b), chess.square_rank(b)
    if af == bf:
        step_r = 1 if br > ar else -1
        return [chess.square(af, rank) for rank in range(ar + step_r, br, step_r)]
    if ar == br:
        step_f = 1 if bf > af else -1
        return [chess.square(file_name, ar) for file_name in range(af + step_f, bf, step_f)]
    if abs(bf - af) == abs(br - ar):
        step_f = 1 if bf > af else -1
        step_r = 1 if br > ar else -1
        squares = []
        file_name, rank = af + step_f, ar + step_r
        while (file_name, rank) != (bf, br):
            squares.append(chess.square(file_name, rank))
            file_name += step_f
            rank += step_r
        return squares
    return []


def _discovered_motifs(before: chess.Board, move: chess.Move, after: chess.Board) -> set[str]:
    labels: set[str] = set()
    checkers = after.checkers()
    if checkers and move.to_square not in checkers:
        labels.add("discovered_check")
    mover = after.piece_at(move.to_square)
    if mover is None:
        return labels
    for slider_sq in chess.SQUARES:
        slider = after.piece_at(slider_sq)
        if slider is None or slider.color != mover.color or slider_sq == move.to_square:
            continue
        if slider.piece_type not in (chess.BISHOP, chess.ROOK, chess.QUEEN):
            continue
        for target_sq in chess.SQUARES:
            target = after.piece_at(target_sq)
            if target is None or target.color == mover.color:
                continue
            if target.piece_type not in (chess.KING, chess.QUEEN, chess.ROOK):
                continue
            between = _between(slider_sq, target_sq)
            if not between:
                continue
            if any(after.piece_at(sq) is not None for sq in between):
                continue
            if move.from_square not in between:
                continue
            before_between = _between(slider_sq, target_sq)
            if move.from_square not in before_between:
                continue
            before_blockers = [sq for sq in before_between if before.piece_at(sq) is not None]
            if before_blockers == [move.from_square]:
                labels.add("discovered_attack")
    return labels


def _is_back_rank_mate(board: chess.Board) -> bool:
    if not board.is_checkmate():
        return False
    mated_color = board.turn
    king = board.king(mated_color)
    if king is None:
        return False
    home_rank = 0 if mated_color == chess.WHITE else 7
    if chess.square_rank(king) != home_rank:
        return False
    file_name = chess.square_file(king)
    for offset in (-1, 0, 1):
        nf = file_name + offset
        if 0 <= nf <= 7:
            near = chess.square(nf, home_rank)
            if near == king:
                continue
            piece = board.piece_at(near)
            if piece is not None and piece.color == mated_color:
                return True
    return False


def _is_smothered_mate(board: chess.Board) -> bool:
    if not board.is_checkmate():
        return False
    checkers = board.checkers()
    if not checkers or not any(board.piece_at(sq).piece_type == chess.KNIGHT for sq in checkers):
        return False
    king = board.king(board.turn)
    if king is None:
        return False
    escape = chess.SquareSet(chess.BB_KING_ATTACKS[king])
    own_blockers = 0
    for sq in escape:
        piece = board.piece_at(sq)
        if piece is not None and piece.color == board.turn:
            own_blockers += 1
    return own_blockers >= 6


def _greek_gift(before: chess.Board, move: chess.Move, after: chess.Board) -> bool:
    piece = before.piece_at(move.from_square)
    if piece is None or piece.piece_type != chess.BISHOP or not after.is_check():
        return False
    if piece.color == chess.WHITE and move.to_square == chess.H7:
        return True
    if piece.color == chess.BLACK and move.to_square == chess.H2:
        return True
    return False


def detect_motifs(before: chess.Board, move: chess.Move, after: chess.Board) -> tuple[list[str], dict[str, object]]:
    labels: set[str] = set()
    details: dict[str, object] = {}
    piece = before.piece_at(move.from_square)
    if piece is None:
        return [], details

    forked_before = _fork_targets(before, move.from_square)
    forked_after = _fork_targets(after, move.to_square)
    new_targets = forked_after - forked_before
    if len(forked_after) >= 2 and new_targets:
        labels.add("fork")
        if len(forked_after) >= 3:
            labels.add("double_attack")
        details["fork_targets"] = [chess.square_name(sq) for sq in sorted(forked_after)]

    pins_before = _slider_motifs(before, move.from_square)
    pins_after = _slider_motifs(after, move.to_square)
    for label in pins_after - pins_before:
        labels.add(label)

    labels |= _discovered_motifs(before, move, after)

    if after.is_check():
        labels.add("check")
        if after.is_checkmate():
            labels.add("checkmate")
            if _is_back_rank_mate(after):
                labels.add("back_rank_mate")
            if _is_smothered_mate(after):
                labels.add("smothered_mate")
        if len(after.checkers()) >= 2:
            labels.add("double_check")
    if _greek_gift(before, move, after):
        labels.add("greek_gift")

    if before.is_capture(move):
        labels.add("capture")
        captured_sq = move.to_square
        captured = before.piece_at(captured_sq)
        if captured is not None:
            defender = after.attackers(not piece.color, captured_sq)
            if not defender:
                labels.add("hanging_piece")
            if piece_value(captured) > piece_value(piece):
                labels.add("winning_capture")
    if move.promotion:
        labels.add("promotion")
        if move.promotion != chess.QUEEN:
            labels.add("underpromotion")
    if before.is_en_passant(move):
        labels.add("en_passant")

    labels = {label for label in labels if label in MOTIF_WEIGHTS or label in {"capture", "double_attack"}}
    ordered = [label for label in MOTIF_WEIGHTS if label in labels]
    return ordered, details


def tactical_value(motifs: list[str], details: dict[str, object], is_best: bool, cpl: int | None) -> float:
    score = sum(MOTIF_WEIGHTS.get(motif, 0) for motif in motifs)
    if "fork" in motifs and len(details.get("fork_targets", [])) >= 2:
        score += 3
    if is_best:
        score += 4
    if cpl is not None and cpl <= 15:
        score += 3
    return max(0.0, min(100.0, float(score)))


def forcing_move(before: chess.Board, move: chess.Move, after: chess.Board) -> bool:
    return after.is_check() or before.is_capture(move) or move.promotion is not None or after.is_checkmate()


def motif_label(motif: str) -> str:
    return motif.replace("_", " ")
