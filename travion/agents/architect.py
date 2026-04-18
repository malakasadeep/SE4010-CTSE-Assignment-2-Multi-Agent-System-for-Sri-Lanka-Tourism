"""Travion Architect — Student 4.

Allocates budget, builds the itinerary, writes executive summary, and
renders Markdown + PDF reports to ``outputs/``.
"""

from __future__ import annotations

import time
from datetime import datetime
from typing import Any

from langsmith import traceable

from travion.config import AGENT_NAMES, OUTPUTS_DIR, USD_TO_LKR
from travion.llm import get_llm
from travion.observability import append_trace
from travion.state import TravionState
from travion.tools.architect_tools import (
    allocate_travion_budget,
    build_sri_lanka_itinerary,
    compile_travion_report_markdown,
    compile_travion_report_pdf,
)
from travion.tools.shared_tools import persist_state, truncate

AGENT_NAME = AGENT_NAMES["architect"]

SYSTEM_PROMPT = """You are Travion Architect — the finaliser.

You receive a complete travel plan (destinations, weather, budget,
itinerary). Write a three-sentence executive summary for the traveller.

HARD RULES
- Use ONLY facts from the plan. Do NOT invent hotels, prices, or sights.
- Mention 2–3 concrete destinations from the itinerary by name.
- Mention the trip length in days.
- Plain text only. No markdown, no lists.
- Maximum 80 words.
"""


def _trip_days(state: TravionState) -> int:
    days = state.get("trip_days") or 0
    if days:
        return int(days)
    dates = state.get("travel_dates", {}) or {}
    try:
        start = datetime.strptime(dates.get("start", ""), "%Y-%m-%d")
        end = datetime.strptime(dates.get("end", ""), "%Y-%m-%d")
        return max((end - start).days, 1)
    except ValueError:
        return 1


@traceable(name="travion.architect")
def architect_agent(state: TravionState) -> TravionState:
    """Run the Architect finalisation step and save report files."""
    started = time.perf_counter()
    request_id = state.get("request_id", "unknown")

    trip_days = _trip_days(state)
    group_size = int(state.get("group_size", 1) or 1)
    budget_usd = float(state.get("budget_usd", 0) or 0)

    allocation = allocate_travion_budget.invoke({
        "total_budget_usd": budget_usd,
        "trip_days": trip_days,
        "group_size": group_size,
    })
    daily_total = allocation.get("total_per_day", 0) if isinstance(allocation, dict) else 0
    total_cost = round(daily_total * trip_days * group_size, 2)
    surplus = round(budget_usd - total_cost, 2)

    itinerary = build_sri_lanka_itinerary.invoke({
        "destinations": state.get("retrieved_destinations", []),
        "start_date": (state.get("travel_dates") or {}).get("start", ""),
        "end_date": (state.get("travel_dates") or {}).get("end", ""),
        "weather_by_city": state.get("weather_by_city", {}) or {},
    })

    mid_state: dict[str, Any] = {
        **state,
        "trip_days": trip_days,
        "budget_allocation": allocation,
        "total_cost_estimate_usd": total_cost,
        "budget_surplus_usd": surplus,
        "itinerary": itinerary,
    }

    executive_summary = ""
    try:
        top_names = [d.get("name", "") for d in state.get("retrieved_destinations", [])[:4]]
        user_msg = (
            f"Destination: {state.get('destination','')}\n"
            f"Trip length: {trip_days} days\n"
            f"Top destinations picked: {', '.join(top_names)}\n"
            f"Itinerary themes: {', '.join({d.get('theme','') for d in itinerary})}\n"
            f"Budget: ${budget_usd:,.0f} USD total "
            f"(${daily_total:.0f}/day/traveller, LKR {allocation.get('total_per_day_lkr',0):,.0f}/day)\n"
            f"Weather: {state.get('weather_suitability','unknown')}\n"
        )
        executive_summary = get_llm(temperature=0.35).invoke([
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_msg},
        ]).content.strip()
    except Exception as exc:
        executive_summary = (
            f"A {trip_days}-day Sri Lanka plan covering "
            f"{', '.join(d.get('name','') for d in state.get('retrieved_destinations', [])[:3])} "
            f"on a ${budget_usd:,.0f} USD budget. (LLM unavailable: {exc})"
        )

    mid_state["executive_summary"] = executive_summary

    report_md = compile_travion_report_markdown.invoke({"state": mid_state})
    md_path = OUTPUTS_DIR / f"travion_plan_{request_id}.md"
    md_path.write_text(report_md, encoding="utf-8")

    pdf_path_str = compile_travion_report_pdf.invoke({
        "state": mid_state,
        "output_path": str(OUTPUTS_DIR / f"travion_plan_{request_id}.pdf"),
    })
    pdf_path = "" if pdf_path_str.startswith("error") else pdf_path_str

    persist_state(request_id, AGENT_NAME, {
        "budget_allocation": allocation,
        "total_cost": total_cost,
        "surplus": surplus,
        "itinerary_days": len(itinerary),
        "report_md": str(md_path),
        "report_pdf": pdf_path,
    })
    append_trace(
        request_id=request_id, agent_name=AGENT_NAME,
        inputs={"trip_days": trip_days, "budget_usd": budget_usd, "group_size": group_size},
        outputs={
            "total_cost": total_cost,
            "surplus": surplus,
            "itinerary_days": len(itinerary),
            "report_md": str(md_path),
            "report_pdf": pdf_path or "unavailable",
            "executive_summary": truncate(executive_summary, 180),
        },
        duration_ms=(time.perf_counter() - started) * 1000,
    )

    return {
        **mid_state,
        "report_markdown_path": str(md_path),
        "report_pdf_path": pdf_path,
        "current_agent": AGENT_NAME,
    }


__all__ = ["architect_agent", "USD_TO_LKR"]
