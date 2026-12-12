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
    "stalemate_save": 24,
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


def _slider_directions(piece_type: chess.PieceType) -> tuple[tuple[int, int], ...]:
    if piece_type == chess.BISHOP:
        return DIAGONALS
    if piece_type == chess.ROOK:
        return ORTHOGONALS
    return DIAGONALS + ORTHOGONALS


def _discovered_motifs(before: chess.Board, move: chess.Move, after: chess.Board) -> set[str]:
    labels: set[str] = set()
    checkers = after.checkers()
    if checkers and move.to_square not in checkers:
        labels.add("discovered_check")
    mover = after.piece_at(move.to_square)
    if mover is None:
        return labels
    # Only friendly sliders can discover an attack, and the target must be
    # the first enemy piece on a ray through the vacated square. Walking
    # rays from each slider (instead of an all-pairs square scan) keeps this
    # proportional to the number of sliders.
    for piece_type in (chess.BISHOP, chess.ROOK, chess.QUEEN):
        for slider_sq in after.pieces(piece_type, mover.color):
            if slider_sq == move.to_square:
                continue
            for target_sq, target in _ray(after, slider_sq, _slider_directions(piece_type)):
                if target.color == mover.color:
                    continue
                if target.piece_type not in (chess.KING, chess.QUEEN, chess.ROOK):
                    continue
                between = _between(slider_sq, target_sq)
                if move.from_square not in between:
                    continue
                before_blockers = [
                    sq for sq in between if before.piece_at(sq) is not None
                ]
                if before_blockers == [move.from_square]:
                    labels.add("discovered_attack")
                    return labels
    return labels


def _nonking_attackers(board: chess.Board, color: chess.Color, square: int) -> chess.SquareSet:
    """Attackers of a square excluding the king (a king always "defends"
    its own escape squares, which would mask sole-defender effects)."""
    attackers = board.attackers(color, square)
    king = board.king(color)
    if king is not None and king in attackers:
        attackers = attackers - chess.SquareSet([king])
    return attackers


def _is_deflection(
    before: chess.Board, move: chess.Move, after: chess.Board, piece: chess.Piece
) -> bool:
    """A capture that removes the sole defender of a target the capturing
    piece now attacks (a piece, or a king escape square)."""
    if not before.is_capture(move):
        return False
    captured_sq = move.to_square
    if before.piece_at(captured_sq) is None:
        return False  # en passant has no defender on the landing square
    mover = piece.color
    opponent = not mover
    targets: set[int] = set()
    for square in after.attacks(move.to_square):
        victim = after.piece_at(square)
        if victim is not None and victim.color == opponent:
            targets.add(square)
    enemy_king = after.king(opponent)
    if enemy_king is not None:
        for square in chess.SquareSet(chess.BB_KING_ATTACKS[enemy_king]):
            if square in after.attacks(move.to_square):
                targets.add(square)
    for target_sq in targets:
        # The captured piece defended this target before the capture.
        if target_sq not in before.attacks(captured_sq):
            continue
        # The capturing piece did not attack it before moving.
        if target_sq in before.attacks(move.from_square):
            continue
        # No other defender remains (the king itself does not count).
        if _nonking_attackers(after, opponent, target_sq):
            continue
        return True
    return False


def _is_zwischenzug(
    before: chess.Board, move: chess.Move, after: chess.Board, piece: chess.Piece
) -> bool:
    """A checking move played instead of an available recapture: an enemy
    piece could have been taken (the pending recapture) but the mover
    inserts a check first."""
    if not after.is_check() or not before.move_stack:
        return False
    from .sacrifices import see

    mover = piece.color
    previous_move = before.peek()
    if not before.is_capture(previous_move) or before.is_capture(move):
        return False
    pending_square = previous_move.to_square
    pending_piece = before.piece_at(pending_square)
    if pending_piece is None or pending_piece.color == mover:
        return False
    legal = set(before.legal_moves)
    for from_sq in before.attackers(mover, pending_square):
        recapture = chess.Move(from_sq, pending_square)
        if recapture != move and recapture in legal and see(before, recapture) >= -0.01:
            return True
    return False


def _is_queen_trap(
    before: chess.Board, move: chess.Move, after: chess.Board, piece: chess.Piece
) -> bool:
    """The enemy queen is newly attacked, has at most one safe escape, and
    cannot profitably capture the attacker."""
    from .sacrifices import see

    mover = piece.color
    opponent = not mover
    for queen_sq in after.pieces(chess.QUEEN, opponent):
        if queen_sq == move.to_square:
            continue
        attackers = after.attackers(mover, queen_sq)
        if not attackers:
            continue
        newly_attacked = move.to_square in attackers or not before.attackers(mover, queen_sq)
        if not newly_attacked:
            continue
        safe_escapes = 0
        winning_capture = False
        for queen_move in after.legal_moves:
            if queen_move.from_square != queen_sq:
                continue
            if after.is_capture(queen_move):
                if see(after, queen_move) >= -0.01:
                    winning_capture = True
                    break
                continue
            probe = after.copy(stack=False)
            probe.push(queen_move)
            if not probe.attackers(mover, queen_move.to_square):
                safe_escapes += 1
        if not winning_capture and safe_escapes <= 1:
            return True
    return False


