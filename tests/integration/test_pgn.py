from __future__ import annotations

import chess
import chess.pgn
import pytest

from chess_beauty.pgn import game_positions, headers_dict, read_games, select_game

FOOLS_MATE = """
[Event "Fool's mate"]
[Site "?"]
[Date "2026.12.12"]
[White "White"]
[Black "Black"]
[Result "0-1"]

1. f3 e5 2. g4 Qh4# 0-1
"""

TWO_GAMES = FOOLS_MATE + """

[Event "Second game"]
[Result "1-0"]

1. e4 e5 2. Nf3 Nc6 1-0
"""


def test_read_single_game():
    games = read_games(text=FOOLS_MATE)
    assert len(games) == 1
    assert games[0].headers["Event"] == "Fool's mate"


def test_read_multiple_games():
    games = read_games(text=TWO_GAMES)
    assert len(games) == 2
    assert select_game(games, 1).headers["Event"] == "Second game"


def test_select_game_out_of_range():
    games = read_games(text=FOOLS_MATE)
    with pytest.raises(IndexError):
        select_game(games, 2)
    with pytest.raises(IndexError):
        select_game(games, -1)


def test_empty_input_rejected():
    with pytest.raises(ValueError):
        read_games(text="")


def test_game_positions_and_headers():
    game = select_game(read_games(text=FOOLS_MATE), 0)
    moves, positions = game_positions(game)
    assert len(moves) == 4
    assert len(positions) == 5
    assert positions[0] == chess.Board()
    assert positions[-1].is_checkmate()
    headers = headers_dict(game)
    assert headers["Result"] == "0-1"


def test_illegal_mainline_move_rejected():
    game = chess.pgn.Game()
    node = game.add_variation(chess.Move.from_uci("e2e4"))
    node = node.add_variation(chess.Move.from_uci("e7e5"))
    node.add_variation(chess.Move.from_uci("e2e5"))
    with pytest.raises(ValueError):
        game_positions(game)


def test_game_without_moves_rejected():
    game = chess.pgn.Game()
    with pytest.raises(ValueError):
        game_positions(game)
