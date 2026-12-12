"""Seven-game CBI and per-category regression baseline."""
from __future__ import annotations

import pathlib

import pytest

from chess_beauty import analyze_game, read_games, select_game
from chess_beauty.engine import find_stockfish

EXAMPLES = pathlib.Path(__file__).resolve().parents[2] / "examples"

# Heuristic CBI bands (tightened as calibration stabilises).
HEURISTIC_BANDS = {
    "fools_mate.pgn": (28.0, 44.0),
    "quiet_draw.pgn": (0.0, 34.9),
    "quiet_draw_engine.pgn": (30.0, 52.0),
    "game.pgn": (62.0, 86.0),
    "opera.pgn": (72.0, 90.0),
    "immortal.pgn": (72.0, 92.0),
    "game_of_the_century.pgn": (73.0, 93.0),
}

CATEGORY_KEYS = (
    "tactical_brilliance", "sacrificial_beauty", "creativity",
    "strategic_depth", "piece_harmony", "precision",
    "attacking_artistry", "endgame_mastery",
)

# Recorded with the built-in evaluator after the correctness fixes. Keeping
# complete category vectors catches shifts hidden by the final weighted sum.
HEURISTIC_CATEGORIES = {
    "fools_mate.pgn": (70.2, 0.0, 9.1, 50.7, 50.4, 67.5, 46.1, 0.0),
    "quiet_draw.pgn": (31.3, 0.0, 5.2, 54.7, 55.0, 49.1, 25.7, 0.0),
    "quiet_draw_engine.pgn": (50.9, 0.0, 20.4, 53.7, 53.6, 52.0, 38.8, 0.0),
    "game.pgn": (70.6, 90.6, 45.2, 58.0, 54.8, 53.8, 52.2, 57.1),
    "opera.pgn": (82.4, 96.7, 38.1, 55.2, 53.4, 57.5, 60.0, 0.0),
    "immortal.pgn": (85.7, 93.4, 41.1, 53.8, 50.7, 55.9, 69.9, 0.0),
    "game_of_the_century.pgn": (77.2, 93.4, 38.1, 55.3, 53.8, 59.4, 81.4, 0.0),
}

STOCKFISH_CATEGORIES = {
    "fools_mate.pgn": (73.4, 0.0, 9.1, 50.7, 50.4, 65.3, 46.1, 0.0),
    "quiet_draw.pgn": (35.6, 0.0, 8.8, 54.7, 55.0, 69.3, 25.7, 0.0),
    "quiet_draw_engine.pgn": (51.9, 0.0, 20.4, 53.7, 53.6, 86.9, 38.8, 0.0),
    "game.pgn": (70.6, 93.3, 50.4, 58.0, 54.8, 80.8, 52.2, 55.2),
    "opera.pgn": (82.4, 98.8, 45.5, 55.2, 53.4, 78.5, 60.0, 0.0),
    "immortal.pgn": (85.7, 93.4, 49.8, 53.8, 50.7, 76.2, 69.9, 0.0),
    "game_of_the_century.pgn": (78.2, 97.2, 50.6, 55.3, 53.8, 85.9, 81.4, 0.0),
}


def _analyze(name: str, mode: str, **kwargs):
    games = read_games(str(EXAMPLES / name))
    return analyze_game(select_game(games, 0), engine_mode=mode, **kwargs)


def _category(analysis, key: str):
    return next(c for c in analysis.categories if c.key == key)


@pytest.mark.parametrize("name,low_high", HEURISTIC_BANDS.items())
def test_heuristic_golden_cbi(name, low_high):
    low, high = low_high
    analysis = _analyze(name, "none")
    assert analysis.engine_source == "heuristic"
    assert low <= analysis.cbi <= high, f"{name}: {analysis.cbi} not in [{low}, {high}]"
    actual = tuple(_category(analysis, key).score for key in CATEGORY_KEYS)
    assert actual == pytest.approx(HEURISTIC_CATEGORIES[name], abs=0.05)


def test_heuristic_quiet_draw_has_no_phantom_sacrifice():
    analysis = _analyze("quiet_draw.pgn", "none")
    sacrifice = _category(analysis, "sacrificial_beauty")
    assert sacrifice.applicable is False
    assert not any(record.sacrifice for record in analysis.moves)
    assert analysis.cbi < 35.0


def test_heuristic_ordering():
    scores = {name: _analyze(name, "none").cbi for name in HEURISTIC_BANDS}
    classics = min(scores["opera.pgn"], scores["immortal.pgn"], scores["game_of_the_century.pgn"])
    assert classics > scores["game.pgn"] > scores["quiet_draw_engine.pgn"]
    assert scores["quiet_draw.pgn"] < scores["fools_mate.pgn"] < scores["quiet_draw_engine.pgn"]


def test_heuristic_engine_draw_tactical_is_tempered():
    analysis = _analyze("quiet_draw_engine.pgn", "none")
    tactical = _category(analysis, "tactical_brilliance")
    assert tactical.score < 52.0


@pytest.mark.skipif(find_stockfish() is None, reason="Stockfish is not installed")
def test_stockfish_ordering_and_quiet_draw():
    scores = {}
    for name in HEURISTIC_BANDS:
        analysis = _analyze(name, "auto", depth=10, threads=1)
        assert analysis.engine_source == "stockfish"
        scores[name] = analysis.cbi
        actual = tuple(_category(analysis, key).score for key in CATEGORY_KEYS)
        assert actual == pytest.approx(STOCKFISH_CATEGORIES[name], abs=4.0)
    classics = min(scores["opera.pgn"], scores["immortal.pgn"], scores["game_of_the_century.pgn"])
    assert classics > scores["game.pgn"] > scores["quiet_draw_engine.pgn"]
    assert scores["quiet_draw.pgn"] < 35.0
    assert scores["quiet_draw.pgn"] == min(scores.values())
    assert scores["fools_mate.pgn"] < 55.0


@pytest.mark.skipif(find_stockfish() is None, reason="Stockfish is not installed")
def test_stockfish_quiet_draw_no_sacrifice():
    analysis = _analyze("quiet_draw.pgn", "auto", depth=10, threads=1)
    assert _category(analysis, "sacrificial_beauty").applicable is False
