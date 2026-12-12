# Chess Beauty Index (CBI)

The Chess Beauty Index measures how **beautiful** a chess game is, not merely how
strong it is. Traditional engines answer "who is winning?"; CBI answers questions
such as:

- Was there a brilliant tactical idea?
- Was material sacrificed for a purpose?
- Was the play original, deep, harmonious or precise?
- Which moments deserve to be remembered, and why?

CBI analyzes an entire PGN game, scores eight artistic dimensions, identifies the
most beautiful sequences, and produces a human-readable explanation alongside a
final score from 0 to 100.

## Highlights

- Full PGN parsing with multi-game selection.
- Stockfish-powered analysis with automatic engine discovery.
- Pure-Python heuristic fallback when Stockfish is unavailable.
- Tactical motif detection: checks, mates, forks, pins, skewers, discovered
  attacks, Greek gifts, windmills and more.
- Immediate and delayed sacrifice detection using a static-exchange evaluation.
- Strategic, positional, attacking and endgame heuristics.
- Beautiful-moment clustering with natural-language explanations.
- Console, JSON and Markdown reports.
- No chess-strength-only scoring: precision is deliberately weighted lightly.

## Installation

Requires Python 3.10 or newer.

```powershell
python -m pip install -e .
```

For development and tests:

```powershell
python -m pip install -e . pytest
```

## Stockfish

Stockfish is optional but strongly recommended. CBI looks for it in this order:

1. The path passed with `--engine PATH`.
2. The `CBI_STOCKFISH` environment variable.
3. The `STOCKFISH_PATH` environment variable.
4. A `stockfish/` directory in the project or current directory.
5. A Stockfish executable on `PATH`.
6. Common Windows install locations.

For example, on Windows:

```powershell
$env:CBI_STOCKFISH = "C:\tools\stockfish\stockfish.exe"
```

If no engine is found, CBI automatically uses its built-in Python evaluator. The
fallback is useful for portable or offline use, but Stockfish gives substantially
better tactical and positional judgments.

## Quick Start

Analyze a game and print the console report:

```powershell
python -m chess_beauty analyze examples/opera.pgn
```

Use the installed `cbi` command instead:

```powershell
cbi analyze examples/opera.pgn
```

Write JSON and Markdown reports:

```powershell
python -m chess_beauty analyze examples/opera.pgn `
  --depth 12 `
  --json examples/opera.json `
  --markdown examples/opera.md `
  --include-moves
```

Analyze a different game in a multi-game PGN:

```powershell
cbi analyze collection.pgn --game-index 3
```

Read a game from standard input:

```powershell
Get-Content game.pgn | cbi analyze -
```

Force the heuristic fallback:

```powershell
cbi analyze game.pgn --engine none
```

### CLI options

| Option | Description |
|---|---|
| `pgn` | PGN path, or `-` for standard input. |
| `--game-index N` | Zero-based index of the game to analyze (default `0`). |
| `--engine auto\|none\|PATH` | Engine selection (default `auto`). |
| `--depth N` | Stockfish search depth (default `12`). |
| `--multipv N` | Stockfish MultiPV lines (default `3`). |
| `--threads N` | Stockfish threads (default `2`). |
| `--hash MB` | Stockfish hash size (default `256`). |
| `--top N` | Number of beautiful moments to report (default `5`). |
| `--json PATH` | Write the full JSON analysis. |
| `--markdown PATH` | Write a Markdown report. |
| `--include-moves` | Add the per-move table to the Markdown report. |
| `--no-moves` | Omit per-move records from JSON. |
| `--quiet` | Hide the progress indicator. |
| `--no-console` | Suppress the console report. |

## Sample Output

```text
CBI  85.7  █████████████████░░░  Masterpiece

Dimension                    Score  Weight
Tactical brilliance           83.7     14%
Sacrificial beauty            98.8     12%
Creativity and originality    50.2     12%
Strategic depth               64.6     18%
Piece harmony                 58.6     16%
Precision                     76.9      5%
Attacking artistry            60.0     12%
Endgame mastery               51.3     11%

1. Bxd7+ Nxd7 Qb8+ Nxb8 Rd8#  (score 100)
   The sequence runs Bxd7+ Nxd7 Qb8+ Nxb8 Rd8#. Rd8# is a sound exchange
   sacrifice: white invests material to force a mating finish.
```

The exact scores depend on engine depth and the selected Stockfish version.

## The Scorecard

CBI combines eight dimensions:

