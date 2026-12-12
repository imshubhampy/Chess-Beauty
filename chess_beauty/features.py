from __future__ import annotations

import math

import chess

from . import tactics
from .engine import MATE_CP, best_score_white
from .heuristics import piece_value
from .models import MoveRecord, PositionEval
from .sacrifices import (
    captured_value,
    classify_sacrifice,
    immediate_evidence,
    sacrifice_score,
    see,
)
from .strategy import phase_of, position_features


def _precision_value(cpl: int | None, is_best: bool) -> float:
    if cpl is None:
        return 50.0
    score = 100.0 * math.exp(-max(0, cpl) / 235.0)
    if is_best:
        score += 3.0
    return max(0.0, min(100.0, score))


def _mover_score(ev: PositionEval, color: chess.Color) -> float:
    score = ev.cp_white
    if ev.mate_white is not None and ev.terminal is None:
        score = ev.mate_white * MATE_CP
    elif ev.mate_white is not None and ev.terminal == "checkmate":
        score = ev.mate_white * MATE_CP
    return score if color == chess.WHITE else -score


def _best_mover_score(ev: PositionEval, color: chess.Color) -> float:
    score = best_score_white(ev)
    return score if color == chess.WHITE else -score


def _sound_sacrifice(cpl: int | None, eval_after_mover: float, after: chess.Board, color: chess.Color) -> bool:
    if cpl is not None and cpl <= 140:
        return True
    if eval_after_mover >= -160:
        return True
    if after.is_checkmate() and after.turn != color:
        return True
    return False


