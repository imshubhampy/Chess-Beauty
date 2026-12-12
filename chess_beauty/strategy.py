from __future__ import annotations

import chess

from .heuristics import piece_value

CENTER_SQUARES = {chess.D4, chess.E4, chess.D5, chess.E5}
WIDE_CENTER = {chess.C3, chess.D3, chess.E3, chess.F3, chess.C4, chess.D4, chess.E4, chess.F4,
               chess.C5, chess.D5, chess.E5, chess.F5, chess.C6, chess.D6, chess.E6, chess.F6}


def phase_of(board: chess.Board) -> str:
    non_pawn = 0.0
    for color in (chess.WHITE, chess.BLACK):
        for piece_type in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN):
            non_pawn += len(board.pieces(piece_type, color)) * piece_value(chess.Piece(piece_type, color))
    total_pawns = len(board.pieces(chess.PAWN, chess.WHITE)) + len(board.pieces(chess.PAWN, chess.BLACK))
    queens = len(board.pieces(chess.QUEEN, chess.WHITE)) + len(board.pieces(chess.QUEEN, chess.BLACK))
    if non_pawn <= 12.5 or (non_pawn <= 19.0 and queens == 0 and total_pawns <= 12):
        return "endgame"
    if board.fullmove_number <= 9 and non_pawn >= 54.0:
        return "opening"
    return "middlegame"


def _pawns(board: chess.Board, color: chess.Color) -> set[int]:
    return set(board.pieces(chess.PAWN, color))


def _between(a: int, b: int) -> list[int]:
    af, ar = chess.square_file(a), chess.square_rank(a)
    bf, br = chess.square_file(b), chess.square_rank(b)
    if af == bf:
        step = 1 if br > ar else -1
        return [chess.square(af, rank) for rank in range(ar + step, br, step)]
    if ar == br:
        step = 1 if bf > af else -1
        return [chess.square(file_name, ar) for file_name in range(af + step, bf, step)]
    return []


def _pawn_structure(board: chess.Board, color: chess.Color) -> float:
    pawns = _pawns(board, color)
    enemy_pawns = _pawns(board, not color)
    score = 62.0
    files: dict[int, int] = {}
    for square in pawns:
        files[chess.square_file(square)] = files.get(chess.square_file(square), 0) + 1
    for file_name, count in files.items():
        if count > 1:
            score -= 6.0 * (count - 1)
    for square in pawns:
        file_name = chess.square_file(square)
        rank = chess.square_rank(square)
        direction = 1 if color == chess.WHITE else -1
        adjacent = [files.get(file_name - 1, 0), files.get(file_name + 1, 0)]
        if not any(adjacent):
            score -= 5.0
        defended = board.attackers(color, square)
        if defended:
            score += 2.0
        passed = True
        for enemy in enemy_pawns:
            if abs(chess.square_file(enemy) - file_name) <= 1:
                if (chess.square_rank(enemy) - rank) * direction > 0:
                    passed = False
                    break
        if passed:
            advance = rank if color == chess.WHITE else 7 - rank
            score += 4.0 + advance * 1.4
        if file_name in (3, 4):
            score += 1.5
    connected = 0
    for square in pawns:
        for df in (-1, 1):
            nf = chess.square_file(square) + df
            if 0 <= nf <= 7:
                for dr in (-1, 0, 1):
                    nr = chess.square_rank(square) + dr
                    if 0 <= nr <= 7 and chess.square(nf, nr) in pawns:
                        connected += 1
    score += min(8.0, connected * 0.8)
    return max(0.0, min(100.0, score))


def _space(board: chess.Board, color: chess.Color) -> float:
    controlled: set[int] = set()
    for square in chess.SQUARES:
        piece = board.piece_at(square)
        if piece is not None and piece.color == color:
            controlled |= set(board.attacks(square))
    count = 0
    for square in controlled:
        rank = chess.square_rank(square)
        if (color == chess.WHITE and rank >= 4) or (color == chess.BLACK and rank <= 3):
            count += 1
    return min(100.0, 25.0 + count * 3.0)


def _center_control(board: chess.Board, color: chess.Color) -> float:
    score = 0.0
    for square in CENTER_SQUARES:
        score += min(3, len(board.attackers(color, square))) * 7.0
    for square in WIDE_CENTER:
        score += min(2, len(board.attackers(color, square))) * 1.5
    return max(0.0, min(100.0, 20.0 + score))


