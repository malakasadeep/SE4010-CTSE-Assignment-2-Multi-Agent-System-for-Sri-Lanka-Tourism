"""Shared TravionState — the single state object every agent reads and writes.

LangGraph passes this TypedDict between nodes automatically. Keys are
namespaced by agent so a glance at state tells you which agent wrote what.
"""

from __future__ import annotations

from typing import Any, TypedDict


class TravionState(TypedDict, total=False):
    """Global state shared across all Travion agents.

    `total=False` lets LangGraph merge partial updates without requiring
    every field to be set up-front. Agents only write the keys they own.
    """

    # ── User request (entry point) ─────────────────────────────────────────
    destination: str
    travel_dates: dict[str, str]            # {"start": "YYYY-MM-DD", "end": "..."}
    budget_usd: float
    group_size: int
    preferences: list[str]
    interest_regions: list[str]
    home_country: str

    # ── Navigator (Student 1) ──────────────────────────────────────────────
    request_id: str
    validated: bool
    validation_errors: list[str]
    trip_days: int                           # derived from travel_dates
    coordinator_brief: str                   # LLM-generated delegation note

    # ── Sage (Student 2) — knowledge + destinations ────────────────────────
    retrieved_destinations: list[dict[str, Any]]   # ranked KB entries
    cultural_briefing: str
    safety_notes: str
    visa_tips: str

    # ── Oracle (Student 3) — weather + packing ─────────────────────────────
    weather_by_city: dict[str, dict[str, Any]]     # {"kandy": {...forecast...}}
    weather_suitability: str                        # "ideal" | "acceptable" | "avoid"
    weather_warnings: list[str]
    packing_list: list[str]

    # ── Architect (Student 4) — itinerary + budget + report ────────────────
    budget_allocation: dict[str, float]
    total_cost_estimate_usd: float
    budget_surplus_usd: float
    itinerary: list[dict[str, Any]]
    executive_summary: str
    report_markdown_path: str
    report_pdf_path: str

    # ── Cross-cutting ──────────────────────────────────────────────────────
    current_agent: str
    errors: list[str]
