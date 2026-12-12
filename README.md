# Chess Beauty Index (CBI)

> **How beautiful is a chess game — not just how strong?**
> CBI parses a PGN, evaluates every position, detects tactics and sacrifices,
> clusters the most beautiful moments, and explains them — alongside a final
> beauty score from **0 to 100**.

Traditional engines answer *"who is winning?"*. CBI answers different questions:

- Was there a brilliant tactical idea?
- Was material sacrificed for a purpose?
- Was the play original, deep, harmonious, or precise?
- Which moments deserve to be remembered, and why?

A game can be strong but boring, weak but entertaining, tactically brilliant
but strategically poor, or quiet but positionally beautiful. CBI is built to
keep **strength and beauty separate**: engine precision is deliberately the
lightest-weighted dimension (3%), so flawless routine play does not dominate.

```text
$ cbi analyze examples/opera.pgn --deterministic
Chess Beauty Index  Paul Morphy vs Duke Karl / Count Isouard
85.8/100  Masterpiece  █████████████████░░░

Artistry scorecard
┌───────────────────────────┬───────┬────────┬─────────────┐
│ Dimension                 │ Score │ Weight │             │
├───────────────────────────┼───────┼────────┼─────────────┤
│ Tactical brilliance       │  82.4 │    19% │ ██████████░░│
│ Sacrificial beauty        │  98.8 │    17% │ ████████████│
│ Creativity and originality│  48.7 │    16% │ ██████░░░░░░│
│ Strategic depth           │  55.2 │    12% │ ███████░░░░░│
│ Piece harmony             │  53.4 │    10% │ ██████░░░░░░│
│ Precision                 │  81.4 │     3% │ ██████████░░│
│ Attacking artistry        │  60.0 │    14% │ ███████░░░░░│
│ Endgame mastery           │   n/a │     9% │ not reached │
└───────────────────────────┴───────┴────────┴─────────────┘

Brightest moment 17. Bxd7+ Nxd7 Qb8+ Nxb8 Rd8# (100)
Engine: Stockfish · max depth 14 · 33 plies
```