def build_records(
    moves: list[chess.Move],
    positions: list[chess.Board],
    evals: dict[str, PositionEval],
) -> list[MoveRecord]:
    records: list[MoveRecord] = []

    for index, move in enumerate(moves):
        before = positions[index]
        after = positions[index + 1]
        color = before.turn
        phase = phase_of(after)
        before_eval = evals[before.fen()]
        after_eval = evals[after.fen()]
        best_move_uci = before_eval.best_move_uci
        is_best = best_move_uci == move.uci()
        best_mover = _best_mover_score(before_eval, color)
        played_mover = _mover_score(after_eval, color)
        cpl: int | None
        if abs(best_mover) >= MATE_CP or abs(played_mover) >= MATE_CP:
            cpl = 0 if (best_mover > 0 and played_mover > 0) or (best_mover < 0 and played_mover < 0) else 1000
        else:
            cpl = int(round(max(0.0, best_mover - played_mover)))
            cpl = min(cpl, 1000)

        best_move_san = None
        if best_move_uci:
            try:
                best_move_san = before.san(chess.Move.from_uci(best_move_uci))
            except ValueError:
                best_move_san = None

        is_only_move = False
        if len(before_eval.multipv) >= 2:
            first = before_eval.multipv[0].get("cp_white")
            second = before_eval.multipv[1].get("cp_white")
            if first is not None and second is not None:
                gap = abs(float(first) - float(second))
                is_only_move = is_best and gap >= 140.0

        motifs, motif_details = tactics.detect_motifs(before, move, after)
        forcing = tactics.forcing_move(before, move, after)
        tactical = tactics.tactical_value(motifs, motif_details, is_best, cpl)

        features = position_features(before, after, color, phase)
        precision = _precision_value(cpl, is_best)

        evidence = immediate_evidence(before, move, after, color)
        sacrifice: str | None = None
        material_given = 0.0
        sac_sound = False
        if evidence is not None:
            sac_sound = _sound_sacrifice(cpl, played_mover, after, color)
            initiative = after.is_check() or bool(motifs) or float(features["attacking"] or 0.0) >= 60.0
            if not sac_sound and not initiative:
                evidence = None
        if evidence is not None:
            material_given = float(evidence["material_given"])
            eaten = captured_value(before, move)
            sacrifice = classify_sacrifice(before, move, after, material_given, motifs, eaten)

        sacrificing = 0.0
        if sacrifice is not None:
            sacrificing = sacrifice_score(
                sacrifice,
                material_given,
                sac_sound,
                is_best,
                after.is_checkmate(),
                float(features["attacking"] or 0.0),
            )

        attacking = float(features["attacking"] or 0.0)
        if "check" in motifs:
            attacking += 4.0
        if "checkmate" in motifs:
            attacking += 14.0
        if "greek_gift" in motifs:
            attacking += 8.0
        if sacrifice is not None and attacking >= 45:
            attacking += 6.0
        attacking = max(0.0, min(100.0, attacking))

        creative = 0.0
        if sacrifice is not None:
            creative += 14.0 if sac_sound else 8.0
        if "underpromotion" in motifs:
            creative += 22.0
        if "en_passant" in motifs:
            creative += 8.0
        # A move matching the engine's top line is evidence of precision, not
        # originality. Keep creativity tied to distinctive ideas and motifs.
        if not is_best and cpl is not None and cpl <= 30 and motifs:
            creative += 8.0
        if sacrifice is not None and not before.is_capture(move):
            creative += 10.0
        if "checkmate" in motifs:
            creative += 6.0
        moved_piece = before.piece_at(move.from_square)
        if (
            moved_piece is not None
            and moved_piece.piece_type == chess.KING
            and not before.is_castling(move)
            and before.fullmove_number < 15
        ):
            creative += 4.0
        creative = max(0.0, min(100.0, creative))

        endgame_value = None
        if features["endgame"] is not None:
            endgame_value = float(features["endgame"]) * 0.8 + precision * 0.2

        record = MoveRecord(
            ply=index + 1,
            move_number=before.fullmove_number,
            color="white" if color == chess.WHITE else "black",
            san=before.san(move),
            uci=move.uci(),
            fen_before=before.fen(),
            fen_after=after.fen(),
            phase=phase,
            eval_before_cp=before_eval.cp_white,
            eval_after_cp=after_eval.cp_white,
            mate_before=before_eval.mate_white,
            mate_after=after_eval.mate_white,
            cpl=cpl,
            best_move_uci=best_move_uci,
            best_move_san=best_move_san,
            is_best_move=is_best,
            is_only_move=is_only_move,
            motifs=motifs,
            sacrifice=sacrifice,
            material_given=material_given,
            forcing=forcing,
            tactical=tactical,
            sacrificial=sacrificing,
            creative=creative,
            strategic=float(features["strategic"] or 0.0),
            harmony=float(features["harmony"] or 0.0),
            attacking=attacking,
            endgame=endgame_value,
            precision=precision,
            details={
                **motif_details,
                "sacrifice_details": evidence,
                "sound": sac_sound,
                "best_eval": round(best_mover, 1),
                "played_eval": round(played_mover, 1),
            },
        )
        records.append(record)

    _apply_window_sacrifices(records, positions)
    _apply_windmill(records)
    _apply_combinations(records)
    for record in records:
        record.beauty = _beauty_value(record)
    return records


def _matching_capture(before: chess.Board, after: chess.Board, destination: int) -> chess.Move | None:
    target_fen = after.fen()
    for move in before.legal_moves:
        if move.to_square != destination or not before.is_capture(move):
            continue
        probe = before.copy(stack=False)
        probe.push(move)
        if probe.fen() == target_fen:
            return move
    return None


