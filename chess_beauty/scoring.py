from __future__ import annotations

from .models import CategoryScore, Moment, MoveRecord

WEIGHTS = {
    # Beauty is driven primarily by ideas and their realization. Static
    # position quality and engine agreement are supporting evidence only.
    "tactical_brilliance": 0.19,
    "sacrificial_beauty": 0.17,
    "creativity": 0.16,
    "strategic_depth": 0.12,
    "piece_harmony": 0.10,
    "precision": 0.03,
    "attacking_artistry": 0.14,
    "endgame_mastery": 0.09,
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
        distinctive = {
            motif for record in records for motif in record.motifs
            if motif not in {
                "check", "capture", "hanging_piece", "winning_capture",
                "promotion", "underpromotion", "en_passant",
            }
        }
        density = min(100.0, len(strongest) * 8.0 + len(distinctive) * 5.0)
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
            applicable=False,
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
        "underpromotion", "windmill", "zwischenzug",
        "queen_trap", "quiet_brilliancy", "deflection",
        "mate_threat", "stalemate_save",
    }
    diversity = {
        motif
        for record in records
        if record.details.get("outcome_sound") or "stalemate_save" in record.motifs
        for motif in record.motifs
        if motif in rare_motifs
    }
    sacrifice_kinds = {record.sacrifice for record in records if record.sacrifice}
    sound_unusual_ideas = sum(
        1 for record in records
        if record.creative >= 18.0 and record.is_best_move and record.cpl is not None and record.cpl <= 30
    )
    unique_best_moves = sum(
        1 for record in records
        if record.is_best_move and float(record.details.get("multipv_gap_pp", 0.0) or 0.0) >= 25.0
    )
    novelty = min(100.0, len(diversity) * 8.0 + len(sacrifice_kinds) * 9.0 + min(20.0, sound_unusual_ideas * 4.0) + min(15.0, unique_best_moves * 5.0))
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


def _precision_category(records: list[MoveRecord], engine_source: str = "stockfish") -> CategoryScore:
    values = [record.precision for record in records]
    best = sum(1 for record in records if record.is_best_move)
    best_rate = best / len(records) if records else 0.0
    score = _clamp(0.70 * _mean(values) + 0.30 * best_rate * 100.0)
    evaluator = "Stockfish" if engine_source == "stockfish" else "the heuristic evaluator"
    rationale = (
        f"{best} of {len(records)} moves match {evaluator}'s top choice. Precision is "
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
        applicable=bool(endgame_records),
    )


def build_categories(records: list[MoveRecord], engine_source: str = "stockfish") -> list[CategoryScore]:
    return [
        _tactical_category(records),
        _sacrifice_category(records),
        _creativity_category(records),
        _strategic_category(records),
        _harmony_category(records),
        _precision_category(records, engine_source),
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
    # Categories that could not be demonstrated (for example, endgame mastery
    # in a game decided in the opening, or sacrifice in a clean positional
    # game) are removed from the weighted average rather than scored as zero.
    # This lets quiet or textural games be judged on the dimensions they
    # actually express without inflating them through the peak term.
    applicable = [category for category in categories if category.applicable]
    if not applicable:
        applicable = list(categories)
    active_weight = sum(category.weight for category in applicable)
    weighted = (
        sum(category.score * category.weight for category in applicable) / active_weight
        if active_weight else 0.0
    )
    # A quiet game may earn credit through strategic/harmony categories, but
    # a high static feature average alone should not make it a masterpiece.
    # Moments provide evidence of novelty, tactical clarity and follow-through.
    moment_scores = sorted((moment.score for moment in moments), reverse=True)
    move_peak = max((record.beauty for record in records if record.beauty >= 35.0), default=0.0)
    peak = max(moment_scores[0] if moment_scores else 0.0, move_peak)
    distinct_events = sum(1 for value in moment_scores if value >= 48.0)
    # The peak already carries the aesthetic evidence; additional distinct
    # moments add a small, bounded bonus instead of rescaling the peak down.
    # Keep the additional-event bonus observable even when the peak itself is
    # already 100. The whole CBI is clamped at the end of this function.
    event_strength = peak + min(12.0, max(0, distinct_events - 1) * 3.0)
    # Diminishing returns: repeated checks or repeated motif labels do not
    # accumulate linearly, and one brilliant move remains meaningful.
    score = 0.58 * weighted + 0.30 * event_strength + 0.12 * peak
    if len(moment_scores) > 1:
        score += min(4.0, max(0.0, moment_scores[1] - 55.0) * 0.10)
    cbi = _clamp(score * _substance_factor(records))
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
