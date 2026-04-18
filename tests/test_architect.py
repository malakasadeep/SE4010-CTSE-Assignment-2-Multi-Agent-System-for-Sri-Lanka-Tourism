"""Tests for Travion Architect — Student 4.

Covers budget allocation arithmetic, itinerary invariants, Markdown
compilation, and PDF generation (reportlab).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from travion.tools.architect_tools import (
    allocate_travion_budget,
    build_sri_lanka_itinerary,
    compile_travion_report_markdown,
    compile_travion_report_pdf,
)


def _budget(total: float, days: int, group: int) -> dict[str, float]:
    return allocate_travion_budget.invoke({
        "total_budget_usd": total, "trip_days": days, "group_size": group,
    })


def test_budget_sums_to_total(sample_destinations: list[dict[str, Any]]) -> None:
    alloc = _budget(1500, 8, 2)
    categories = ["accommodation", "food", "activities", "transport", "miscellaneous"]
    daily_sum = sum(alloc[c] for c in categories)
    assert abs(daily_sum - alloc["total_per_day"]) < 0.05


def test_budget_scales_with_group() -> None:
    single = _budget(1500, 10, 1)["total_per_day"]
    group = _budget(1500, 10, 3)["total_per_day"]
    assert single == pytest.approx(group * 3, rel=0.01)


def test_budget_handles_zero_days_gracefully() -> None:
    result = _budget(1500, 0, 2)
    assert "error" in result


def test_itinerary_has_one_entry_per_day(sample_destinations: list[dict[str, Any]],
                                         sample_forecast: dict[str, Any]) -> None:
    itinerary = build_sri_lanka_itinerary.invoke({
        "destinations": sample_destinations,
        "start_date": "2026-06-12", "end_date": "2026-06-18",
        "weather_by_city": {"kandy": sample_forecast},
    })
    assert len(itinerary) == 6
    assert [d["day"] for d in itinerary] == [1, 2, 3, 4, 5, 6]


def test_itinerary_biases_indoor_on_wet_days(sample_destinations: list[dict[str, Any]],
                                             sample_forecast: dict[str, Any]) -> None:
    itinerary = build_sri_lanka_itinerary.invoke({
        "destinations": sample_destinations,
        "start_date": "2026-06-12", "end_date": "2026-06-20",
        "weather_by_city": {"kandy": sample_forecast},
    })
    wet_day = next((d for d in itinerary if d["date"] == "2026-06-16"), None)
    assert wet_day is not None
    assert wet_day["theme"] == "Indoor / cultural"


def test_itinerary_empty_destinations_still_fills_days(sample_forecast: dict[str, Any]) -> None:
    itinerary = build_sri_lanka_itinerary.invoke({
        "destinations": [], "start_date": "2026-06-12", "end_date": "2026-06-15",
        "weather_by_city": {"kandy": sample_forecast},
    })
    assert len(itinerary) == 3
    assert all("Free" in (d["activities"] or ["Free"])[0] for d in itinerary)


def test_markdown_report_includes_key_sections(complete_state: dict[str, Any]) -> None:
    complete_state["budget_allocation"] = _budget(1500, 8, 2)
    complete_state["total_cost_estimate_usd"] = 1450.0
    complete_state["budget_surplus_usd"] = 50.0
    complete_state["itinerary"] = build_sri_lanka_itinerary.invoke({
        "destinations": complete_state["retrieved_destinations"],
        "start_date": "2026-06-12", "end_date": "2026-06-20",
        "weather_by_city": complete_state["weather_by_city"],
    })
    report = compile_travion_report_markdown.invoke({"state": complete_state})
    for section in [
        "# Travion Travel Plan",
        "## Executive Summary",
        "## Cultural & Logistics Briefing",
        "## Weather Outlook",
        "## Day-by-Day Itinerary",
        "## Budget Breakdown",
        "## Packing List",
    ]:
        assert section in report, f"missing section: {section}"


def test_pdf_generation_produces_file(tmp_path: Path, complete_state: dict[str, Any]) -> None:
    complete_state["budget_allocation"] = _budget(1500, 8, 2)
    complete_state["total_cost_estimate_usd"] = 1450.0
    complete_state["budget_surplus_usd"] = 50.0
    complete_state["itinerary"] = build_sri_lanka_itinerary.invoke({
        "destinations": complete_state["retrieved_destinations"],
        "start_date": "2026-06-12", "end_date": "2026-06-20",
        "weather_by_city": complete_state["weather_by_city"],
    })
    complete_state["executive_summary"] = "Short test summary."

    target = tmp_path / "travion_test.pdf"
    result = compile_travion_report_pdf.invoke({
        "state": complete_state, "output_path": str(target),
    })

    assert not result.startswith("error"), result
    assert target.exists()
    assert target.stat().st_size > 2000  # PDF has real content
    header = target.read_bytes()[:4]
    assert header == b"%PDF"