def _apply_window_sacrifices(records: list[MoveRecord], positions: list[chess.Board]) -> None:
    for index, record in enumerate(records):
        if record.sacrifice is not None:
            continue
        before = positions[index]
        mover = before.turn
        move = chess.Move.from_uci(record.uci)
        moved_piece = before.piece_at(move.from_square)
        if moved_piece is None:
            continue
        eaten = captured_value(before, move)
        moved_value = piece_value(moved_piece)
        if moved_value - eaten < 1.5:
            continue
        destination = move.to_square
        after = positions[index + 1]
        occupant = after.piece_at(destination)
        if occupant is None or occupant.color != mover:
            continue
        for lookahead in range(index + 2, min(len(positions), index + 18), 2):
            previous = positions[lookahead - 1]
            current = positions[lookahead]
            if previous.piece_at(destination) != moved_piece:
                break
            if current.piece_at(destination) == moved_piece:
                continue
            capture = _matching_capture(previous, current, destination)
            if capture is None:
                break
            gain = see(previous, capture)
            deficit = max(0.0, gain - eaten)
            if gain < 1.5 or deficit < 1.5:
                break
            sound = _sound_sacrifice(record.cpl, float(record.details.get("played_eval", 0.0)), after, mover)
            if not sound and not (after.is_check() or record.motifs or record.attacking >= 60.0):
                break
            kind = classify_sacrifice(before, move, after, deficit, record.motifs, eaten)
            record.sacrifice = kind
            record.material_given = round(deficit, 2)
            record.details["sound"] = sound
            record.details["sacrifice_details"] = {
                "material_given": round(deficit, 2),
                "delayed": True,
                "captured_on_ply": lookahead,
            }
            record.sacrificial = sacrifice_score(
                kind,
                deficit,
                sound,
                record.is_best_move,
                after.is_checkmate(),
                record.attacking,
            )
            if kind not in {"pawn sacrifice", "positional sacrifice"}:
                record.creative = min(100.0, record.creative + (10.0 if sound else 5.0))
            break


def _apply_windmill(records: list[MoveRecord]) -> None:
    for index, record in enumerate(records):
        if "discovered_check" not in record.motifs:
            continue
        color = record.color
        discovered = 0
        for probe in records[index:min(index + 8, len(records))]:
            if probe.color == color and "discovered_check" in probe.motifs:
                discovered += 1
        if discovered >= 3:
            record.motifs.append("windmill")
            record.tactical = max(record.tactical, 82.0)
            record.beauty = max(record.beauty, 78.0)


def _apply_combinations(records: list[MoveRecord]) -> None:
    index = 0
    while index < len(records):
        record = records[index]
        if not record.forcing:
            index += 1
            continue
        group = [record]
        probe = index + 1
        while probe < len(records) and records[probe].ply - record.ply < 10:
            if records[probe].color == record.color and records[probe].forcing:
                group.append(records[probe])
            probe += 1
        checks = sum(1 for item in group if "check" in item.motifs)
        sacrifices = sum(1 for item in group if item.sacrifice)
        last = group[-1]
        eval_mover = float(last.details.get("played_eval", 0.0))
        mate = "checkmate" in last.motifs
        if len(group) >= 3 and checks >= 2 and (eval_mover >= 120.0 or mate):
            combined = min(92.0, 38.0 + checks * 5.0 + len(group) * 3.0 + sacrifices * 4.0)
            creative = min(100.0, 18.0 + checks * 4.5 + sacrifices * 6.0)
            for item in group:
                if "combination" not in item.motifs:
                    item.motifs.append("combination")
                if checks >= 4 and "king_hunt" not in item.motifs:
                    item.motifs.append("king_hunt")
                item.tactical = max(item.tactical, combined)
                item.creative = max(item.creative, creative)
            index = probe
        else:
            index += 1


def _beauty_value(record: MoveRecord) -> float:
    base = (
        record.tactical * 0.28
        + record.sacrificial * 0.37
        + record.attacking * 0.14
        + record.creative * 0.10
        + record.strategic * 0.06
        + record.harmony * 0.02
        + record.precision * 0.03
    )
    positional = 0.55 * record.strategic + 0.35 * record.harmony + 0.10 * record.precision
    quiet = 0.0
    if record.tactical < 15.0 and record.sacrificial < 8.0 and record.strategic >= 68.0 and record.harmony >= 62.0:
        quiet = positional
        if record.is_best_move and record.cpl is not None and record.cpl <= 20:
            quiet += 3.0
    peak = max(record.tactical, record.sacrificial, record.attacking * 0.90, quiet) * 0.72
    value = max(base, peak)
    if "checkmate" in record.motifs:
        value += 10.0
    if "windmill" in record.motifs:
        value += 10.0
    if record.is_only_move and (record.sacrifice or record.tactical >= 30):
        value += 5.0
    if record.sacrifice and not record.details.get("sound", False):
        value *= 0.82
    return max(0.0, min(100.0, value))
