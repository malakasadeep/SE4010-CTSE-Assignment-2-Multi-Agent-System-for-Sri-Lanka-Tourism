"""Travion Oracle — Student 3.

Fetches weather for every unique city Sage surfaced, classifies suitability,
builds the packing list, and writes ``weather_by_city``,
``weather_suitability``, ``weather_warnings``, and ``packing_list`` to state.
"""

from __future__ import annotations

import time
from typing import Any

from langsmith import traceable

from travion.config import AGENT_NAMES, DEFAULT_CITY, SRI_LANKA_CITIES
from travion.llm import get_llm
from travion.observability import append_trace
from travion.state import TravionState
from travion.tools.oracle_tools import (
    classify_weather_suitability,
    fetch_sri_lanka_weather_forecast,
    generate_packing_list,
)
from travion.tools.shared_tools import persist_state, truncate

AGENT_NAME = AGENT_NAMES["oracle"]

SYSTEM_PROMPT = """You are Travion Oracle, a climate advisor for Sri Lanka.

You receive real forecast data (temperatures, precipitation, winds) and
a list of pre-detected warnings. Write a ONE-PARAGRAPH plain-text
advisory (no markdown, under 80 words) covering:
- the dominant weather pattern for the trip,
- any days travellers should reschedule indoor activities,
- one practical note about humidity, monsoon, or altitude if relevant.

HARD RULES
- Ground every claim in the numbers provided. Do NOT invent temperatures.
- If warnings is empty, say conditions look favourable.
- Never recommend destinations or activities — that is Architect's job.
"""


def _city_keys_for_state(state: TravionState) -> list[str]:
    """Pick the cities to forecast — unique nearest_city values from Sage."""
    keys: list[str] = []
    for entry in state.get("retrieved_destinations", []) or []:
        nearest = ((entry.get("access") or {}).get("nearest_city") or "").split(",")[0].strip().lower()
        resolved = next((k for k in SRI_LANKA_CITIES if k == nearest or k in nearest or nearest in k), "")
        if resolved and resolved not in keys:
            keys.append(resolved)
    if not keys:
        interest = [r.lower() for r in state.get("interest_regions", []) or []]
        for region in interest:
            resolved = next((k for k in SRI_LANKA_CITIES if k in region or region in k), "")
            if resolved and resolved not in keys:
                keys.append(resolved)
    return keys or [DEFAULT_CITY]


@traceable(name="travion.oracle")
def oracle_agent(state: TravionState) -> TravionState:
    """Run the Oracle forecast + suitability step."""
    started = time.perf_counter()
    request_id = state.get("request_id", "unknown")

    dates = state.get("travel_dates", {})
    start_date = dates.get("start", "")
    end_date = dates.get("end", "")
    cities = _city_keys_for_state(state)[:5]  # cap fan-out to 5 API calls

    weather_by_city: dict[str, dict[str, Any]] = {}
    suitability_rollup: dict[str, Any] = {}
    all_warnings: list[str] = []

    for city in cities:
        forecast = fetch_sri_lanka_weather_forecast.invoke({
            "city": city, "start_date": start_date, "end_date": end_date,
        })
        weather_by_city[city] = forecast
        summary = classify_weather_suitability.invoke({"forecast": forecast})
        suitability_rollup[city] = summary
        all_warnings.extend(summary.get("warnings", []))

    worst_rank = {"ideal": 0, "acceptable": 1, "avoid": 2, "unknown": 1}
    overall_suitability = max(
        (s.get("suitability", "unknown") for s in suitability_rollup.values()),
        key=lambda v: worst_rank.get(v, 1),
        default="unknown",
    )

    packing_list = generate_packing_list.invoke({
        "weather_by_city": weather_by_city,
        "preferences": state.get("preferences", []),
    })

    advisory = ""
    try:
        user_msg = (
            f"Trip window: {start_date} → {end_date}\n"
            f"Cities forecast: {', '.join(cities)}\n"
            f"Overall suitability: {overall_suitability}\n"
            f"Per-city metrics: {suitability_rollup}\n"
            f"Warnings: {all_warnings or 'none'}\n\n"
            f"Write the travel weather advisory paragraph now."
        )
        advisory = get_llm().invoke([
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_msg},
        ]).content.strip()
    except Exception as exc:
        advisory = (
            f"Weather advisory: conditions are {overall_suitability} across "
            f"{', '.join(cities)}. (LLM advisory unavailable: {exc})"
        )

    persist_state(request_id, AGENT_NAME, {
        "cities": cities,
        "suitability": overall_suitability,
        "warnings": all_warnings,
        "advisory": advisory,
    })
    append_trace(
        request_id=request_id, agent_name=AGENT_NAME,
        inputs={"cities": cities, "trip_window": f"{start_date}→{end_date}"},
        outputs={
            "overall_suitability": overall_suitability,
            "warnings_count": len(all_warnings),
            "packing_items": len(packing_list),
            "advisory_preview": truncate(advisory, 200),
        },
        duration_ms=(time.perf_counter() - started) * 1000,
    )

    for forecast in weather_by_city.values():
        forecast["advisory"] = advisory

    return {
        **state,
        "weather_by_city": weather_by_city,
        "weather_suitability": overall_suitability,
        "weather_warnings": all_warnings,
        "packing_list": packing_list,
        "current_agent": AGENT_NAME,
    }
