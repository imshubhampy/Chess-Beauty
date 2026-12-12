from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class PositionEval:
    cp_white: float
    mate_white: int | None
    best_move_uci: str | None
    source: str
    depth: int
    multipv: list[dict[str, Any]] = field(default_factory=list)
    terminal: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class MoveRecord:
    ply: int
    move_number: int
    color: str
    san: str
    uci: str
    fen_before: str
    fen_after: str
    phase: str
    eval_before_cp: float | None = None
    eval_after_cp: float | None = None
    mate_before: int | None = None
    mate_after: int | None = None
    cpl: int | None = None
    best_move_uci: str | None = None
    best_move_san: str | None = None
    is_best_move: bool = False
    is_only_move: bool = False
    motifs: list[str] = field(default_factory=list)
    sacrifice: str | None = None
    material_given: float = 0.0
    forcing: bool = False
    tactical: float = 0.0
    sacrificial: float = 0.0
    creative: float = 0.0
    strategic: float = 0.0
    harmony: float = 0.0
    attacking: float = 0.0
    endgame: float | None = None
    precision: float = 50.0
    beauty: float = 0.0
    explanation: str = ""
    details: dict[str, Any] = field(default_factory=dict)

    def eval_label(self, before: bool = True) -> str:
        cp = self.eval_before_cp if before else self.eval_after_cp
        mate = self.mate_before if before else self.mate_after
        if mate is not None:
            if mate == 0:
                return "#"
            return f"M{abs(mate)}" if mate > 0 else f"-M{abs(mate)}"
        if cp is None:
            return "?"
        return f"{cp / 100:+.2f}"

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["eval_before"] = self.eval_label(True)
        data["eval_after"] = self.eval_label(False)
        return data


@dataclass
class Moment:
    start_ply: int
    end_ply: int
    peak_ply: int
    move_number: int
    color: str
    score: float
    sans: list[str]
    motifs: list[str]
    sacrifice: str | None
    material_given: float
    eval_before: str
    eval_after: str
    phase: str
    explanation: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class CategoryScore:
    key: str
    label: str
    score: float
    weight: float
    rationale: str
    evidence: list[str] = field(default_factory=list)
    applicable: bool = True

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class GameAnalysis:
    headers: dict[str, str]
    result: str
    total_plies: int
    cbi: float
    verdict: str
    categories: list[CategoryScore]
    moments: list[Moment]
    moves: list[MoveRecord]
    engine_source: str
    engine_depth: int
    engine_path: str | None = None
    summary: str = ""
    score_bar: str = ""

    def category_map(self) -> dict[str, float]:
        return {category.key: category.score for category in self.categories}

    def to_dict(self, include_moves: bool = True) -> dict[str, Any]:
        data: dict[str, Any] = {
            "game": {
                "headers": self.headers,
                "result": self.result,
                "total_plies": self.total_plies,
                "summary": self.summary,
            },
            "cbi": round(self.cbi, 2),
            "verdict": self.verdict,
            "engine": {
                "source": self.engine_source,
                "depth": self.engine_depth,
                "path": self.engine_path,
            },
            "categories": [category.to_dict() for category in self.categories],
            "moments": [moment.to_dict() for moment in self.moments],
        }
        if include_moves:
            data["moves"] = [move.to_dict() for move in self.moves]
        return data
