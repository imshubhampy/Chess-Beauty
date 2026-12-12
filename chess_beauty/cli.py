from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from rich.console import Console
from rich.panel import Panel
from rich.progress import BarColumn, MofNCompleteColumn, Progress, SpinnerColumn, TextColumn, TimeElapsedColumn
from rich.table import Table
from rich.text import Text

from . import __version__
from .analysis import analyze_game
from .models import GameAnalysis
from .pgn import read_games, select_game


def _score_color(value: float) -> str:
    if value >= 84:
        return "bright_magenta"
    if value >= 74:
        return "cyan"
    if value >= 64:
        return "green"
    if value >= 52:
        return "yellow"
    if value >= 38:
        return "orange3"
    return "red"


def _print_report(analysis: GameAnalysis, console: Console) -> None:
    headers = analysis.headers
    white = headers.get("White", "White")
    black = headers.get("Black", "Black")
    event = headers.get("Event", "Chess game")
    date = headers.get("Date", "")
    title = f"{white} vs {black}"
    subtitle = " · ".join(part for part in (event, date, analysis.result) if part)

    color = _score_color(analysis.cbi)
    console.print(Panel.fit(f"[bold]{title}[/bold]\n[dim]{subtitle}[/dim]", border_style=color))
    score_text = Text(f"CBI {analysis.cbi:5.1f}  {analysis.score_bar}  {analysis.verdict}", style=f"bold {color}")
    console.print(score_text)
    engine = "Stockfish" if analysis.engine_source == "stockfish" else "Python heuristic fallback"
    console.print(f"[dim]Engine: {engine} · depth {analysis.engine_depth} · {analysis.total_plies} plies[/dim]\n")

    table = Table(title="Artistic scorecard", show_lines=False, pad_edge=False)
    table.add_column("Dimension", style="bold")
    table.add_column("Score", justify="right")
    table.add_column("Bar")
    table.add_column("Weight", justify="right", style="dim")
    for category in analysis.categories:
        filled = int(round(category.score / 5))
        table.add_row(
            category.label,
            f"{category.score:5.1f}",
            "█" * filled + "░" * (20 - filled),
            f"{category.weight * 100:.0f}%",
        )
    console.print(table)

    if analysis.moments:
        console.print("\n[bold]Most beautiful moments[/bold]")
        for index, moment in enumerate(analysis.moments, start=1):
            sequence = " ".join(moment.sans)
            color = _score_color(moment.score)
            console.print(
                f"[bold {color}]{index}. {sequence}[/bold {color}] "
                f"[dim](move {moment.move_number}, score {moment.score:.0f}, eval {moment.eval_before} → {moment.eval_after})[/dim]"
            )
            console.print(f"   {moment.explanation}")

    console.print("\n[bold]Game summary[/bold]")
    console.print(analysis.summary)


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
        lines.append(
            f"| {category.label} | {category.score:.1f} | {category.weight * 100:.0f}% | {category.rationale} |"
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
        lines.append("| Ply | Move | Eval | CPL | Motifs | Sacrifice | Beauty |")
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


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cbi",
        description="Chess Beauty Index: measure the artistic quality of a chess game.",
    )
    parser.add_argument("--version", action="version", version=f"cbi {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)
    analyze = subparsers.add_parser("analyze", help="Analyze a PGN game")
    analyze.add_argument("pgn", help="Path to a PGN file, or - to read standard input")
    analyze.add_argument("--game-index", type=int, default=0, help="Zero-based index of the game in the PGN")
    analyze.add_argument("--engine", default="auto", help="auto, none, or a path to a Stockfish executable")
    analyze.add_argument("--depth", type=int, default=12, help="Stockfish search depth (default 12)")
    analyze.add_argument("--multipv", type=int, default=3, help="Stockfish MultiPV lines (default 3)")
    analyze.add_argument("--threads", type=int, default=2, help="Stockfish threads (default 2)")
    analyze.add_argument("--hash", type=int, default=256, help="Stockfish hash in MB (default 256)")
    analyze.add_argument("--top", type=int, default=5, help="Number of beautiful moments to report")
    analyze.add_argument("--json", dest="json_path", help="Write the full JSON analysis to this path")
    analyze.add_argument("--markdown", dest="markdown_path", help="Write a Markdown report to this path")
    analyze.add_argument("--include-moves", action="store_true", help="Include the move table in Markdown")
    analyze.add_argument("--no-moves", action="store_true", help="Omit per-move records from JSON")
    analyze.add_argument("--quiet", action="store_true", help="Hide the progress indicator")
    analyze.add_argument("--no-console", action="store_true", help="Do not print the console report")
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
    progress_console = Console(stderr=True)

    try:
        text = _read_pgn(args.pgn)
        games = read_games(text=text)
        game = select_game(games, args.game_index)
        if not args.quiet and not args.no_console:
            progress = Progress(
                SpinnerColumn(),
                TextColumn("[progress.description]{task.description}"),
                BarColumn(),
                MofNCompleteColumn(),
                TimeElapsedColumn(),
                console=progress_console,
            )
            with progress:
                task = progress.add_task("Analyzing positions", total=1)

                def callback(done: int, total: int, _fen: str) -> None:
                    progress.update(task, completed=done, total=total)

                analysis = analyze_game(
                    game,
                    engine_mode=args.engine,
                    depth=args.depth,
                    multipv=args.multipv,
                    threads=args.threads,
                    hash_mb=args.hash,
                    top_n=args.top,
                    progress=callback,
                )
        else:
            analysis = analyze_game(
                game,
                engine_mode=args.engine,
                depth=args.depth,
                multipv=args.multipv,
                threads=args.threads,
                hash_mb=args.hash,
                top_n=args.top,
            )

        if not args.no_console:
            console.print()
            _print_report(analysis, console)
        if args.json_path:
            _write_json(analysis, args.json_path, include_moves=not args.no_moves)
            if not args.no_console:
                console.print(f"\n[dim]JSON written to {args.json_path}[/dim]")
        if args.markdown_path:
            _write_markdown(analysis, args.markdown_path, include_moves=args.include_moves)
            if not args.no_console:
                console.print(f"[dim]Markdown written to {args.markdown_path}[/dim]")
        return 0
    except (ValueError, IndexError, OSError) as error:
        Console(stderr=True).print(f"[bold red]Error:[/bold red] {error}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
