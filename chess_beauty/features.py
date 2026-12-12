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


def _winprob_from_cp(cp_mover: float) -> float:
    """Logistic win probability (Lichess-style scale) for a centipawn eval
    from the mover's perspective."""
    cp = max(-1500.0, min(1500.0, float(cp_mover)))
    return 1.0 / (1.0 + math.exp(-cp / 271.0))


def _winprob_from_mate(mate_mover: int | None) -> float | None:
    """Win probability for a mate-in-N score, decayed by distance so that
    mate-in-1 and mate-in-5 are close but not identical (the old binary
    CPL treated them as equal, and a mate for the wrong side as a full
    1000cp loss)."""
    if mate_mover is None:
        return None
    if mate_mover > 0:
        return max(0.90, 0.995 - 0.0015 * (mate_mover - 1))
    if mate_mover < 0:
        return min(0.10, 0.005 + 0.0015 * (-mate_mover - 1))
    return 0.005


def _mover_winprob(cp_white: float | None, mate_white: int | None, color: chess.Color) -> float:
    mate_mover = None
    if mate_white is not None:
        mate_mover = mate_white if color == chess.WHITE else -mate_white
    from_mate = _winprob_from_mate(mate_mover)
    if from_mate is not None:
        return from_mate
    cp_mover = float(cp_white or 0.0)
    if color == chess.BLACK:
        cp_mover = -cp_mover
    return _winprob_from_cp(cp_mover)


def _entry_winprob(entry: dict, color: chess.Color) -> float:
    return _mover_winprob(entry.get("cp_white"), entry.get("mate_white"), color)  # type: ignore[arg-type]


def _sound_sacrifice(
    winprob_loss_pp: float | None,
    eval_after_mover: float,
    after: chess.Board,
    color: chess.Color,
) -> bool:
    """A sacrifice is sound when the move itself loses little win
    probability, or when the resulting position still rates at least equal
    for the mover despite a larger loss (compensation the loss metric may
    undervalue), or when it mates. The previous test (cpl <= 140 OR
    eval >= -160) passed almost any move to a non-losing static eval --
    including hanging a queen on a square the opponent simply declined
    to capture -- which produced phantom sacrifices in quiet games."""
    if after.is_checkmate() and after.turn != color:
        return True
    if winprob_loss_pp is not None and winprob_loss_pp <= 12.0:
        return True
    if eval_after_mover >= 0.0 and winprob_loss_pp is not None and winprob_loss_pp <= 35.0:
        return True
    return False


