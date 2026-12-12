from __future__ import annotations

from .explain import explain_move
from .models import Moment, MoveRecord


def select_moments(records: list[MoveRecord], top_n: int = 5) -> list[Moment]:
    high = [record for record in records if record.beauty >= 35.0]
    if not high:
        return []

    clusters: list[list[MoveRecord]] = []
    current: list[MoveRecord] = []
    for record in records:
        if record.beauty >= 35.0:
            if current and record.ply - current[-1].ply > 3:
                clusters.append(current)
                current = []
            current.append(record)
        elif current and record.ply - current[-1].ply > 3:
            clusters.append(current)
            current = []
    if current:
        clusters.append(current)

    moments: list[Moment] = []
    for cluster in clusters:
        peak = max(cluster, key=lambda item: item.beauty)
        high_values = [item.beauty for item in cluster]
        average = sum(high_values) / len(high_values)
        score = max(peak.beauty, peak.beauty * 0.78 + average * 0.22)
        start = cluster[0].ply
        end = cluster[-1].ply
        sequence = [item for item in records if start <= item.ply <= end]
        if score >= 60.0 and len(sequence) >= 4:
            score += min(8.0, len(sequence) * 0.5)
        if score >= 60.0 and len(sequence) >= 8:
            score += 4.0
        if any("combination" in item.motifs for item in sequence):
            score += 3.0
        score = max(0.0, min(100.0, score))
        motifs: list[str] = []
        sacrifice = peak.sacrifice
        material = peak.material_given
        for item in sequence:
            for motif in item.motifs:
                if motif not in motifs:
                    motifs.append(motif)
            if item.sacrifice and sacrifice is None:
                sacrifice = item.sacrifice
                material = item.material_given
        explanation = explain_move(peak)
        if len(sequence) > 1:
            explanation = (
                f"The sequence runs {' '.join(item.san for item in sequence)}. "
                f"{explanation}"
            )
        moments.append(
            Moment(
                start_ply=start,
                end_ply=end,
                peak_ply=peak.ply,
                move_number=peak.move_number,
                color=peak.color,
                score=max(0.0, min(100.0, score)),
                sans=[item.san for item in sequence],
                motifs=motifs,
                sacrifice=sacrifice,
                material_given=material,
                eval_before=peak.eval_label(True),
                eval_after=peak.eval_label(False),
                phase=peak.phase,
                explanation=explanation,
            )
        )

    moments.sort(key=lambda item: item.score, reverse=True)
    selected: list[Moment] = []
    for moment in moments:
        if len(selected) >= top_n:
            break
        selected.append(moment)
    return selected