*Scores vary with Stockfish version and depth. `--deterministic` uses one
thread for more repeatable results on the same version. Without Stockfish the
built-in heuristic fallback scores the same game 84.0 — see
[Stockfish](#stockfish-recommended).*

## Table of Contents

- [Features](#features)
- [Requirements](#requirements)
- [Installation](#installation)
- [Stockfish (recommended)](#stockfish-recommended)
- [Quick start](#quick-start)
- [CLI reference](#cli-reference)
- [Output formats](#output-formats)
- [How scoring works](#how-scoring-works)
- [Python API](#python-api)
- [Project layout](#project-layout)
- [Example games](#example-games)
- [Development](#development)
- [Troubleshooting](#troubleshooting)
- [Limitations](#limitations)
- [Background and references](#background-and-references)

## Features

- **Full PGN parsing** — multi-game files, game selection by index, stdin (`-`),
  illegal-move validation. Only the mainline is analysed; variations are ignored.
- **Stockfish analysis** with automatic engine discovery, plus a
  **pure-Python heuristic fallback** when no engine is available (offline/portable use).
- **Tactical motif detection** — checks, mates, forks, pins, skewers, discovered
  attacks, Greek gifts, windmills, smothered mates, zwischenzugs, and more.
- **Sacrifice detection** — immediate and delayed sacrifices via static-exchange
  evaluation (SEE), classified by kind (queen, exchange, piece, Greek gift, …).
- **Strategic / positional / attacking / endgame heuristics** — pawn structure,
  space, outposts, piece harmony, king pressure, passed pawns, technique.
- **Beautiful-moment clustering** — coherent forcing sequences ranked and
  explained in natural language.
- **Three output formats** — rich console report, JSON, and Markdown.
- **No strength-only scoring** — precision is weighted at just 3% on purpose.

## Requirements

- Python **3.10 or newer**
- Dependencies (installed automatically): `chess>=1.11`, `rich>=13`
- Optional but strongly recommended: a **Stockfish** binary (see below)

## Installation

Install from a source checkout:

```powershell
python -m pip install -e .
```

For development (adds the test runner):

```powershell
python -m pip install -e ".[dev]"
```

On Linux/macOS use the same commands in your shell (drop `python -m` if your
`pip` already targets the right interpreter).

### Uninstall

Remove CBI and the `cbi` command from the current Python environment:

```powershell
cbi uninstall          # asks for confirmation
cbi uninstall --yes    # skip the prompt (-y also works)
```

This runs `python -m pip uninstall chess-beauty-index` under the hood. If you
installed from a source checkout, delete that folder afterwards as well.

## Stockfish (recommended)

Stockfish is **optional** — without it, CBI silently falls back to its built-in
heuristic evaluator (the console footer shows which engine was used). The
fallback is good enough to run anywhere, but Stockfish gives substantially
better tactical, sacrifice, and precision judgments.

CBI searches for an engine in this order (`chess_beauty/engine.py`):

1. An explicit path: `--engine PATH`
2. The `CBI_STOCKFISH` environment variable
3. The `STOCKFISH_PATH` environment variable
4. `<project>/stockfish/stockfish-windows-x86-64-universal.exe` (bundled layout)
5. A `stockfish/` directory, or a `stockfish*` executable, in the current
   directory or the project root (e.g. a `stockfish.exe` dropped in the repo root)
6. `stockfish` on your `PATH`
7. Common Windows install locations (`C:\Program Files\Stockfish\…`, `~/stockfish/`)

```powershell
# PowerShell — point CBI at your engine once per session:
$env:CBI_STOCKFISH = "C:\tools\stockfish\stockfish.exe"

# Or force the heuristic fallback for a single run:
cbi analyze game.pgn --engine none
```

## Quick start

Analyse a game (prints the score, verdict, and full scorecard):

```powershell
cbi analyze examples/opera.pgn
# equivalent, without installing the entry point:
python -m chess_beauty analyze examples/opera.pgn
```

Write JSON and Markdown reports as well:

```powershell
cbi analyze examples/opera.pgn `
  --depth 12 `
  --json reports/opera.json `
  --markdown reports/opera.md `
  --moves
```

Analyse a different game in a multi-game PGN (index is zero-based):

```powershell
cbi analyze collection.pgn --game 3
```

Read a game from standard input:

```powershell
Get-Content game.pgn | cbi analyze -
```

Print only the number (handy for scripts):

```powershell
cbi analyze examples/opera.pgn --deterministic --score-only
# 85.8/100 (varies by Stockfish version)
```

## CLI reference

```text
cbi analyze <pgn> [--game N] [--engine auto|none|PATH] [--depth N]
                [--threads N]
                [--json PATH] [--markdown PATH] [--moves]
                [--deterministic] [--score-only] [--no-console]
cbi uninstall [--yes]
cbi --version
```

| Option | Description |
|---|---|
| `pgn` | PGN file path, or `-` to read from standard input. |
| `--game N` | Zero-based index of the game to analyse (default `0`). |
| `--engine auto\|none\|PATH` | Engine selection (default `auto`; see [Stockfish](#stockfish-recommended)). |
| `--depth N` | Base Stockfish search depth (default `12`); tactical positions may search up to two plies deeper. Ignored by the heuristic fallback. |
| `--threads N` | Stockfish thread count (default `2`); must be positive. |
| `--deterministic` | Use one Stockfish thread for more repeatable results on the same engine version. |
| `--json PATH` | Write the full JSON analysis, including per-move records. |
| `--markdown PATH` | Write a Markdown report (scorecard, moments, summary, method). |
| `--moves` | Add the per-move table to the Markdown report. |
| `--score-only` | Print only the final score, e.g. `85.8/100` with the documented deterministic Stockfish run. |
| `--no-console` | Suppress the console report (useful with `--json`/`--markdown`). |
| `uninstall` | Remove CBI and the `cbi` command from this Python environment. |
| `--yes`, `-y` | Skip the uninstall confirmation prompt. |
| `--version` | Print `cbi 0.1.0` and exit. |

Exit codes: `0` on success, `1` on errors such as a missing/unreadable PGN,
an out-of-range `--game` index, no games in the input, or an illegal move.

## Output formats

- **Console** (default) — final score, verdict, score bar, the eight-dimension
  scorecard (score, weight, bar), the single brightest moment, and the engine
  footer. Dimensions the game never demonstrates (e.g. endgame mastery in a
  miniature) show as `n/a` / `not reached` instead of `0`.
- **JSON** (`--json`) — everything the console shows plus ranked moments,
  per-move records (evaluations, scaled win-probability loss, raw centipawn
  loss in `details.cp_loss`, motifs, sacrifices, beauty score, explanation),
  categories with rationales and evidence, and engine metadata.
  Written with `--no-console` it is safe to consume headlessly.
- **Markdown** (`--markdown`) — a shareable report: scorecard with *why* each
  dimension scored as it did, the most beautiful moments with evaluations and
  explanations, a game summary, the method, and (with `--moves`) a move table.

## How scoring works

Each move is scored on the features below; the game-level scorecard aggregates
them, and the final CBI combines the scorecard with the strongest moments.
Sequences count as coherent moments rather than piles of independent bonuses,
repeated motifs have diminishing returns, and very short games are tempered
because they provide little evidence of sustained artistry.

### The eight dimensions

| Dimension | Weight | What it rewards |
|---|---:|---|
| Tactical brilliance | 19% | Mating attacks, forced combinations, forks, pins, skewers, discovered attacks and other calculated ideas. |
| Sacrificial beauty | 17% | Sound material investment — queen, exchange, piece, and Greek-gift sacrifices (SEE-backed). |
| Creativity and originality | 16% | Non-obvious resources, rare motifs (windmills, underpromotions, quiet brilliancies…); engine accuracy alone does **not** count as originality. |
| Strategic depth | 12% | Pawn structure, space, outposts, imbalances, tension, and long-term plans. |
| Piece harmony | 10% | Coordination, mutual defence, mobility, rook connection, bishop-pair play, no trapped pieces. |
| Precision | 3% | Engine agreement and low win-probability loss. Weighted lightly **on purpose**. |
| Attacking artistry | 14% | Sustained king pressure, checks, mating threats, and forcing play. |
| Endgame mastery | 9% | King activity, passed pawns, technique, and conversion. |
| **Total** | **100%** | |

Dimensions a game cannot demonstrate are excluded, not zeroed: sacrificial
beauty shows `n/a` when there is no clear sacrifice, and endgame mastery shows
`n/a` when no endgame is reached. Their weight is renormalised out of the
weighted average, so a quiet positional game (or a short miniature) is judged
on the dimensions it actually expresses. Creativity and harmony likewise earn
no fixed baseline points — they require evidence in the analysed moves.

### Final score formula

```text
CBI = clamp( (0.58 × weighted_dimensions
            + 0.30 × event_strength
            + 0.12 × peak_moment
            + small_second_moment_bonus) × substance_factor )
```

- `weighted_dimensions` — the eight scores above, averaged over **applicable**
  dimensions only.
- `event_strength` / `peak_moment` — driven by the strongest detected moment,
  plus a bounded bonus (+3 per additional distinct moment, capped at +12)
  and a small second-moment bonus (max +4). One great move is never penalised;
  repetition still has diminishing returns.
- `substance_factor` — tempers games under 24 plies (down to ×0.62 for
  ≤4-ply games, partially offset by strong sacrifice/creative evidence),
  because a few moves are weak evidence of sustained artistry.

### Verdicts

| CBI | Verdict |
|---:|---|
| 84–100 | Masterpiece |
| 74–83.9 | Beautiful |
| 64–73.9 | Notable |
| 52–63.9 | Pleasant |
| 38–51.9 | Uneven |
| 0–37.9 | Bland |

### How a game is analysed

1. **Parse** the PGN mainline and validate every move.
2. **Evaluate** every position with Stockfish or the heuristic fallback.
3. **Extract** per-move features: tactics, sacrifices, strategy, harmony,
   attacking pressure, endgame quality, and precision from the win-probability
   loss against the best line and the best-move match.
4. **Detect combinations** as forcing sequences (checks + tactical ideas),
   including immediate delayed captures, windmills, underpromotions and
   stalemate saves from clearly losing positions. Tactical motifs are
   discounted when the move is unsupported by exchange or evaluation evidence.
5. **Score** each of the eight dimensions from the aggregated evidence.
6. **Cluster** the strongest moves into beautiful moments (top 5 by default).
7. **Combine** dimensions, peak moments, and the substance factor into the CBI.
8. **Explain** the result in natural language, per move and per game.

## Python API

```python
from chess_beauty import analyze_game, read_games, select_game, verdict_for

games = read_games("examples/opera.pgn")        # or read_games(text=pgn_text)
analysis = analyze_game(
    select_game(games, 0),                       # zero-based index
    engine_mode="auto",                          # "auto" | "none" | path to Stockfish
    depth=12,
)

print(analysis.cbi, analysis.verdict)            # e.g. 85.8 Masterpiece
for category in analysis.categories:
    print(f"{category.label}: {category.score:.1f} (weight {category.weight:.0%})")

for moment in analysis.moments:                  # ranked beautiful moments
    print(moment.sans, moment.score)
    print(moment.explanation)

data = analysis.to_dict(include_moves=True)      # JSON-ready dict
```

`analyze_game(game, engine_mode="auto", depth=12, multipv=3, threads=2,
hash_mb=256, top_n=5, progress=None)` — the extra parameters are optional
advanced knobs (MultiPV lines, engine threads/hash, how many moments to keep,
and a `(index, total, fen)` progress callback).

A `GameAnalysis` contains:

| Field | Contents |
|---|---|
| `headers`, `result`, `total_plies` | PGN headers, result string, move count in plies. |
| `cbi`, `verdict` | Final score (0–100, 1 decimal) and its verdict label. |
| `categories` | Eight `CategoryScore` objects: score, weight, rationale, evidence moves, and an `applicable` flag (`False` → shown as `n/a`). |
| `moments` | Ranked `Moment` objects: move sequence, motifs, sacrifice, evaluations, explanation. |
| `moves` | Per-move `MoveRecord` objects: evals, scaled win-probability loss (`cpl` for compatibility), motifs, sacrifices, per-dimension scores, beauty score, explanation. |
| `engine_source`, `engine_depth`, `engine_path` | `"stockfish"` or `"heuristic"`, the maximum depth searched, and the engine path (if any). |
| `summary`, `score_bar` | Natural-language game summary and the 20-character bar. |

`verdict_for(cbi)` maps any score to its verdict label.

## Project layout

```text
chess_beauty/            # the package (import name: chess_beauty)
  __init__.py            # public API: analyze_game, read_games, select_game, verdict_for
  __main__.py            # python -m chess_beauty entry point
  analysis.py            # end-to-end pipeline (parse → evaluate → score → explain)
  cli.py                 # command-line interface, console/JSON/Markdown reports, uninstall
  engine.py              # Stockfish discovery + heuristic fallback evaluation
  features.py            # per-move record building, sacrifice windows, combinations
  heuristics.py          # material / piece-square / static evaluation (fallback)
  models.py              # dataclasses: GameAnalysis, MoveRecord, Moment, CategoryScore
  moments.py             # beautiful-moment clustering and ranking
  explain.py             # natural-language explanations and game summary
  pgn.py                 # PGN reading, game selection, mainline validation
  sacrifices.py          # SEE, sacrifice evidence and classification
  scoring.py             # eight dimensions, weights, final CBI formula, verdicts
  strategy.py            # strategic, harmony, attacking and endgame features
  tactics.py             # tactical motif detection
examples/                # sample PGN games (see below)
tests/
  unit/                   # scoring, feature, motif, sacrifice and moment tests
  integration/            # CLI, PGN, engine and seven-game regression tests
pyproject.toml           # packaging, dependencies, cbi entry point, pytest config
```

## Example games

| File | Game | Why it is interesting |
|---|---|---|
| `opera.pgn` | Morphy — Opera Game, Paris 1858 | Short, flawless mating attack; calibration favourite (scores ≈84). |
| `immortal.pgn` | Anderssen — Immortal Game, London 1851 | Famous sacrifices crowned by mate; the sacrificial-beauty benchmark. |
| `game_of_the_century.pgn` | Byrne vs Fischer, New York 1956 | Queen-sacrifice brilliancy; top tactical/creative scores. |
| `fools_mate.pgn` | A vs B, 2 moves | Deliberately trivial mate — the substance factor keeps it “Bland” despite the mate. |
| `quiet_draw.pgn` | Player A vs B, short repetition draw | Low-tactics control case. |
| `quiet_draw_engine.pgn` | Stockfish vs Stockfish draw | Longer engine draw; precise but unaesthetic — precision must not inflate it. |
| `game.pgn` | Headerless sample (no tags) | Robustness check: parses and analyses with default headers. |

Try any of them:

```powershell
cbi analyze examples/immortal.pgn --json reports/immortal.json --markdown reports/immortal.md
```

## Development

```powershell
python -m pip install -e ".[dev]"   # editable install + pytest
pytest                               # run the suite (addopts=-q in pyproject.toml)
```

The suite covers PGN parsing, sacrifice detection, scoring thresholds and
verdicts, the heuristic fallback, CLI JSON output, and — when Stockfish is
available — an end-to-end Smoke analysis. Engine-dependent tests degrade
gracefully when no engine is found.

Typical workflow when changing scoring:

1. Run `pytest` to catch regressions in thresholds/verdicts.
2. Re-run the examples and compare: `cbi analyze examples/opera.pgn --score-only`
   (and the other files in [Example games](#example-games)) in both
   `--engine auto` and `--engine none` modes.
3. Check the JSON output shape before committing: `--json` a game and diff
   against the previous version if you touched `models.py` or `cli.py`.

## Troubleshooting

| Symptom | Likely cause / fix |
|---|---|
| Footer says `Engine: heuristic fallback` but you expected Stockfish | No engine was found. Set `CBI_STOCKFISH`, put `stockfish` on `PATH`, or drop a `stockfish.exe` in the project root. Check the footer line — it always names the engine actually used. |
| Same game, different score between runs/machines | Normal. Scores depend on engine presence, version, `--depth`, and thread count (Stockfish is not perfectly deterministic). Compare with the same flags/engine, or use `--engine none` for a fully reproducible baseline. |
| `Error: Game index N is out of range` | The PGN has fewer games than `--game N` + 1. Indexes are zero-based. |
| `Error: Illegal move in PGN` / `no moves` | The file is not valid PGN mainline, or the selected game is empty. CBI validates every move before analysing. |
| `Error: No PGN games found in input` | Empty input, or (with stdin) nothing was piped in — check the `-` argument and the pipe. |
| Analysis feels slow | Lower `--depth` (e.g. 8–10), or use `--engine none`. Depth 12 with MultiPV on a long game is the expensive default-on-purpose configuration. |
| `cbi` command not found after install | The install did not place scripts on `PATH`, or you installed into a different environment. Reinstall with `python -m pip install -e .` in the target environment, or use `python -m chess_beauty …`. |

## Limitations

- **Beauty is partly subjective.** CBI is a structured heuristic, not an
  objective truth, and its weights have not been validated against a large
  panel of human game ratings.
- **Engine depth matters.** Higher depths generally produce more reliable
  sacrifice and precision judgments; depth 12 is a speed/quality compromise.
- **The heuristic fallback is intentionally simple** (material + piece-square
  + mobility/king-safety terms) and is not a substitute for a real engine.
- **Very short games are tempered on purpose**, so trivial mates (Fool's Mate)
  cannot score as masterpieces on a handful of moves.
- **Mainline only, one game at a time.** Variations/comments are ignored;
  select a game with `--game` / `select_game`.
- **Opening theory is not modelled explicitly**, so deeply prepared games may
  score differently from over-the-board improvisations.

## Background and references

The design follows chess-aesthetics research emphasising originality, surprise,
purposeful effectiveness, and coherent themes. Research on perceived
brilliancy likewise finds that non-obviousness matters alongside move quality.
Key sources:

- [Aesthetics and creativity scale, 2025](https://pmc.ncbi.nlm.nih.gov/articles/PMC12163028/)
- [Research on perceived brilliance](https://arxiv.org/abs/2406.11895)
- [Computational chess aesthetics (AAAI workshop, 2006)](https://cdn.aaai.org/Workshops/2006/WS-06-04/WS06-04-004.pdf)

---

*Chess Beauty Index — measure the artistic quality of a chess game.*
*CLI: `cbi` · Python: `import chess_beauty` · Requires Python ≥ 3.10.*
