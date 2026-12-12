from __future__ import annotations

import chess.pgn

from .engine import ProgressCallback, analyze_positions
from .explain import build_summary, explain_move
from .features import build_records
from .models import GameAnalysis
from .moments import select_moments
from .pgn import game_positions, headers_dict
from .scoring import build_categories, final_score

BAR_FILLED = "█"
BAR_EMPTY = "░"


def _score_bar(value: float) -> str:
    filled = int(round(max(0.0, min(100.0, value)) / 5.0))
    return BAR_FILLED * filled + BAR_EMPTY * (20 - filled)


def analyze_game(
    game: chess.pgn.Game,
    engine_mode: str = "auto",
    depth: int = 12,
    multipv: int = 3,
    threads: int = 2,
    hash_mb: int = 256,
    top_n: int = 5,
    progress: ProgressCallback | None = None,
) -> GameAnalysis:
    moves, positions = game_positions(game)
    evals, source, path = analyze_positions(
        positions,
        engine_mode=engine_mode,
        depth=depth,
        multipv=multipv,
        threads=threads,
        hash_mb=hash_mb,
        progress=progress,
    )
    records = build_records(moves, positions, evals)
    for record in records:
        record.explanation = explain_move(record)
    categories = build_categories(records, engine_source=source)
    moments = select_moments(records, top_n=top_n)
    cbi, verdict = final_score(categories, records, moments)
    summary = build_summary(cbi, verdict, categories, moments, len(records))
    return GameAnalysis(
        headers=headers_dict(game),
        result=game.headers.get("Result", "*"),
        total_plies=len(records),
        cbi=cbi,
        verdict=verdict,
        categories=categories,
        moments=moments,
        moves=records,
        engine_source=source,
        engine_depth=(
            max((result.depth for result in evals.values()), default=depth)
            if source == "stockfish"
            else 1
        ),
        engine_path=path,
        summary=summary,
        score_bar=_score_bar(cbi),
    )
