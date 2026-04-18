"""LangGraph orchestrator — wires the four Travion agents into a pipeline.

Pipeline:
    navigator → (conditional) → sage → oracle → architect → END

If Navigator fails validation the graph short-circuits to END.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from langgraph.graph import END, StateGraph
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from travion.agents import (
    architect_agent,
    navigator_agent,
    oracle_agent,
    sage_agent,
)
from travion.config import AGENT_ICONS, AGENT_NAMES
from travion.state import TravionState

console = Console()


def route_after_navigator(state: TravionState) -> str:
    """Halt pipeline if validation failed, otherwise continue to Sage."""
    if not state.get("validated", False):
        return "__end__"
    return "sage"


def build_graph() -> Any:
    """Assemble and compile the Travion LangGraph pipeline."""
    graph = StateGraph(TravionState)
    graph.add_node("navigator", navigator_agent)
    graph.add_node("sage", sage_agent)
    graph.add_node("oracle", oracle_agent)
    graph.add_node("architect", architect_agent)

    graph.set_entry_point("navigator")
    graph.add_conditional_edges(
        "navigator", route_after_navigator,
        {"sage": "sage", "__end__": END},
    )
    graph.add_edge("sage", "oracle")
    graph.add_edge("oracle", "architect")
    graph.add_edge("architect", END)
    return graph.compile()


def _print_header(request: dict[str, Any]) -> None:
    """Render the Travion launch banner."""
    dates = request.get("travel_dates", {}) or {}
    console.print(Panel.fit(
        "[bold white]Travion[/bold white]\n"
        "[dim]Advanced AI Travel Planner for Sri Lanka[/dim]\n"
        "[dim]LangGraph · Ollama · 4 agents[/dim]",
        border_style="cyan",
    ))
    console.print(
        f"\n[bold]Destination:[/bold] {request.get('destination','?')}\n"
        f"[bold]Dates:[/bold] {dates.get('start','?')} → {dates.get('end','?')}\n"
        f"[bold]Travellers:[/bold] {request.get('group_size','?')}  "
        f"[bold]Budget:[/bold] ${request.get('budget_usd', 0):,.0f} USD\n"
    )


def _print_summary(state: TravionState) -> None:
    """Render the post-run pipeline summary table."""
    table = Table(title="Travion pipeline summary", header_style="bold cyan")
    table.add_column("Agent", style="cyan")
    table.add_column("Status", justify="center")
    table.add_column("Output")

    rows: list[tuple[str, str, str]] = [
        (AGENT_ICONS["navigator"] + " " + AGENT_NAMES["navigator"],
         "✓" if state.get("validated") else "✗",
         f"request_id={state.get('request_id','?')}, trip_days={state.get('trip_days',0)}"),
        (AGENT_ICONS["sage"] + " " + AGENT_NAMES["sage"],
         "✓" if state.get("retrieved_destinations") else "—",
         f"{len(state.get('retrieved_destinations', []))} destinations"),
        (AGENT_ICONS["oracle"] + " " + AGENT_NAMES["oracle"],
         "✓" if state.get("weather_by_city") else "—",
         f"suitability={state.get('weather_suitability','?')}, "
         f"warnings={len(state.get('weather_warnings', []))}"),
        (AGENT_ICONS["architect"] + " " + AGENT_NAMES["architect"],
         "✓" if state.get("report_markdown_path") else "—",
         f"markdown={state.get('report_markdown_path','')} "
         f"pdf={state.get('report_pdf_path','')}"),
    ]
    for agent, status, output in rows:
        colour = "green" if status == "✓" else "yellow"
        table.add_row(agent, f"[{colour}]{status}[/{colour}]", output)
    console.print(table)

    if state.get("report_markdown_path"):
        console.print(Panel(
            f"[green]Markdown:[/green] {state.get('report_markdown_path')}\n"
            f"[green]PDF:[/green] {state.get('report_pdf_path') or '(unavailable)'}\n"
            f"[dim]Traces: monitoring/logs/{state.get('request_id','?')}.jsonl[/dim]",
            title="[bold green]Travion plan ready",
        ))


def run(request_path: str | Path) -> TravionState:
    """Run the Travion pipeline end-to-end.

    Args:
        request_path: Path to a JSON travel request (see ``data/sample_request.json``).

    Returns:
        The final TravionState after all reachable agents have run.
    """
    path = Path(request_path)
    if not path.exists():
        raise FileNotFoundError(f"request file not found: {path}")
    request = json.loads(path.read_text(encoding="utf-8"))

    _print_header(request)

    initial: TravionState = {
        "destination": request.get("destination", ""),
        "travel_dates": request.get("travel_dates", {}),
        "budget_usd": float(request.get("budget_usd", 0) or 0),
        "group_size": int(request.get("group_size", 1) or 1),
        "preferences": list(request.get("preferences", []) or []),
        "interest_regions": list(request.get("interest_regions", []) or []),
        "home_country": request.get("home_country", ""),
        "validated": False,
        "validation_errors": [],
        "errors": [],
        "current_agent": "",
    }

    app = build_graph()
    final_state: TravionState = app.invoke(initial)
    _print_summary(final_state)
    return final_state