def _has_mating_move(board: chess.Board, mover: chess.Color) -> bool:
    for candidate in board.legal_moves:
        probe = board.copy(stack=False)
        probe.push(candidate)
        if probe.is_checkmate():
            return True
    return False


def _unstoppable_mate_threat(after: chess.Board, mover: chess.Color) -> bool:
    """Every legal reply still allows a mate-in-1 next move. When the
    opponent is not in check, first require that a hypothetical mate-in-1
    exists at all, which keeps the reply search rare."""
    if after.is_checkmate() or after.is_stalemate() or after.turn == mover:
        return False
    replies = list(after.legal_moves)
    if not replies:
        return False
    if not after.is_check():
        hypothetical = after.copy(stack=False)
        hypothetical.turn = mover
        has_candidate = False
        for candidate in hypothetical.legal_moves:
            victim = hypothetical.piece_at(candidate.to_square)
            if victim is not None and victim.piece_type == chess.KING:
                continue
            probe = hypothetical.copy(stack=False)
            probe.push(candidate)
            if probe.is_checkmate():
                has_candidate = True
                break
        if not has_candidate:
            return False
    for reply in replies:
        probe = after.copy(stack=False)
        probe.push(reply)
        if probe.is_checkmate():
            return False
        if not _has_mating_move(probe, mover):
            return False
    return True


def is_quiet_brilliancy(
    before: chess.Board,
    move: chess.Move,
    after: chess.Board,
    *,
    forcing: bool,
    in_top_moves: bool,
    winprob_loss_pp: float,
    strategic_delta: float,
) -> bool:
    """A non-forcing, engine-endorsed move with a large strategic gain.

    Evaluation-dependent (top-move rank, win-probability loss, strategic
    delta), so it lives here as a predicate used by feature building rather
    than inside the purely board-based detector.
    """
    return (
        not forcing
        and move.promotion is None
        and not before.is_capture(move)
        and not after.is_check()
        and in_top_moves
        and winprob_loss_pp <= 5.0
        and strategic_delta >= 10.0
    )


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

    if _is_deflection(before, move, after, piece):
        labels.add("deflection")
    if _is_zwischenzug(before, move, after, piece):
        labels.add("zwischenzug")
    if _is_queen_trap(before, move, after, piece):
        labels.add("queen_trap")
    if "checkmate" not in labels and _unstoppable_mate_threat(after, piece.color):
        labels.add("mate_threat")

    labels = {label for label in labels if label in MOTIF_WEIGHTS or label in {"capture", "double_attack"}}
    ordered = [label for label in MOTIF_WEIGHTS if label in labels]
    return ordered, details


# Motifs whose value depends on the outcome of the move. A fork or pin in a
# position the move actually loses (and that SEE / the evaluation does not
# confirm) is far less impressive than the same motif in a sound position.
_OUTCOME_GATED_MOTIFS = {
    "fork", "double_attack", "pin", "absolute_pin", "skewer",
    "winning_capture", "discovered_attack", "deflection", "zwischenzug",
    "queen_trap", "mate_threat", "promotion", "underpromotion",
    "en_passant",
}


def tactical_value(
    motifs: list[str],
    details: dict[str, object],
    is_best: bool,
    cpl: int | None,
    *,
    outcome_sound: bool = True,
    hanging_discounted: bool = False,
) -> float:
    score = 0.0
    for motif in motifs:
        weight = float(MOTIF_WEIGHTS.get(motif, 0))
        if motif in _OUTCOME_GATED_MOTIFS and not outcome_sound:
            weight *= 0.35
        if motif == "hanging_piece" and hanging_discounted:
            # The piece was hanging because the opponent just blundered;
            # credit the finder a little, not the full motif.
            weight *= 0.4
        score += weight
    if "fork" in motifs and len(details.get("fork_targets", [])) >= 2:
        score += 3 if outcome_sound else 1
    if is_best:
        score += 4
    if cpl is not None and cpl <= 15:
        score += 3
    return max(0.0, min(100.0, float(score)))


def forcing_move(before: chess.Board, move: chess.Move, after: chess.Board) -> bool:
    return after.is_check() or before.is_capture(move) or move.promotion is not None or after.is_checkmate()


def motif_label(motif: str) -> str:
    return motif.replace("_", " ")
