"""Travion Sage — Student 2.

Performs RAG over the Sri Lanka knowledge base and synthesises a cultural
briefing. Writes ``retrieved_destinations``, ``cultural_briefing``,
``safety_notes``, and ``visa_tips`` to state.
"""

from __future__ import annotations

import time
from typing import Any

from langsmith import traceable

from travion.config import AGENT_NAMES
from travion.llm import get_llm
from travion.observability import append_trace
from travion.state import TravionState
from travion.tools.sage_tools import (
    build_travion_vector_store,
    retrieve_sri_lanka_destinations,
    summarise_cultural_briefing,
)
from travion.tools.shared_tools import persist_state, truncate

AGENT_NAME = AGENT_NAMES["sage"]

SYSTEM_PROMPT = """You are Travion Sage, the Sri Lanka knowledge expert.

You will receive (a) a list of retrieved destinations from the local
knowledge base and (b) pre-aggregated cultural / safety / visa notes
extracted from those same records.

Your ONLY job is to compose ONE concise cultural briefing for the
traveller, written as plain prose (no markdown, no bullets, no lists).

HARD RULES
- Use ONLY the facts already provided — do NOT invent festivals,
  temples, currencies, or rules from memory.
- If a category is empty, skip it rather than invent content.
- Never recommend destinations that are not in the retrieved list.
- Stay under 120 words.
- End with one sentence of practical advice tailored to the trip.
"""


@traceable(name="travion.sage")
def sage_agent(state: TravionState) -> TravionState:
    """Run the Sage retrieval + synthesis step."""
    started = time.perf_counter()
    request_id = state.get("request_id", "unknown")

    build_result = build_travion_vector_store.invoke({"force_rebuild": False})

    query = (
        f"{state.get('destination', '')} trip for {state.get('group_size', 1)} travellers. "
        f"Interests: {', '.join(state.get('preferences', []))}."
    )
    destinations = retrieve_sri_lanka_destinations.invoke({
        "query": query,
        "preferences": state.get("preferences", []),
        "regions": state.get("interest_regions", []),
        "top_k": 8,
    })

    briefing_inputs = summarise_cultural_briefing.invoke({"destinations": destinations})

    dest_summary = "\n".join(
        f"- {d.get('name', '')} ({d.get('location_type', '')}, near "
        f"{(d.get('access') or {}).get('nearest_city', 'unknown')}): "
        f"{d.get('short_description', '')[:220]}"
        for d in destinations[:6]
    )
    user_msg = (
        f"Traveller preferences: {', '.join(state.get('preferences', []))}\n"
        f"Regions of interest: {', '.join(state.get('interest_regions', [])) or 'any'}\n\n"
        f"Retrieved destinations:\n{dest_summary}\n\n"
        f"Aggregated facts:\n"
        f"- Cultural: {briefing_inputs['cultural']}\n"
        f"- Safety: {briefing_inputs['safety']}\n"
        f"- Visa: {briefing_inputs['visa']}\n\n"
        f"Compose the cultural briefing now."
    )

    cultural_briefing = briefing_inputs["cultural"]
    try:
        cultural_briefing = get_llm().invoke([
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_msg},
        ]).content.strip()
    except Exception as exc:
        append_trace(
            request_id=request_id, agent_name=AGENT_NAME,
            inputs={"query": query}, outputs={},
            error=f"LLM unavailable: {exc}",
        )

    persist_state(request_id, AGENT_NAME, {
        "vector_store": build_result,
        "destinations": [d.get("name") for d in destinations],
        "cultural_briefing": cultural_briefing,
    })
    append_trace(
        request_id=request_id, agent_name=AGENT_NAME,
        inputs={"query_preview": truncate(query), "vector_store": build_result.get("status")},
        outputs={
            "destinations_found": len(destinations),
            "top_destination": destinations[0].get("name", "") if destinations else "",
            "briefing_preview": truncate(cultural_briefing, 200),
        },
        duration_ms=(time.perf_counter() - started) * 1000,
    )

    return {
        **state,
        "retrieved_destinations": destinations,
        "cultural_briefing": cultural_briefing,
        "safety_notes": briefing_inputs["safety"],
        "visa_tips": briefing_inputs["visa"],
        "current_agent": AGENT_NAME,
    }
