from __future__ import annotations

from .models import Moment, MoveRecord

MOTIF_TEXT = {
    "check": "gives check",
    "capture": "captures",
    "checkmate": "delivers checkmate",
    "back_rank_mate": "exploits a fatally exposed back rank",
    "smothered_mate": "mates a king smothered by its own pieces",
    "fork": "attacks multiple targets at once",
    "double_attack": "creates a double attack",
    "pin": "pins an enemy piece",
    "absolute_pin": "freezes a piece against the king",
    "skewer": "skewers a valuable piece to expose the piece behind it",
    "discovered_attack": "uncovers a latent attack",
    "discovered_check": "unveils a discovered check",
    "double_check": "gives double check",
    "greek_gift": "plays the classic Greek gift sacrifice",
    "promotion": "promotes a pawn",
    "underpromotion": "uses an underpromotion",
    "en_passant": "uses the en passant rule",
    "hanging_piece": "wins a loose piece",
    "winning_capture": "wins material with a capture",
    "deflection": "deflects a defender",
    "zwischenzug": "inserts a forcing in-between move",
    "windmill": "begins a windmill of discovered checks",
    "queen_trap": "traps the queen",
    "mate_threat": "creates a mating threat",
    "quiet_brilliancy": "finds a quiet but powerful idea",
    "combination": "forms part of a sustained forcing combination",
    "king_hunt": "drives the enemy king across the board",
}

SACRIFICE_PURPOSE = {
    "queen sacrifice": "to tear open the king's position and keep the initiative",
    "exchange sacrifice": "to trade material for lasting positional or attacking dominance",
    "piece sacrifice": "to remove a key defender and open attacking lines",
    "greek gift sacrifice": "to drag the king into a mating net",
    "clearance sacrifice": "to clear a line or square for the decisive attack",
    "pawn sacrifice": "to gain time and open lines",
    "underpromotion sacrifice": "to create an unexpected tactical effect",
    "positional sacrifice": "to obtain lasting positional compensation",
}


def _material_text(points: float) -> str:
    if points >= 8:
        return "a queen's worth of material"
    if points >= 4.5:
        return "a rook's worth of material"
    if points >= 2.5:
        return "a piece"
    if points >= 1.5:
        return "a pawn's worth of material"
    return "material"


def explain_move(record: MoveRecord) -> str:
    parts: list[str] = []
    if record.sacrifice:
        purpose = SACRIFICE_PURPOSE.get(record.sacrifice, "to gain compensation")
        sound = "sound" if record.details.get("sound") else "speculative"
        parts.append(
            f"{record.san} is a {sound} {record.sacrifice}: {record.color} invests "
            f"{_material_text(record.material_given)} {purpose}."
        )
    else:
        parts.append(f"{record.san}")

    motif_parts = []
    for motif in record.motifs:
        if motif in {"check", "capture", "promotion"} and record.sacrifice:
            continue
        text = MOTIF_TEXT.get(motif)
        if text and text not in motif_parts:
            motif_parts.append(text)
    if motif_parts:
        if len(motif_parts) == 1:
            parts.append(f"It {motif_parts[0]}.")
        else:
            parts.append(f"It {', '.join(motif_parts[:-1])} and {motif_parts[-1]}.")

    if record.attacking >= 58 and not record.sacrifice:
        parts.append("The move keeps the enemy king under heavy pressure.")
    elif record.strategic >= 70 and record.tactical < 20:
        parts.append("Its beauty is positional: it improves coordination and long-term control.")
    elif record.harmony >= 72 and not record.motifs:
        parts.append("The move harmonizes the pieces and improves their cooperation.")

    if record.is_best_move:
        parts.append("Stockfish confirms that the idea is objectively sound.")
    elif record.cpl is not None and record.cpl <= 20:
        parts.append("The engine rates it almost as strongly as its top choice, so the artistry is backed by precision.")
    elif record.cpl is not None and record.cpl > 120 and record.sacrifice:
        parts.append("Objectively the investment is risky, but it gives the game its dramatic character.")

    return " ".join(parts)


def explain_moment(moment: Moment) -> str:
    if len(moment.sans) > 1:
        return (
            f"The sequence {' '.join(moment.sans)} builds the game's aesthetic peak. "
            f"{moment.explanation}"
        )
    return moment.explanation


def build_summary(cbi: float, verdict: str, categories: list, moments: list[Moment], record_count: int) -> str:
    ranked = sorted(categories, key=lambda item: item.score, reverse=True)
    top = ranked[0]
    second = ranked[1] if len(ranked) > 1 else None
    pieces = [f"The game earns a Chess Beauty Index of {cbi:.1f} ({verdict})."]
    pieces.append(f"Its strongest artistic dimension is {top.label.lower()} ({top.score:.0f}/100).")
    if second is not None and second.score >= 55:
        pieces.append(f"{second.label} adds another layer, scoring {second.score:.0f}/100.")
    if moments:
        best = max(moments, key=lambda item: item.score)
        pieces.append(
            f"The clearest highlight is {best.move_number}{'.' if best.color == 'white' else '...'} "
            f"{' '.join(best.sans)} on move {best.move_number}."
        )
    if record_count < 24:
        pieces.append("The short length limits how much long-term artistry can accumulate.")
    return " ".join(pieces)
