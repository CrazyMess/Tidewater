from collections import Counter
from dataclasses import dataclass
from pathlib import Path
import re
from rich.console import Console
from rich.table import Table

console = Console()

LOG_LINE_RE = re.compile(
    r"^\[(?P<action>moved|undone)\]\s+"
    r"(?P<timestamp>\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2})\s+"
    r"(?P<src>.+?)\s+->\s+(?P<dest>.+)$"
)


@dataclass
class LogEntry:
    action: str
    timestamp: str
    src: Path
    dest: Path


def parse_history_log(log_path: Path) -> list[LogEntry]:
    """Read and parse valid [moved] and [undone] entries from the log file."""
    if not log_path.exists():
        return []

    entries: list[LogEntry] = []
    for raw_line in log_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line:
            continue

        match = LOG_LINE_RE.match(line)
        if not match:
            continue

        entries.append(
            LogEntry(
                action=match.group("action"),
                timestamp=match.group("timestamp"),
                src=Path(match.group("src")),
                dest=Path(match.group("dest")),
            )
        )

    return entries

def show_stats(log_path: Path) -> None:
    """Display summary statistics of organized files based on the history log."""
    entries = parse_history_log(log_path)
    if not entries:
        console.print("[yellow]No history entries found yet.[/yellow]")
        return

    moved_count = sum(1 for e in entries if e.action == "moved")
    undone_count = sum(1 for e in entries if e.action == "undone")
    net_moves = moved_count - undone_count

    ext_counts: Counter[str] = Counter()
    dest_dir_counts: Counter[str] = Counter()

    for entry in entries:
        if entry.action == "moved":
            ext = entry.src.suffix.lstrip(".").lower() or "(no ext)"
            ext_counts[ext] += 1
            dest_dir_counts[str(entry.dest.parent)] += 1

    summary = Table(title="Tidewater Activity Summary", show_header=True, header_style="bold cyan")
    summary.add_column("Metric", style="bold")
    summary.add_column("Count", justify="right", style="green")
    summary.add_row("Total Moves", str(moved_count))
    summary.add_row("Total Undos", str(undone_count))
    summary.add_row("Net Active Moves", str(net_moves))
    summary.add_row("Last Activity", entries[-1].timestamp)
    console.print(summary)

    if ext_counts:
        ext_table = Table(title="Top File Extensions Moved", show_header=True, header_style="bold magenta")
        ext_table.add_column("Extension", style="bold")
        ext_table.add_column("Files Moved", justify="right")
        for ext, count in ext_counts.most_common(5):
            ext_table.add_row(ext, str(count))
        console.print(ext_table)

    if dest_dir_counts:
        dest_table = Table(title="Top Destination Folders", show_header=True, header_style="bold yellow")
        dest_table.add_column("Destination Folder")
        dest_table.add_column("Files Moved", justify="right")
        for folder, count in dest_dir_counts.most_common(5):
            dest_table.add_row(folder, str(count))
        console.print(dest_table)