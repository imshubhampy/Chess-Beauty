# CBI algorithm improvement — completed

This records the implementation against the seven bundled example games. The
examples are regression checks, not an independent measure of chess beauty;
the resulting calibration may overfit this small set.

## Phase 0 — Regression baseline

- Added a seven-game harness for exact heuristic category scores, Stockfish
  score tolerances, and ordering checks.
- Added targeted tests for motifs, delayed sacrifices, windmills, moment
  clustering, underpromotion, stalemate saves, and synthetic endgames.
- Fixed the regression test parametrization so the harness collects.

## Phase 1 — Correctness

- Delayed sacrifices now count only when the opponent captures the offered
  piece on the immediately following turn, and the capture must be SEE-positive.
- Pawn sacrifices use a pawn-sized material floor; ordinary developing pawns
  are no longer treated as sacrifices.
- Windmill and combination bonuses are applied before the final beauty
  calculation, so they survive recomputation.
- Strategic and harmony features use mover-relative changes, with cached
  position snapshots and board richness as the game-level context.
- Precision explanations name the evaluator actually used.

## Phase 2 — Soundness and evaluation loss

- Tactical motifs that depend on a result are discounted when the exchange or
  evaluation does not support them. Wins of pieces hung by the previous move
  receive less credit.
- Precision uses a logistic win-probability loss with mate distance decay.
  The legacy `cpl` field stores a scaled win-probability loss; raw centipawn
  loss is retained in move details as `cp_loss`.
- `is_only_move` uses the MultiPV win-probability gap.
- Generic checks, captures, and hanging-piece labels do not inflate the
  distinct-motif density used by tactical brilliance.

## Phase 3 — Motifs and creativity

- Added deflection, zwischenzug, queen trap, mate threat, and quiet brilliancy
  detection. Zwischenzug requires an actual pending recapture of the piece
  from the preceding capture.
- Creativity uses rare motifs, sound underpromotions, strategic quiet moves,
  and best-versus-second-line uniqueness. The heuristic evaluator uses its
  ranked candidate moves when MultiPV engine lines are unavailable.
- Sound underpromotions earn creativity credit. Underpromotions that throw
  away the position do not receive that bonus merely for choosing a non-queen.
- A move that forces stalemate from a clearly lost position is credited as a
  stalemate save; drawing a winning position gets no such bonus.

## Phase 4 — Calibration, moments, endgames, and performance

- Calibrated and locked category baselines for all seven existing games in
  heuristic and Stockfish modes. The heuristic quiet repetition has no
  sacrifice and scores 18.8; the heuristic engine draw's tactical score is
  50.9. Opera, Immortal, and Game of the Century remain above the headerless
  sample, which remains above the engine draw and Fool's Mate.
- Low moves close moment clusters instead of allowing distant highlights to
  merge.
- Endgame mastery combines position quality, precision, and whether the
  mover held their win probability. Synthetic-position tests exercise this
  category.
- Strategic position features are cached. Discovered-attack scans walk slider
  rays instead of testing every slider against every square.
- Stockfish searches one ply deeper in positions with forcing options and two
  plies deeper when in check. `--deterministic` selects one engine thread for
  more repeatable results on the same Stockfish version.
- README scoring and CLI documentation now describe the implemented metrics.

## Latest example scores

Scores are CBI out of 100 at depth 10 with one Stockfish thread. Stockfish
numbers may vary by engine version.

| Example | Heuristic | Stockfish |
|---|---:|---:|
| Fool's Mate | 34.7 | 37.0 |
| Quiet repetition draw | 18.8 | 20.3 |
| Quiet engine draw | 43.3 | 44.3 |
| Headerless sample | 72.2 | 75.4 |
| Opera | 84.0 | 85.4 |
| Immortal | 81.3 | 82.6 |
| Game of the Century | 83.8 | 87.6 |

The weights remain a heuristic design choice and have not been validated by
human ratings. The seven-game regression suite guards against accidental
changes, but it cannot establish general quality or prevent overfitting.
