from __future__ import annotations

from .models import CategoryScore, Moment, MoveRecord

WEIGHTS = {
    "tactical_brilliance": 0.14,
    "sacrificial_beauty": 0.12,
    "creativity": 0.12,
    "strategic_depth": 0.18,
    "piece_harmony": 0.16,
    "precision": 0.05,
    "attacking_artistry": 0.12,
    "endgame_mastery": 0.11,
}

LABELS = {
    "tactical_brilliance": "Tactical brilliance",
    "sacrificial_beauty": "Sacrificial beauty",
    "creativity": "Creativity and originality",
    "strategic_depth": "Strategic depth",
    "piece_harmony": "Piece harmony",
    "precision": "Precision",
    "attacking_artistry": "Attacking artistry",
    "endgame_mastery": "Endgame mastery",
}


def _clamp(value: float) -> float:
    return max(0.0, min(100.0, value))


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _peak(values: list[float]) -> float:
    return max(values) if values else 0.0


def _move_label(record: MoveRecord) -> str:
    suffix = "." if record.color == "white" else "..."
    return f"{record.move_number}{suffix}{record.san}"


def _evidence(records: list[MoveRecord], key: str, count: int = 3) -> list[str]:
    ranked = sorted(records, key=lambda record: float(getattr(record, key) or 0.0), reverse=True)
    output = []
    for record in ranked[:count]:
        value = float(getattr(record, key) or 0.0)
        if value <= 0:
            continue
        output.append(f"{_move_label(record)} ({value:.0f})")
    return output


def _motif_diversity(records: list[MoveRecord]) -> list[str]:
    motifs: list[str] = []
    for record in records:
        for motif in record.motifs:
            if motif not in motifs:
                motifs.append(motif)
    return motifs


def _tactical_category(records: list[MoveRecord]) -> CategoryScore:
    values = [record.tactical for record in records]
    events = [value for value in values if value >= 12.0]
    diversity = _motif_diversity(records)
    if not events:
        score = _clamp(4.0 + _mean(values) * 0.4)
        rationale = "No sustained tactical motifs were found; the game's beauty lies elsewhere."
    else:
        # Reward a few distinct, high-quality combinations rather than raw
        # motif frequency (which grows automatically with game length).
        strongest = sorted(events, reverse=True)[:3]
        event_quality = _mean(strongest)
        density = min(100.0, len(strongest) * 12.0 + len(diversity) * 5.0)
        score = _clamp(0.40 * event_quality + 0.40 * _peak(events) + 0.20 * density)
        rationale = (
            f"{len(events)} tactical moments with {len(diversity)} motif types; "
            f"the strongest tactical burst scores {_peak(events):.0f}/100."
        )
    return CategoryScore(
        key="tactical_brilliance",
        label=LABELS["tactical_brilliance"],
        score=score,
        weight=WEIGHTS["tactical_brilliance"],
        rationale=rationale,
        evidence=_evidence(records, "tactical"),
    )


def _sacrifice_category(records: list[MoveRecord]) -> CategoryScore:
    sacrifices = [record for record in records if record.sacrifice]
    if not sacrifices:
        return CategoryScore(
            key="sacrificial_beauty",
            label=LABELS["sacrificial_beauty"],
            score=0.0,
            weight=WEIGHTS["sacrificial_beauty"],
            rationale="The game contains no clear material sacrifice.",
        )
    values = [record.sacrificial for record in sacrifices]
    material = sum(record.material_given for record in sacrifices)
    density = min(100.0, len(sacrifices) * 20.0 + material * 2.5)
    score = _clamp(0.25 * _mean(values) + 0.50 * _peak(values) + 0.25 * density)
    kinds: list[str] = []
    for record in sacrifices:
        if record.sacrifice and record.sacrifice not in kinds:
            kinds.append(record.sacrifice)
    rationale = (
        f"{len(sacrifices)} sacrifice{'s' if len(sacrifices) != 1 else ''} "
        f"({', '.join(kinds)}); {material:.1f} points of material are invested overall."
    )
    return CategoryScore(
        key="sacrificial_beauty",
        label=LABELS["sacrificial_beauty"],
        score=score,
        weight=WEIGHTS["sacrificial_beauty"],
        rationale=rationale,
        evidence=_evidence(sacrifices, "sacrificial"),
    )


