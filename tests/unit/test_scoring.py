from __future__ import annotations

import pytest

from chess_beauty.models import CategoryScore, MoveRecord
from chess_beauty.scoring import WEIGHTS, final_score, verdict_for


def _categories(score: float) -> list[CategoryScore]:
    return [
        CategoryScore(
            key=key,
            label=key,
            score=score,
            weight=weight,
            rationale="test",
        )
        for key, weight in WEIGHTS.items()
    ]


def _records(count: int, beauty: float = 0.0) -> list[MoveRecord]:
    return [
        MoveRecord(
            ply=index + 1,
            move_number=index // 2 + 1,
            color="white" if index % 2 == 0 else "black",
            san="e4",
            uci="e2e4",
            fen_before="",
            fen_after="",
            phase="opening",
            beauty=beauty,
        )
        for index in range(count)
    ]


def test_weights_sum_to_one():
    assert sum(WEIGHTS.values()) == pytest.approx(1.0)


@pytest.mark.parametrize(
    ("score", "expected"),
    [
        (95.0, "Masterpiece"),
        (84.0, "Masterpiece"),
        (83.9, "Beautiful"),
        (74.0, "Beautiful"),
        (73.9, "Notable"),
        (64.0, "Notable"),
        (63.9, "Pleasant"),
        (52.0, "Pleasant"),
        (51.9, "Uneven"),
        (38.0, "Uneven"),
        (37.9, "Bland"),
        (0.0, "Bland"),
    ],
)
def test_verdict_thresholds(score, expected):
    assert verdict_for(score) == expected


def test_excellent_game_is_a_masterpiece():
    cbi, verdict = final_score(_categories(90.0), _records(30, beauty=90.0), [])
    assert cbi >= 84.0
    assert verdict == "Masterpiece"


def test_empty_game_scores_zero():
    cbi, verdict = final_score(_categories(0.0), _records(30), [])
    assert cbi == 0.0
    assert verdict == "Bland"


def test_very_short_game_is_tempered():
    cbi, verdict = final_score(_categories(80.0), _records(4, beauty=80.0), [])
    assert cbi < 50.0
    assert verdict != "Beautiful"


def test_long_game_is_not_tempered():
    short, _ = final_score(_categories(80.0), _records(4, beauty=80.0), [])
    long, _ = final_score(_categories(80.0), _records(30, beauty=80.0), [])
    assert long > short