def _king_safety(board: chess.Board, color: chess.Color) -> float:
    king = board.king(color)
    if king is None:
        return 35.0
    score = 68.0
    home_rank = 0 if color == chess.WHITE else 7
    if chess.square_rank(king) == home_rank:
        score += 5.0
    if king in (chess.C1, chess.G1, chess.C8, chess.G8):
        score += 7.0
    zone = chess.SquareSet(chess.BB_KING_ATTACKS[king]) | chess.SquareSet([king])
    pressure = 0
    for square in zone:
        pressure += len(board.attackers(not color, square))
    score -= pressure * 3.0
    direction = 1 if color == chess.WHITE else -1
    shield = 0
    for df in (-1, 0, 1):
        nf = chess.square_file(king) + df
        nr = chess.square_rank(king) + direction
        if 0 <= nf <= 7 and 0 <= nr <= 7:
            piece = board.piece_at(chess.square(nf, nr))
            if piece is not None and piece.color == color and piece.piece_type == chess.PAWN:
                shield += 1
    score += shield * 3.0
    file_name = chess.square_file(king)
    friendly_pawns = [sq for sq in _pawns(board, color) if chess.square_file(sq) == file_name]
    enemy_pawns = [sq for sq in _pawns(board, not color) if chess.square_file(sq) == file_name]
    if not friendly_pawns:
        score -= 7.0
        if not enemy_pawns:
            score -= 6.0
    return max(0.0, min(100.0, score))


def _mobility(board: chess.Board, color: chess.Color) -> float:
    count = 0
    for square in chess.SQUARES:
        piece = board.piece_at(square)
        if piece is not None and piece.color == color and piece.piece_type != chess.KING:
            count += len(board.attacks(square))
    return max(0.0, min(100.0, count * 1.9))


def _outposts(board: chess.Board, color: chess.Color) -> int:
    count = 0
    for piece_type in (chess.KNIGHT, chess.BISHOP):
        for square in board.pieces(piece_type, color):
            own_pawn_support = any(
                board.piece_at(chess.square(chess.square_file(square) + df, chess.square_rank(square) - (1 if color == chess.WHITE else -1)))
                == chess.Piece(chess.PAWN, color)
                for df in (-1, 1)
                if 0 <= chess.square_file(square) + df <= 7
                and 0 <= chess.square_rank(square) - (1 if color == chess.WHITE else -1) <= 7
            )
            enemy_pawn_attack = False
            for enemy in board.pieces(chess.PAWN, not color):
                if square in board.attacks(enemy):
                    enemy_pawn_attack = True
                    break
            if own_pawn_support and not enemy_pawn_attack:
                count += 1
    return count


def _harmony(board: chess.Board, color: chess.Color) -> float:
    score = 32.0
    defended = 0
    for square in chess.SQUARES:
        piece = board.piece_at(square)
        if piece is not None and piece.color == color and piece.piece_type != chess.KING:
            if board.attackers(color, square):
                defended += 1
    score += min(20.0, defended * 2.0)
    rooks = list(board.pieces(chess.ROOK, color))
    for index, first in enumerate(rooks):
        for second in rooks[index + 1:]:
            between = _between(first, second)
            if between and not any(board.piece_at(sq) is not None for sq in between):
                score += 6.0
    if len(board.pieces(chess.BISHOP, color)) >= 2:
        score += 6.0
    trapped = 0
    for square in chess.SQUARES:
        piece = board.piece_at(square)
        if piece is not None and piece.color == color and piece.piece_type in (chess.KNIGHT, chess.BISHOP, chess.ROOK, chess.QUEEN):
            if len(board.attacks(square)) <= 1:
                trapped += 1
    score -= trapped * 5.0
    return max(0.0, min(100.0, score))