def _creativity_category(records: list[MoveRecord]) -> CategoryScore:
    values = [record.creative for record in records]
    events = [value for value in values if value >= 8.0]
    # Common tactical motifs are evidence of tactics, not originality by
    # themselves. Give novelty credit to rarer ideas and unusual promotions.
    rare_motifs = {
        "underpromotion", "en_passant", "windmill", "zwischenzug",
        "queen_trap", "quiet_brilliancy", "king_hunt",
    }
    diversity = {motif for record in records for motif in record.motifs if motif in rare_motifs}
    sacrifice_kinds = {record.sacrifice for record in records if record.sacrifice}
    sound_unusual_ideas = sum(
        1 for record in records
        if record.creative >= 18.0 and record.is_best_move and record.cpl is not None and record.cpl <= 30
    )
    novelty = min(100.0, len(diversity) * 8.0 + len(sacrifice_kinds) * 9.0 + min(20.0, sound_unusual_ideas * 4.0))
    score = _clamp(0.30 * _mean(events) + 0.35 * _peak(values) + 0.35 * novelty)
    rationale = (
        f"{len(events)} creative moments, {len(diversity)} uncommon motifs and "
        f"{len(sacrifice_kinds)} sacrifice types contribute to the originality score; "
        "engine accuracy alone does not count as originality."
    )
    return CategoryScore(
        key="creativity",
        label=LABELS["creativity"],
        score=score,
        weight=WEIGHTS["creativity"],
        rationale=rationale,
        evidence=_evidence(records, "creative"),
    )


def _strategic_category(records: list[MoveRecord]) -> CategoryScore:
    values = [record.strategic for record in records]
    phases = {record.phase for record in records}
    score = _clamp(
        0.65 * _mean(values)
        + 0.25 * _peak(values)
        + 0.10 * min(100.0, len(phases) * 28.0)
    )
    rationale = (
        "The game is assessed for pawn structure, space, outposts, imbalances and "
        f"long-term tension across {len(phases)} phase{'s' if len(phases) != 1 else ''}."
    )
    return CategoryScore(
        key="strategic_depth",
        label=LABELS["strategic_depth"],
        score=score,
        weight=WEIGHTS["strategic_depth"],
        rationale=rationale,
        evidence=_evidence(records, "strategic"),
    )


def _harmony_category(records: list[MoveRecord]) -> CategoryScore:
    values = [record.harmony for record in records]
    score = _clamp(0.70 * _mean(values) + 0.30 * _peak(values))
    rationale = (
        "Piece coordination is measured through mutual defense, mobility, rook "
        "connection, bishop-pair play and the avoidance of trapped pieces."
    )
    return CategoryScore(
        key="piece_harmony",
        label=LABELS["piece_harmony"],
        score=score,
        weight=WEIGHTS["piece_harmony"],
        rationale=rationale,
        evidence=_evidence(records, "harmony"),
    )


def _precision_category(records: list[MoveRecord]) -> CategoryScore:
    values = [record.precision for record in records]
    best = sum(1 for record in records if record.is_best_move)
    best_rate = best / len(records) if records else 0.0
    score = _clamp(0.70 * _mean(values) + 0.30 * best_rate * 100.0)
    rationale = (
        f"{best} of {len(records)} moves match Stockfish's top choice. Precision is "
        "weighted lightly because sound play alone does not make a game beautiful."
    )
    return CategoryScore(
        key="precision",
        label=LABELS["precision"],
        score=score,
        weight=WEIGHTS["precision"],
        rationale=rationale,
        evidence=_evidence(records, "precision"),
    )