| Dimension | Weight | What it rewards |
|---|---:|---|
| Tactical brilliance | 14% | Mating attacks, forced combinations, forks, pins, skewers, discovered attacks and other calculated ideas. |
| Sacrificial beauty | 12% | Sound material investment, especially queen, exchange, piece and Greek-gift sacrifices. |
| Creativity and originality | 12% | Non-obvious resources, uncommon motifs and unusual ideas; engine accuracy alone does not count as originality. |
| Strategic depth | 18% | Pawn structure, space, outposts, imbalances, tension and long-term plans. |
| Piece harmony | 16% | Coordination, mutual defense, mobility, rook connection and active pieces. |
| Precision | 5% | Engine agreement and low centipawn loss. Weighted lightly on purpose. |
| Attacking artistry | 12% | Sustained king pressure, checks, mating threats and forcing play. |
| Endgame mastery | 11% | King activity, passed pawns, technique and conversion. |

The final score is:

```text
CBI = clamp((0.62 × weighted_dimensions + 0.38 × peak_moment + bonuses) × substance_factor)
```

The peak term ensures that one unforgettable combination can lift an otherwise
ordinary game. Bonuses reward multiple strong moments and repeated sacrifices.
The substance factor tempers extremely short games so that a trivial four-ply
mate is not mistaken for a masterpiece.

Creativity and piece-harmony scores require evidence in the analyzed moves;
they do not receive fixed baseline points. This keeps accurate but routine play
from gaining an aesthetic bonus simply for matching the engine or completing
ordinary development.

### Verdicts

| CBI | Verdict |
|---:|---|
| 84–100 | Masterpiece |
| 74–83.9 | Beautiful |
| 64–73.9 | Notable |
| 52–63.9 | Pleasant |
| 38–51.9 | Uneven |
| 0–37.9 | Bland |

## Python API

```python
from chess_beauty import analyze_game, read_games, select_game

games = read_games("examples/opera.pgn")
analysis = analyze_game(select_game(games, 0), engine_mode="auto", depth=12)

print(analysis.cbi, analysis.verdict)
for category in analysis.categories:
    print(f"{category.label}: {category.score:.1f}")

for moment in analysis.moments:
    print(moment.sans, moment.score)
    print(moment.explanation)

data = analysis.to_dict(include_moves=True)
```

A `GameAnalysis` contains:

- `headers`, `result` and `total_plies`
- `cbi` and `verdict`
- `categories`: eight `CategoryScore` objects with rationales and evidence
- `moments`: ranked `Moment` objects with move sequences and explanations
- `moves`: per-move `MoveRecord` objects including evaluations, motifs,
  sacrifices and beauty scores
- `engine_source`, `engine_depth` and `engine_path`
- `summary` and `score_bar`

## How It Works

1. **Parse** the PGN and validate every move.
2. **Evaluate** every position with Stockfish or the heuristic fallback.
3. **Extract** tactical motifs, sacrifice evidence, strategic features, piece
   harmony, attacking pressure and endgame quality.
4. **Detect combinations** as forcing sequences of checks and tactical ideas.
5. **Score** each dimension from aggregated move features.
6. **Cluster** the strongest moves into beautiful moments.
7. **Combine** dimension scores, peak moments, bonuses and the short-game
   substance factor.
8. **Explain** the result in natural language.

## Project Layout

```text
chess_beauty/
  analysis.py      end-to-end pipeline
  cli.py           command-line interface and reports
  engine.py        Stockfish discovery and heuristic fallback
  features.py      per-move feature extraction and sacrifice windows
  heuristics.py    material, piece-square and static evaluation
  moments.py       beautiful-moment clustering
  explain.py       natural-language explanations
  models.py        dataclasses for analyses, moves, moments and categories
  pgn.py           PGN reading and validation
  sacrifices.py    SEE, sacrifice evidence and classification
  scoring.py       category aggregation and final CBI
  strategy.py      strategic, harmony, attacking and endgame features
  tactics.py       tactical motif detection
examples/          sample PGN games
tests/             pytest suite
```

## Testing

```powershell
pytest
```

The suite covers PGN parsing, sacrifice detection, scoring thresholds, the
heuristic fallback, CLI JSON output and, when Stockfish is available, an
end-to-end analysis.

## Limitations

- Beauty is partly subjective; CBI is a structured heuristic, not an objective
  truth.
- Stockfish depth affects tactical judgments. Higher depths generally produce
  more reliable sacrifice and precision scores.
- The heuristic fallback is intentionally simple and should not be treated as a
  substitute for a real engine.
- Very short games are deliberately tempered to avoid rewarding trivial mates.
- Opening theory is not modeled explicitly, so deeply prepared games may score
  differently from over-the-board improvisations.

## Example Games

The `examples/` directory includes:

- `opera.pgn` — Morphy's Opera Game
- `immortal.pgn` — Anderssen's Immortal Game
- `game_of_the_century.pgn` — Fischer vs. Byrne, 1956
- `fools_mate.pgn` — a deliberately trivial mate used for calibration
- `quiet_draw_engine.pgn` — a low-tactics engine draw

Generate reports for any of them with:

```powershell
cbi analyze examples/immortal.pgn --json reports/immortal.json --markdown reports/immortal.md
```