def _richness(
    board: chess.Board,
    space_white: float | None = None,
    space_black: float | None = None,
    outposts: int | None = None,
) -> float:
    score = 40.0
    pawns_white = _pawns(board, chess.WHITE)
    pawns_black = _pawns(board, chess.BLACK)
    tension = 0
    for square in pawns_white:
        for enemy in board.attacks(square):
            if enemy in pawns_black:
                tension += 1
    for square in pawns_black:
        for enemy in board.attacks(square):
            if enemy in pawns_white:
                tension += 1
    score += min(12.0, tension * 2.0)
    open_files = 0
    for file_name in range(8):
        white_pawns = [sq for sq in pawns_white if chess.square_file(sq) == file_name]
        black_pawns = [sq for sq in pawns_black if chess.square_file(sq) == file_name]
        if not white_pawns and not black_pawns:
            open_files += 1
        elif not white_pawns or not black_pawns:
            score += 1.2
    score += open_files * 1.5
    if outposts is None:
        outposts = _outposts(board, chess.WHITE) + _outposts(board, chess.BLACK)
    score += min(9.0, outposts * 3.0)
    for color in (chess.WHITE, chess.BLACK):
        if len(board.pieces(chess.BISHOP, color)) >= 2:
            score += 3.0
        if chess.square_file(board.king(color)) in (2, 6):
            score += 1.5
    if space_white is None:
        space_white = _space(board, chess.WHITE)
    if space_black is None:
        space_black = _space(board, chess.BLACK)
    score += min(8.0, abs(space_white - space_black) * 0.25)
    queens = len(board.pieces(chess.QUEEN, chess.WHITE)) + len(board.pieces(chess.QUEEN, chess.BLACK))
    if queens:
        score += 4.0
    passed = 0
    for color in (chess.WHITE, chess.BLACK):
        for square in _pawns(board, color):
            direction = 1 if color == chess.WHITE else -1
            blocked = False
            for enemy in _pawns(board, not color):
                if abs(chess.square_file(enemy) - chess.square_file(square)) <= 1:
                    if (chess.square_rank(enemy) - chess.square_rank(square)) * direction > 0:
                        blocked = True
                        break
            if not blocked:
                passed += 1
    score += min(8.0, passed * 1.5)
    return max(0.0, min(100.0, score))


def _attack(board: chess.Board, attacker: chess.Color) -> float:
    enemy_king = board.king(not attacker)
    if enemy_king is None:
        return 0.0
    zone = chess.SquareSet(chess.BB_KING_ATTACKS[enemy_king]) | chess.SquareSet([enemy_king])
    file_name = chess.square_file(enemy_king)
    rank = chess.square_rank(enemy_king)
    direction = -1 if attacker == chess.WHITE else 1
    for df in (-1, 0, 1):
        nf = file_name + df
        nr = rank + direction
        if 0 <= nf <= 7 and 0 <= nr <= 7:
            zone.add(chess.square(nf, nr))
    pressure = 0
    for square in zone:
        pressure += len(board.attackers(attacker, square))
    pieces_in_half = 0
    for square in chess.SQUARES:
        piece = board.piece_at(square)
        if piece is not None and piece.color == attacker and piece.piece_type != chess.KING:
            rank = chess.square_rank(square)
            if (attacker == chess.WHITE and rank >= 4) or (attacker == chess.BLACK and rank <= 3):
                pieces_in_half += 1
    king_exposure = 0
    enemy_shelter = 0
    shield_dir = -1 if not attacker == chess.WHITE else 1
    for df in (-1, 0, 1):
        nf = file_name + df
        nr = rank + shield_dir
        if 0 <= nf <= 7 and 0 <= nr <= 7:
            piece = board.piece_at(chess.square(nf, nr))
            if piece is not None and piece.color == (not attacker) and piece.piece_type == chess.PAWN:
                enemy_shelter += 1
    if enemy_shelter == 0:
        king_exposure += 14
    elif enemy_shelter == 1:
        king_exposure += 7
    score = 12.0 + pressure * 4.2 + pieces_in_half * 2.6 + king_exposure
    if board.is_check():
        score += 8.0
    return max(0.0, min(100.0, score))


def _endgame(board: chess.Board, color: chess.Color) -> float:
    king = board.king(color)
    enemy_king = board.king(not color)
    if king is None or enemy_king is None:
        return 35.0
    center_distance = abs(chess.square_file(king) - 3.5) + abs(chess.square_rank(king) - 3.5)
    activity = max(0.0, 36.0 - center_distance * 9.0)
    score = 32.0 + activity
    passed_own = 0
    passed_enemy = 0
    for square in _pawns(board, color):
        direction = 1 if color == chess.WHITE else -1
        blocked = False
        for enemy in _pawns(board, not color):
            if abs(chess.square_file(enemy) - chess.square_file(square)) <= 1:
                if (chess.square_rank(enemy) - chess.square_rank(square)) * direction > 0:
                    blocked = True
                    break
        if not blocked:
            advance = chess.square_rank(square) if color == chess.WHITE else 7 - chess.square_rank(square)
            passed_own += 1
            score += 6.0 + advance * 2.0
    for square in _pawns(board, not color):
        direction = 1 if color == chess.BLACK else -1
        blocked = False
        for enemy in _pawns(board, color):
            if abs(chess.square_file(enemy) - chess.square_file(square)) <= 1:
                if (chess.square_rank(enemy) - chess.square_rank(square)) * direction > 0:
                    blocked = True
                    break
        if not blocked:
            passed_enemy += 1
            score -= 4.0
    rooks = board.pieces(chess.ROOK, color)
    if rooks:
        score += 5.0
    score += min(10.0, _mobility(board, color) * 0.08)
    return max(0.0, min(100.0, score))