def _attacking_category(records: list[MoveRecord]) -> CategoryScore:
    values = [record.attacking for record in records]
    events = [value for value in values if value >= 52.0]
    checks = sum(1 for record in records if "check" in record.motifs)
    mates = sum(1 for record in records if "checkmate" in record.motifs)
    density = min(100.0, len(events) * 5.0 + checks * 2.0 + mates * 18.0)
    score = _clamp(0.25 * _mean(values) + 0.50 * _peak(values) + 0.25 * density)
    rationale = (
        f"{len(events)} sustained attacking positions, {checks} checks and "
        f"{mates} mating finish{'es' if mates != 1 else ''} define the attacking character."
    )
    return CategoryScore(
        key="attacking_artistry",
        label=LABELS["attacking_artistry"],
        score=score,
        weight=WEIGHTS["attacking_artistry"],
        rationale=rationale,
        evidence=_evidence(records, "attacking"),
    )


def _endgame_category(records: list[MoveRecord]) -> CategoryScore:
    endgame_records = [record for record in records if record.endgame is not None]
    if endgame_records:
        values = [float(record.endgame) for record in endgame_records if record.endgame is not None]
        density = min(100.0, len(endgame_records) * 4.0)
        score = _clamp(0.50 * _mean(values) + 0.30 * _peak(values) + 0.20 * density)
        rationale = (
            f"{len(endgame_records)} endgame moves are assessed for king activity, "
            "passed-pawn technique, precision and conversion."
        )
        evidence = _evidence(endgame_records, "endgame")
    else:
        score = 0.0
        rationale = (
            "No endgame was reached, so endgame mastery is not scored for this game."
        )
        evidence = []
    return CategoryScore(
        key="endgame_mastery",
        label=LABELS["endgame_mastery"],
        score=score,
        weight=WEIGHTS["endgame_mastery"],
        rationale=rationale,
        evidence=evidence,
    )


def build_categories(records: list[MoveRecord]) -> list[CategoryScore]:
    return [
        _tactical_category(records),
        _sacrifice_category(records),
        _creativity_category(records),
        _strategic_category(records),
        _harmony_category(records),
        _precision_category(records),
        _attacking_category(records),
        _endgame_category(records),
    ]


def _substance_factor(records: list[MoveRecord]) -> float:
    count = len(records)
    if count >= 24:
        return 1.0
    base = 0.62 if count <= 4 else 0.62 + 0.38 * (count - 4) / 20.0
    if count <= 8:
        return base
    sacrifice_peak = max((record.sacrificial for record in records), default=0.0) / 100.0
    creative_mean = _mean([record.creative for record in records]) / 100.0
    evidence = max(sacrifice_peak, creative_mean)
    return min(1.0, base + (1.0 - base) * 0.45 * evidence)


def final_score(categories: list[CategoryScore], records: list[MoveRecord], moments: list[Moment]) -> tuple[float, str]:
    # Categories that cannot apply (for example, endgame mastery in a game
    # that ended in the opening) should not lower the game's score by default.
    applicable = [
        category for category in categories
        if category.key != "endgame_mastery" or any(record.endgame is not None for record in records)
    ]
    active_weight = sum(category.weight for category in applicable)
    weighted = (
        sum(category.score * category.weight for category in applicable) / active_weight
        if active_weight else 0.0
    )
    best_move = max((record.beauty for record in records), default=0.0)
    best_sequence = max((moment.score for moment in moments), default=0.0)
    peak = max(best_sequence, best_move * 0.90)
    bonus = 0.0
    if len(moments) >= 2 and moments[1].score >= 60.0:
        bonus += 2.0
    if len(moments) >= 3 and moments[2].score >= 56.0:
        bonus += 2.0
    sacrifices = sum(1 for record in records if record.sacrifice)
    if sacrifices >= 2:
        bonus += 2.0
    cbi = _clamp((0.62 * weighted + 0.38 * peak + bonus) * _substance_factor(records))
    return round(cbi, 1), verdict_for(cbi)


def verdict_for(cbi: float) -> str:
    if cbi >= 84.0:
        return "Masterpiece"
    if cbi >= 74.0:
        return "Beautiful"
    if cbi >= 64.0:
        return "Notable"
    if cbi >= 52.0:
        return "Pleasant"
    if cbi >= 38.0:
        return "Uneven"
    return "Bland"
