"""Rich terminal dashboard for Travion execution traces.

Usage:
    python -m travion.observability.dashboard                  # snapshot latest
    python -m travion.observability.dashboard <request_id>     # specific run
    python -m travion.observability.dashboard --live           # live-tail
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any

from rich.console import Console
from rich.live import Live
from rich.panel import Panel
from rich.table import Table

from travion.config import AGENT_ICONS, AGENT_NAMES, LOGS_DIR

console = Console()

_AGENT_KEY_BY_NAME: dict[str, str] = {v: k for k, v in AGENT_NAMES.items()}


def _latest_log_file() -> Path | None:
    files = sorted(LOGS_DIR.glob("*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True)
    return files[0] if files else None


def _read_entries(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    entries: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return entries


def _render(entries: list[dict[str, Any]], source: Path) -> Table:
    table = Table(
        title=f"[bold cyan]Travion Pipeline — {source.name}[/bold cyan]",
        show_lines=False,
        expand=True,
    )
    table.add_column("", style="bold", width=3)
    table.add_column("Agent", style="bold cyan")
    table.add_column("Duration", justify="right")
    table.add_column("Status", justify="center")
    table.add_column("Key output")

    for entry in entries:
        agent_name = entry.get("agent", "?")
        key = _AGENT_KEY_BY_NAME.get(agent_name, "")
        icon = AGENT_ICONS.get(key, "•")
        duration = f"{entry.get('duration_ms', 0):.0f} ms" if entry.get("duration_ms") else "-"
        status = "[red]✗[/red]" if entry.get("error") else "[green]✓[/green]"
        outputs = entry.get("outputs", {}) or {}
        preview = ", ".join(f"{k}={str(v)[:48]}" for k, v in list(outputs.items())[:3])
        table.add_row(icon, agent_name, duration, status, preview or "-")

    return table


def render_snapshot(request_id: str | None = None) -> None:
    """Render a single snapshot of the most recent (or specified) trace."""
    path = LOGS_DIR / f"{request_id}.jsonl" if request_id else _latest_log_file()
    if path is None or not path.exists():
        console.print(Panel("[yellow]No Travion traces found yet.[/yellow]", title="dashboard"))
        return
    console.print(_render(_read_entries(path), path))


def render_live(request_id: str | None = None, refresh_hz: float = 2.0) -> None:
    """Live-tail the latest trace file until Ctrl+C."""
    path = LOGS_DIR / f"{request_id}.jsonl" if request_id else None
    with Live(console=console, refresh_per_second=refresh_hz, screen=False) as live:
        try:
            while True:
                target = path or _latest_log_file()
                if target is None:
                    live.update(Panel("[dim]Waiting for a Travion run…[/dim]", title="dashboard"))
                else:
                    live.update(_render(_read_entries(target), target))
                time.sleep(1.0 / refresh_hz)
        except KeyboardInterrupt:
            console.print("\n[dim]dashboard stopped[/dim]")


def main() -> None:
    args = sys.argv[1:]
    if "--live" in args:
        args.remove("--live")
        render_live(args[0] if args else None)
    else:
        render_snapshot(args[0] if args else None)


if __name__ == "__main__":
    main()
