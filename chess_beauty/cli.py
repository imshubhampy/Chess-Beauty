from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from rich.console import Console
from rich.table import Table

from . import __version__
from .analysis import analyze_game
from .models import GameAnalysis
from .pgn import read_games, select_game

FILLED = "█"
EMPTY = "░"
PACKAGE_NAME = "chess-beauty-index"


def _metric_bar(value: float, width: int = 12) -> str:
    filled = int(round(max(0.0, min(100.0, value)) / 100.0 * width))
    return FILLED * filled + EMPTY * (width - filled)


def _positive_int(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("must be an integer") from error
    if parsed < 1:
        raise argparse.ArgumentTypeError("must be at least 1")
    return parsed


def _nonnegative_int(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("must be an integer") from error
    if parsed < 0:
        raise argparse.ArgumentTypeError("must be 0 or greater")
    return parsed


def _print_report(analysis: GameAnalysis, console: Console, score_only: bool = False) -> None:
    if score_only:
        console.print(f"{analysis.cbi:.1f}/100")
        return
    headers = analysis.headers
    white = headers.get("White", "White")
    black = headers.get("Black", "Black")
    console.print()
    console.print(f"[bold]Chess Beauty Index[/bold]  [dim]{white} vs {black}[/dim]")
    console.print(
        f"[bold cyan]{analysis.cbi:.1f}/100[/bold cyan]  "
        f"[bold]{analysis.verdict}[/bold]  [dim]{analysis.score_bar}[/dim]"
    )
    console.print()
    table = Table(title="Artistry scorecard", title_justify="left", pad_edge=False)
    table.add_column("Dimension", style="bold")
    table.add_column("Score", justify="right")
    table.add_column("Weight", justify="right", style="dim")
    table.add_column("")
    for category in analysis.categories:
        if not category.applicable:
            table.add_row(category.label, "n/a", f"{category.weight * 100:.0f}%", "[dim]not reached[/dim]")
            continue
        table.add_row(
            category.label,
            f"{category.score:.1f}",
            f"{category.weight * 100:.0f}%",
            _metric_bar(category.score),
        )
    console.print(table)
    if analysis.moments:
        best = max(analysis.moments, key=lambda moment: moment.score)
        sequence = " ".join(best.sans)
        label = f"{best.move_number}{'.' if best.color == 'white' else '...'}"
        console.print()
        console.print(f"[bold]Brightest moment[/bold] {label} {sequence} [dim]({best.score:.0f})[/dim]")
    engine = "Stockfish" if analysis.engine_source == "stockfish" else "heuristic fallback"
    console.print(
        f"[dim]Engine: {engine} · depth {analysis.engine_depth} · {analysis.total_plies} plies[/dim]"
    )


def _markdown_report(analysis: GameAnalysis, include_moves: bool = False) -> str:
    headers = analysis.headers
    white = headers.get("White", "White")
    black = headers.get("Black", "Black")
    event = headers.get("Event", "Chess game")
    date = headers.get("Date", "")
    result = analysis.result
    lines: list[str] = []
    lines.append("# Chess Beauty Index")
    lines.append("")
    lines.append(f"**{white} vs {black}**")
    lines.append("")
    lines.append(f"*{event} · {date} · Result {result}*")
    lines.append("")
    lines.append(f"## CBI {analysis.cbi:.1f} — {analysis.verdict}")
    lines.append("")
    lines.append(f"`{analysis.score_bar}`")
    lines.append("")
    lines.append("## Artistic scorecard")
    lines.append("")
    lines.append("| Dimension | Score | Weight | Why |")
    lines.append("|---|---:|---:|---|")
    for category in analysis.categories:
        score = f"{category.score:.1f}" if category.applicable else "n/a"
        lines.append(
            f"| {category.label} | {score} | {category.weight * 100:.0f}% | {category.rationale} |"
        )
    lines.append("")
    lines.append("## Most beautiful moments")
    lines.append("")
    if not analysis.moments:
        lines.append("No standout aesthetic moments were detected.")
    for index, moment in enumerate(analysis.moments, start=1):
        sequence = " ".join(moment.sans)
        lines.append(f"### {index}. {sequence} (score {moment.score:.0f})")
        lines.append("")
        lines.append(
            f"Move {moment.move_number} · {moment.color} · {moment.phase} · "
            f"eval {moment.eval_before} → {moment.eval_after}"
        )
        if moment.motifs:
            lines.append("")
            lines.append(f"Motifs: {', '.join(motif.replace('_', ' ') for motif in moment.motifs)}")
        if moment.sacrifice:
            lines.append("")
            lines.append(f"Sacrifice: {moment.sacrifice} ({moment.material_given:.1f} points)")
        lines.append("")
        lines.append(moment.explanation)
        lines.append("")
    lines.append("## Game summary")
    lines.append("")
    lines.append(analysis.summary)
    lines.append("")
    lines.append("## Method")
    lines.append("")
    engine = "Stockfish" if analysis.engine_source == "stockfish" else "pure-Python heuristic fallback"
    lines.append(
        f"Analysis engine: {engine} at depth {analysis.engine_depth}. "
        "The CBI combines tactical brilliance, sacrificial beauty, creativity, strategic depth, "
        "piece harmony, precision, attacking artistry and endgame mastery. Playing strength is "
        "deliberately down-weighted so that beautiful but imperfect games can score highly."
    )
    lines.append("")
    if include_moves:
        lines.append("## Move table")
        lines.append("")
        lines.append("| Ply | Move | Eval | Loss (×10 pp) | Motifs | Sacrifice | Beauty |")
        lines.append("|---:|---|---:|---:|---|---|---:|")
        for record in analysis.moves:
            motifs = ", ".join(motif.replace("_", " ") for motif in record.motifs)
            lines.append(
                f"| {record.ply} | {record.san} | {record.eval_label()} | "
                f"{record.cpl if record.cpl is not None else ''} | {motifs} | "
                f"{record.sacrifice or ''} | {record.beauty:.0f} |"
            )
    return "\n".join(lines)


def _write_json(analysis: GameAnalysis, path: str, include_moves: bool = True) -> None:
    Path(path).write_text(
        json.dumps(analysis.to_dict(include_moves=include_moves), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


def _write_markdown(analysis: GameAnalysis, path: str, include_moves: bool = False) -> None:
    Path(path).write_text(_markdown_report(analysis, include_moves=include_moves), encoding="utf-8")


def _read_pgn(path: str) -> str:
    if path == "-":
        return sys.stdin.read()
    return Path(path).read_text(encoding="utf-8-sig")


def _uninstall(yes: bool, console: Console) -> int:
    """Remove CBI and the `cbi` command from the current Python environment."""
    if not yes:
        try:
            answer = input(f"Remove {PACKAGE_NAME} and the cbi command? [y/N] ").strip().lower()
        except EOFError:
            answer = ""
        if answer not in {"y", "yes"}:
            console.print("Uninstall cancelled.")
            return 0
    console.print(f"[bold]Uninstalling {PACKAGE_NAME}...[/bold]")
    command = [sys.executable, "-m", "pip", "uninstall", "-y", PACKAGE_NAME]
    try:
        result = subprocess.run(command, check=False)
    except OSError as error:
        Console(stderr=True).print(f"[bold red]Error:[/bold red] {error}")
        return 1
    if result.returncode == 0:
        console.print(
            f"{PACKAGE_NAME} removed. If you installed from a source checkout, "
            "you can delete that folder as well."
        )
        return 0
    Console(stderr=True).print(
        "[bold red]Error:[/bold red] pip could not uninstall. "
        f"Try manually: {sys.executable} -m pip uninstall {PACKAGE_NAME}"
    )
    return result.returncode or 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cbi",
        description="Chess Beauty Index: measure the artistic quality of a chess game.",
    )
    parser.add_argument("--version", action="version", version=f"cbi {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    analyze = subparsers.add_parser("analyze", help="Analyze a PGN game")
    analyze.add_argument("pgn", help="Path to a PGN file, or - to read standard input")
    analysis_group = analyze.add_argument_group("analysis")
    analysis_group.add_argument("--game", dest="game_index", type=_nonnegative_int, default=0, help="Zero-based game index in the PGN (default 0)")
    analysis_group.add_argument("--engine", default="auto", help="auto, none, or a path to Stockfish (default auto)")
    analysis_group.add_argument("--depth", type=_positive_int, default=12, help="Stockfish search depth (default 12)")
    analysis_group.add_argument("--threads", type=_positive_int, default=2, help="Stockfish threads (default 2)")
    analysis_group.add_argument(
        "--deterministic", action="store_true",
        help="Use one Stockfish thread for more repeatable results",
    )
    output_group = analyze.add_argument_group("output")
    output_group.add_argument("--json", dest="json_path", help="Write the full JSON analysis to this path")
    output_group.add_argument("--markdown", dest="markdown_path", help="Write a Markdown report to this path")
    output_group.add_argument("--moves", action="store_true", help="Include the per-move table in the Markdown report")
    output_group.add_argument("--score-only", action="store_true", help="Print only the final CBI score")
    output_group.add_argument("--no-console", action="store_true", help="Do not print the console report")

    uninstall = subparsers.add_parser(
        "uninstall", help="Remove CBI and the cbi command from this Python environment"
    )
    uninstall.add_argument("--yes", "-y", action="store_true", help="Skip the confirmation prompt")
    return parser


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    parser = build_parser()
    args = parser.parse_args(argv)
    console = Console()
    if args.command == "uninstall":
        return _uninstall(yes=args.yes, console=console)
    try:
        text = _read_pgn(args.pgn)
        games = read_games(text=text)
        game = select_game(games, args.game_index)
        analysis = analyze_game(
            game,
            engine_mode=args.engine,
            depth=args.depth,
            threads=1 if args.deterministic else args.threads,
        )

        if not args.no_console:
            _print_report(analysis, console, score_only=args.score_only)
        if args.json_path:
            _write_json(analysis, args.json_path, include_moves=True)
        if args.markdown_path:
            _write_markdown(analysis, args.markdown_path, include_moves=args.moves)
        return 0
    except (ValueError, IndexError, OSError) as error:
        Console(stderr=True).print(f"[bold red]Error:[/bold red] {error}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
