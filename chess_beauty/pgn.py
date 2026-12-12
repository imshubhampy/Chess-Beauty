from __future__ import annotations

import io
from pathlib import Path

import chess
import chess.pgn


def read_games(source: str | Path | None = None, text: str | None = None) -> list[chess.pgn.Game]:
    if text is not None:
        stream = io.StringIO(text)
        close = False
    elif source is not None:
        stream = open(Path(source), "r", encoding="utf-8-sig")
        close = True
    else:
        raise ValueError("A PGN path or PGN text is required")

    games: list[chess.pgn.Game] = []
    try:
        while True:
            game = chess.pgn.read_game(stream)
            if game is None:
                break
            games.append(game)
    finally:
        if close:
            stream.close()

    if not games:
        raise ValueError("No PGN games found in input")
    return games


def select_game(games: list[chess.pgn.Game], index: int = 0) -> chess.pgn.Game:
    if index < 0 or index >= len(games):
        raise IndexError(f"Game index {index} is out of range (found {len(games)} games)")
    return games[index]


def game_positions(game: chess.pgn.Game) -> tuple[list[chess.Move], list[chess.Board]]:
    board = game.board()
    moves: list[chess.Move] = []
    positions = [board.copy(stack=False)]

    for move in game.mainline_moves():
        if not board.is_legal(move):
            raise ValueError(f"Illegal move in PGN: {board.fen()} -> {move}")
        board.push(move)
        moves.append(move)
        positions.append(board.copy(stack=False))

    if not moves:
        raise ValueError("The selected PGN game has no moves")
    return moves, positions


def headers_dict(game: chess.pgn.Game) -> dict[str, str]:
    return {str(key): str(value) for key, value in game.headers.items()}
