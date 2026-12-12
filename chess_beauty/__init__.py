from __future__ import annotations

from .analysis import analyze_game
from .pgn import read_games, select_game
from .scoring import verdict_for

__all__ = ["analyze_game", "read_games", "select_game", "verdict_for"]
__version__ = "0.1.0"