# Side features depend only on piece placement, so they can be cached by
# board FEN. In a real game the "after" position of one move is the "before"
# position of the next, and repetition draws revisit the same placements
# many times; without this cache pawn/space/outpost work was repeated up
# to three times per move.
_SIDE_CACHE: dict[tuple[str, bool], dict[str, float]] = {}
_RICHNESS_CACHE: dict[str, float] = {}
_CACHE_LIMIT = 20000


def _side_snapshot(board: chess.Board, color: chess.Color) -> dict[str, float]:
    key = (board.board_fen(), color)
    cached = _SIDE_CACHE.get(key)
    if cached is not None:
        return cached
    snapshot = {
        "pawn_structure": _pawn_structure(board, color),
        "space": _space(board, color),
        "center": _center_control(board, color),
        "harmony": _harmony(board, color),
        "king_safety": _king_safety(board, color),
        "mobility": _mobility(board, color),
        "outposts": float(_outposts(board, color)),
    }
    if len(_SIDE_CACHE) >= _CACHE_LIMIT:
        _SIDE_CACHE.clear()
        _RICHNESS_CACHE.clear()
    _SIDE_CACHE[key] = snapshot
    return snapshot


def _richness_cached(board: chess.Board, white: dict[str, float], black: dict[str, float]) -> float:
    key = board.board_fen()
    cached = _RICHNESS_CACHE.get(key)
    if cached is None:
        cached = _richness(
            board,
            space_white=white["space"],
            space_black=black["space"],
            outposts=int(white["outposts"] + black["outposts"]),
        )
        _RICHNESS_CACHE[key] = cached
    return cached


def _clamp100(value: float) -> float:
    return max(0.0, min(100.0, value))


def position_features(before: chess.Board, after: chess.Board, mover: chess.Color, phase: str) -> dict[str, float | None]:
    """Mover-relative features: deltas (after - before) for the mover.

    The previous version averaged absolute after-position features for both
    sides, which gave the opponent's structure/space positive weight (so
    worsening the opponent could lower your score) and credited every move
    with the inherited position quality. Now the mover gains when their own
    pawn structure, space and centre control improve, or when the
    opponent's worsen; board-level richness is the only game-level term.
    """
    opponent = not mover
    mover_before = _side_snapshot(before, mover)
    mover_after = _side_snapshot(after, mover)
    opp_before = _side_snapshot(before, opponent)
    opp_after = _side_snapshot(after, opponent)

    strategic_delta = (
        0.35 * (mover_after["pawn_structure"] - mover_before["pawn_structure"])
        + 0.25 * (mover_after["space"] - mover_before["space"])
        + 0.15 * (mover_after["center"] - mover_before["center"])
        + 0.15 * (opp_before["pawn_structure"] - opp_after["pawn_structure"])
        + 0.10 * (opp_before["space"] - opp_after["space"])
    )
    white_after = mover_after if mover == chess.WHITE else opp_after
    black_after = opp_after if mover == chess.WHITE else mover_after
    richness = _richness_cached(after, white_after, black_after)
    strategic = _clamp100(52.0 + strategic_delta * 1.15 + (richness - 62.0) * 0.28)

    harmony_delta = mover_after["harmony"] - mover_before["harmony"]
    harmony = _clamp100(
        50.0 + harmony_delta * 1.6 + (mover_after["harmony"] - 55.0) * 0.35
    )
    attacking = _attack(after, mover)
    endgame: float | None = None
    endgame_delta: float | None = None
    if phase == "endgame":
        endgame_after = _endgame(after, mover)
        endgame_before = _endgame(before, mover)
        endgame_delta = endgame_after - endgame_before
        endgame = _clamp100(0.65 * endgame_after + 0.35 * (50.0 + endgame_delta * 1.5))
    return {
        "strategic": strategic,
        "harmony": harmony,
        "attacking": attacking,
        "endgame": endgame,
        "king_safety": mover_after["king_safety"],
        "mobility": mover_after["mobility"],
        "strategic_delta": strategic_delta,
        "harmony_delta": harmony_delta,
        "endgame_delta": endgame_delta,
    }


def strategic_summary(features: list[dict[str, float | None]]) -> dict[str, float]:
    values = [float(item["strategic"]) for item in features if item.get("strategic") is not None]
    harmony = [float(item["harmony"]) for item in features if item.get("harmony") is not None]
    return {
        "average": sum(values) / len(values) if values else 50.0,
        "peak": max(values) if values else 50.0,
        "harmony_average": sum(harmony) / len(harmony) if harmony else 50.0,
    }
