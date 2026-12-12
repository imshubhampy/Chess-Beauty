from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Callable

import chess
import chess.engine

from .heuristics import best_move_static, static_eval_cp
from .models import PositionEval

MATE_CP = 100000.0
ProgressCallback = Callable[[int, int, str], None]


def _candidate_dirs() -> list[Path]:
    package_root = Path(__file__).resolve().parent.parent
    return [Path.cwd(), package_root]


def find_stockfish(explicit: str | None = None) -> Path | None:
    if explicit and explicit not in {"auto", "none"}:
        path = Path(explicit).expanduser()
        return path if path.is_file() else None

    for variable in ("CBI_STOCKFISH", "STOCKFISH_PATH"):
        value = os.environ.get(variable)
        if value:
            path = Path(value).expanduser()
            if path.is_file():
                return path

    # Prefer the bundled Windows build in the project, even when another
    # Stockfish binary happens to be found earlier by a broad filename glob.
    project_binary = _candidate_dirs()[1] / "stockfish" / "stockfish-windows-x86-64-universal.exe"
    if project_binary.is_file():
        return project_binary

    for base in _candidate_dirs():
        direct = base / "stockfish"
        if direct.is_dir():
            for pattern in ("stockfish*.exe", "stockfish*"):
                for candidate in sorted(direct.glob(pattern)):
                    if candidate.is_file() and (candidate.suffix.lower() == ".exe" or os.access(candidate, os.X_OK)):
                        return candidate
        for pattern in ("stockfish*.exe", "stockfish"):
            for candidate in sorted(base.glob(pattern)):
                if candidate.is_file():
                    return candidate

    on_path = shutil.which("stockfish")
    if on_path:
        return Path(on_path)

    for candidate in (
        Path(r"C:\Program Files\Stockfish\stockfish.exe"),
        Path(r"C:\Program Files\stockfish\stockfish.exe"),
        Path.home() / "stockfish" / "stockfish.exe",
    ):
        if candidate.is_file():
            return candidate
    return None


def _score_to_white(score: chess.engine.Score) -> tuple[float, int | None]:
    white = score.white()
    if white.is_mate():
        mate = white.mate()
        if mate is None:
            return 0.0, None
        if mate == 0:
            return (-MATE_CP if white > chess.engine.Cp(0) else MATE_CP), (1 if white > chess.engine.Cp(0) else -1)
        value = MATE_CP - min(abs(mate), 500)
        return (value if mate > 0 else -value), mate
    cp = white.score()
    return float(cp if cp is not None else 0), None


def _terminal_eval(board: chess.Board, source: str, depth: int) -> PositionEval:
    if board.is_checkmate():
        white_mated = board.turn == chess.WHITE
        return PositionEval(
            cp_white=-MATE_CP if white_mated else MATE_CP,
            mate_white=-1 if white_mated else 1,
            best_move_uci=None,
            source=source,
            depth=depth,
            terminal="checkmate",
        )
    terminal = "stalemate" if board.is_stalemate() else "draw"
    return PositionEval(
        cp_white=0.0,
        mate_white=None,
        best_move_uci=None,
        source=source,
        depth=depth,
        terminal=terminal,
    )


def _engine_eval(board: chess.Board, engine: chess.engine.SimpleEngine, depth: int, multipv: int) -> PositionEval:
    if board.is_game_over(claim_draw=False):
        return _terminal_eval(board, "stockfish", depth)
    infos = engine.analyse(board, chess.engine.Limit(depth=depth), multipv=max(1, multipv))
    if isinstance(infos, dict):
        infos = [infos]
    entries: list[dict[str, object]] = []
    for info in infos:
        pv = info.get("pv") or []
        move = pv[0].uci() if pv else None
        score = info.get("score")
        if score is None:
            cp, mate = 0.0, None
        else:
            cp, mate = _score_to_white(score)
        entries.append({"move": move, "cp_white": cp, "mate_white": mate})
    if not entries:
        return PositionEval(0.0, None, None, "stockfish", depth)
    return PositionEval(
        cp_white=float(entries[0]["cp_white"]),
        mate_white=entries[0]["mate_white"],  # type: ignore[arg-type]
        best_move_uci=entries[0]["move"],  # type: ignore[arg-type]
        source="stockfish",
        depth=depth,
        multipv=entries,
    )


def _adaptive_depth(board: chess.Board, base_depth: int) -> int:
    """Spend a little more search on forcing positions, while leaving quiet
    positions at the requested depth. This is deliberately capped so the
    default remains predictable in cost."""
    if board.is_check():
        return base_depth + 2
    forcing_options = 0
    for move in board.legal_moves:
        if move.promotion is not None or board.is_capture(move) or board.gives_check(move):
            forcing_options += 1
            if forcing_options >= 1:
                return base_depth + 1
    return base_depth


def _heuristic_eval(board: chess.Board) -> PositionEval:
    if board.is_game_over(claim_draw=False):
        return _terminal_eval(board, "heuristic", 1)
    best_move, best_value, ranked = best_move_static(board)
    sign = 1 if board.turn == chess.WHITE else -1
    entries = []
    for move, value in ranked[:3]:
        white_value = value * sign
        entries.append({"move": move.uci(), "cp_white": white_value, "mate_white": None})
    position_cp = float(static_eval_cp(board))
    return PositionEval(
        cp_white=position_cp,
        mate_white=None,
        best_move_uci=best_move.uci() if best_move else None,
        source="heuristic",
        depth=1,
        multipv=entries,
    )


def analyze_positions(
    positions: list[chess.Board],
    engine_mode: str = "auto",
    depth: int = 12,
    multipv: int = 3,
    threads: int = 2,
    hash_mb: int = 256,
    progress: ProgressCallback | None = None,
) -> tuple[dict[str, PositionEval], str, str | None]:
    unique_fens = list(dict.fromkeys(position.fen() for position in positions))
    total = len(unique_fens)
    results: dict[str, PositionEval] = {}

    engine_path = find_stockfish(engine_mode)
    if engine_mode != "none" and engine_path is not None:
        try:
            with chess.engine.SimpleEngine.popen_uci(str(engine_path)) as engine:
                try:
                    engine.configure({"Threads": max(1, threads), "Hash": max(16, hash_mb)})
                except chess.engine.EngineError:
                    pass
                for index, fen in enumerate(unique_fens, start=1):
                    board = chess.Board(fen)
                    results[fen] = _engine_eval(board, engine, _adaptive_depth(board, depth), multipv)
                    if progress:
                        progress(index, total, fen)
            return results, "stockfish", str(engine_path)
        except (chess.engine.EngineError, OSError, PermissionError):
            results = {}

    for index, fen in enumerate(unique_fens, start=1):
        board = chess.Board(fen)
        results[fen] = _heuristic_eval(board)
        if progress:
            progress(index, total, fen)
    return results, "heuristic", None


def best_score_white(ev: PositionEval) -> float:
    if ev.multipv:
        return float(ev.multipv[0].get("cp_white", ev.cp_white))
    return ev.cp_white