def build_records(
    moves: list[chess.Move],
    positions: list[chess.Board],
    evals: dict[str, PositionEval],
) -> list[MoveRecord]:
    records: list[MoveRecord] = []
    previous_winprob_loss_pp = 0.0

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
        # Win-probability loss replaces raw centipawn loss: raw cp saturates
        # near mates (mate-in-1 and mate-in-5 both scored 0/1000) and
        # exaggerates differences in already-decided positions. `cpl` now
        # stores win-probability loss in centipawn-equivalents
        # (10 x percentage-point loss) so existing thresholds keep working;
        # the raw cp loss and win probabilities are kept in details.
        if before_eval.multipv:
            best_entry = before_eval.multipv[0]
            winprob_best = _entry_winprob(best_entry, color)
        else:
            winprob_best = _mover_winprob(before_eval.cp_white, before_eval.mate_white, color)
        winprob_played = _mover_winprob(after_eval.cp_white, after_eval.mate_white, color)
        winprob_loss_pp = max(0.0, (winprob_best - winprob_played) * 100.0)
        winprob_before_pos = _mover_winprob(before_eval.cp_white, before_eval.mate_white, color)
        cpl = int(round(min(1000.0, winprob_loss_pp * 10.0)))
        cp_loss: int | None = None
        if abs(best_mover) < MATE_CP and abs(played_mover) < MATE_CP:
            cp_loss = int(round(max(0.0, best_mover - played_mover)))

        best_move_san = None
        if best_move_uci:
            try:
                best_move_san = before.san(chess.Move.from_uci(best_move_uci))
            except ValueError:
                best_move_san = None

        # MultiPV win-probability gap between the best and second move:
        # used both for is_only_move and for creativity-by-uniqueness.
        multipv_gap_pp = 0.0
        played_rank: int | None = None
        for rank, entry in enumerate(before_eval.multipv):
            if entry.get("move") == move.uci():
                played_rank = rank
                break
        if len(before_eval.multipv) >= 2:
            multipv_gap_pp = max(
                0.0, (_entry_winprob(before_eval.multipv[0], color) - _entry_winprob(before_eval.multipv[1], color)) * 100.0
            )
        is_only_move = bool(is_best and multipv_gap_pp >= 15.0)
        in_top_moves = played_rank is not None and played_rank < 3

        motifs, motif_details = tactics.detect_motifs(before, move, after)
        forcing = tactics.forcing_move(before, move, after)
        features = position_features(before, after, color, phase)
        if tactics.is_quiet_brilliancy(
            before, move, after,
            forcing=forcing,
            in_top_moves=in_top_moves,
            winprob_loss_pp=winprob_loss_pp,
            strategic_delta=float(features.get("strategic_delta") or 0.0),
        ):
            motifs.append("quiet_brilliancy")
            # MOTIF_WEIGHTS order is canonical; rebuild when needed.
            ordered = [m for m in tactics.MOTIF_WEIGHTS if m in motifs]
            motifs = ordered + [m for m in motifs if m not in ordered]

        # Outcome gate: outcome-gated motifs (fork/pin/skewer/...) count in
        # full only when the capture is SEE-positive, the evaluation
        # improves, the move is engine-confirmed (tiny win-prob loss), or
        # it mates. Wins of a piece the opponent has just blundered are
        # discounted separately.
        move_see = see(before, move) if before.is_capture(move) else 0.0
        outcome_sound = (
            "checkmate" in motifs
            or (before.is_capture(move) and move_see > 0.01)
            or winprob_played >= winprob_before_pos + 0.02
            or winprob_loss_pp <= 2.0
        )
        tactical = tactics.tactical_value(
            motifs, motif_details, is_best, cpl,
            outcome_sound=outcome_sound,
            hanging_discounted=previous_winprob_loss_pp >= 20.0,
        )
        # Drawing a position that was clearly lost is a real saving resource.
        # A stalemate from an equal or winning position is not a bonus.
        stalemate_save = after.is_stalemate() and winprob_before_pos <= 0.25
        if stalemate_save:
            motifs.append("stalemate_save")
            motifs = [m for m in tactics.MOTIF_WEIGHTS if m in motifs]
            tactical = min(100.0, tactical + 24.0)
        precision = _precision_value(cpl, is_best)

        evidence = immediate_evidence(before, move, after, color)
        sacrifice: str | None = None
        material_given = 0.0
        sac_sound = False
        if evidence is not None:
            sac_sound = _sound_sacrifice(winprob_loss_pp, played_mover, after, color)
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
        if "underpromotion" in motifs and (
            is_best or winprob_loss_pp <= 5.0 or after.is_checkmate() or stalemate_save
        ):
            creative += 22.0
        if stalemate_save:
            creative += 18.0
        # A move matching the engine's top line is evidence of precision, not
        # originality. Keep creativity tied to distinctive ideas and motifs.
        if not is_best and cpl is not None and cpl <= 30 and motifs:
            creative += 8.0
        # Rare motifs are originality evidence in their own right.
        if outcome_sound:
            if "quiet_brilliancy" in motifs:
                creative += 16.0
            if "zwischenzug" in motifs:
                creative += 12.0
            if "queen_trap" in motifs:
                creative += 12.0
            if "deflection" in motifs:
                creative += 10.0
            if "mate_threat" in motifs:
                creative += 8.0
        # Uniqueness: a best move far ahead of the second MultiPV line is a
        # move few players would find. With the heuristic fallback the
        # played move's rank in the static ranking is the equivalent signal.
        if is_best and multipv_gap_pp >= 25.0:
            creative += 12.0
        elif is_best and multipv_gap_pp >= 15.0:
            creative += 8.0
        if played_rank in (1, 2) and winprob_loss_pp <= 5.0 and not motifs:
            creative += 6.0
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
            # Conversion-based: position quality plus precision, plus whether
            # the evaluation was actually held (win probability did not drop).
            held = max(0.0, min(100.0, 50.0 + (winprob_played - winprob_before_pos) * 200.0))
            endgame_value = float(features["endgame"]) * 0.5 + precision * 0.3 + held * 0.2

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
                "winprob_best": round(winprob_best, 4),
                "winprob_played": round(winprob_played, 4),
                "winprob_loss_pp": round(winprob_loss_pp, 2),
                "cp_loss": cp_loss,
                "multipv_gap_pp": round(multipv_gap_pp, 2),
                "played_rank": played_rank,
                "see": round(move_see, 2) if before.is_capture(move) else None,
                "outcome_sound": outcome_sound,
            },
        )
        records.append(record)
        previous_winprob_loss_pp = winprob_loss_pp

    _apply_window_sacrifices(records, positions)
    # Compute beauty first, then apply windmill/combination boosts, then
    # recompute. Previously _apply_windmill set record.beauty directly and
    # the single recomputation afterwards overwrote it.
    for record in records:
        record.beauty = _beauty_value(record)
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
        is_pawn_move = moved_piece.piece_type == chess.PAWN and move.promotion is None
        floor = 0.9 if is_pawn_move else 1.5
        if moved_value - eaten < floor:
            continue
        destination = move.to_square
        after = positions[index + 1]
        occupant = after.piece_at(destination)
        if occupant is None or occupant.color != mover:
            continue
        # Delayed sacrifices must be realised promptly: the opponent (the
        # step-2 parity below guarantees opponent replies) captures the
        # offered piece within 7 plies, the piece sits untouched on the
        # square in between, and the capture must be SEE-winning at the
        # moment it happens. The old 17-ply window credited same-square
        # captures many moves later that had nothing to do with the offer.
        for lookahead in range(index + 2, min(len(positions), index + 3), 2):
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
            if gain < floor or deficit < floor:
                break
            sound = _sound_sacrifice(
                record.details.get("winprob_loss_pp"),
                float(record.details.get("played_eval", 0.0)),
                after,
                mover,
            )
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
            coherent = any(
                probe.color == color
                and "discovered_check" in probe.motifs
                and probe.details.get("outcome_sound")
                for probe in records[index:min(index + 8, len(records))]
            )
            if not coherent:
                continue
            if "windmill" not in record.motifs:
                record.motifs.append("windmill")
            record.tactical = max(record.tactical, 82.0)
            # Beauty is recomputed after this pass in build_records (and
            # _beauty_value already adds a windmill bonus); setting it here
            # was previously overwritten by that recomputation.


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
