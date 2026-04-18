"""Travion Navigator — Student 1.

Acts as the coordinator: validates the request, mints a request id,
writes the starting state to SQLite, and emits a short delegation brief
for the downstream agents.
"""

from __future__ import annotations

import time
import uuid
from typing import Any

from langsmith import traceable

from travion.config import AGENT_NAMES
from travion.llm import get_llm
from travion.observability import append_trace
from travion.state import TravionState
from travion.tools.navigator_tools import validate_sri_lanka_request
from travion.tools.shared_tools import persist_state, truncate

AGENT_NAME = AGENT_NAMES["navigator"]

SYSTEM_PROMPT = """You are Travion Navigator, the coordinator of a four-agent
Sri Lanka travel planning system. A Python validator has already checked the
request — you receive the result.

Your ONLY job:
1. Confirm the validation outcome in a single sentence.
2. Write a delegation brief (max 3 sentences) telling Sage, Oracle, and
   Architect what to prioritise for THIS traveller, based on their
   preferences and regions of interest.

Hard rules:
- Never invent destinations, costs, or weather — later agents handle that.
- Never output Markdown, JSON, or code blocks.
- Stay under 90 words total.
- If validation failed, state the reason and stop — no brief.
"""


@traceable(name="travion.navigator")
def navigator_agent(state: TravionState) -> TravionState:
    """Entry node of the LangGraph pipeline.

    Returns an updated `TravionState` with `validated`, `trip_days`,
    `request_id`, and `coordinator_brief` populated. Errors, when present,
    flow via `validation_errors` so `route_after_navigator` can halt the graph.
    """
    started = time.perf_counter()
    request_id = uuid.uuid4().hex[:8]

    raw_request = {
        "destination": state.get("destination", ""),
        "travel_dates": state.get("travel_dates", {}),
        "budget_usd": state.get("budget_usd", 0),
        "group_size": state.get("group_size", 1),
        "preferences": state.get("preferences", []),
        "interest_regions": state.get("interest_regions", []),
    }
    validation = validate_sri_lanka_request.invoke({"request": raw_request})

    validated: bool = validation["valid"]
    errors: list[str] = validation["errors"]
    trip_days: int = validation["trip_days"]

    brief = ""
    if validated:
        llm = get_llm()
        user_msg = (
            f"Destination: {raw_request['destination']}\n"
            f"Dates: {raw_request['travel_dates'].get('start')} → {raw_request['travel_dates'].get('end')} ({trip_days} days)\n"
            f"Budget: ${raw_request['budget_usd']} USD for {raw_request['group_size']} traveller(s)\n"
            f"Preferences: {', '.join(raw_request['preferences'])}\n"
            f"Regions of interest: {', '.join(raw_request['interest_regions']) or 'unspecified'}\n"
            f"Validation: PASSED.\n\n"
            f"Write the delegation brief now."
        )
        try:
            brief = llm.invoke(
                [{"role": "system", "content": SYSTEM_PROMPT},
                 {"role": "user", "content": user_msg}]
            ).content.strip()
        except Exception as exc:  # Ollama may be down — graceful fallback
            brief = f"(navigator LLM unavailable: {exc}) — proceeding with direct delegation."

    persist_state(request_id, AGENT_NAME, {
        "request": raw_request, "validated": validated,
        "errors": errors, "trip_days": trip_days, "brief": brief,
    })
    append_trace(
        request_id=request_id, agent_name=AGENT_NAME,
        inputs={"destination": raw_request["destination"], "budget_usd": raw_request["budget_usd"]},
        outputs={"validated": validated, "trip_days": trip_days, "brief_preview": truncate(brief)},
        duration_ms=(time.perf_counter() - started) * 1000,
        error="; ".join(errors) if errors else None,
    )

    return {
        **state,
        "request_id": request_id,
        "validated": validated,
        "validation_errors": errors,
        "trip_days": trip_days,
        "coordinator_brief": brief,
        "current_agent": AGENT_NAME,
        "errors": state.get("errors", []) + (errors if not validated else []),
    }
