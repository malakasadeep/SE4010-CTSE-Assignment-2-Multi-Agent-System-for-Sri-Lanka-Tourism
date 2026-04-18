"""Architect tools — Student 4.

Budget allocation (LKR-aware), weather-aware itinerary building, Markdown
report compilation, and a styled multi-page PDF via reportlab.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from langchain_core.tools import tool

from travion.config import (
    BUDGET_SPLIT,
    OUTPUTS_DIR,
    USD_TO_LKR,
)

_INDOOR_KEYWORDS = {
    "temple", "museum", "fort", "monastery", "bungalow", "historical building",
    "botanical garden",
}


def _is_indoor(entry: dict[str, Any]) -> bool:
    loc_type = (entry.get("location_type") or "").lower()
    return any(word in loc_type for word in _INDOOR_KEYWORDS)


@tool
def allocate_travion_budget(
    total_budget_usd: float,
    trip_days: int,
    group_size: int,
) -> dict[str, float]:
    """Split a trip budget across accommodation / food / activities / transport / misc.

    Uses a Sri Lanka-tuned ratio (see ``travion.config.BUDGET_SPLIT``).
    Also returns the per-day-per-person totals in both USD and LKR for the
    final report.

    Args:
        total_budget_usd: Total trip budget in USD.
        trip_days: Number of days (> 0).
        group_size: Number of travellers (> 0).

    Returns:
        Dict with each category's per-person-per-day USD amount, plus:
          * ``total_per_day`` — per traveller per day in USD.
          * ``total_per_person`` — trip total per traveller in USD.
          * ``total_per_day_lkr`` — per traveller per day in LKR.
    """
    if trip_days <= 0 or group_size <= 0:
        return {"error": "trip_days and group_size must be positive"}  # type: ignore[return-value]

    per_person = total_budget_usd / group_size
    per_day = per_person / trip_days

    allocation: dict[str, float] = {
        category: round(per_day * ratio, 2)
        for category, ratio in BUDGET_SPLIT.items()
    }
    allocation["total_per_day"] = round(per_day, 2)
    allocation["total_per_person"] = round(per_person, 2)
    allocation["total_per_day_lkr"] = round(per_day * USD_TO_LKR, 0)
    return allocation


@tool
def build_sri_lanka_itinerary(
    destinations: list[dict[str, Any]],
    start_date: str,
    end_date: str,
    weather_by_city: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Assemble a day-by-day Sri Lanka itinerary.

    Algorithm:
      * 1–2 destinations per day depending on trip length.
      * Days with >15 mm forecast precipitation in the destination's city
        are biased towards indoor sites (temples, museums, forts).
      * Each day carries the local forecast for the matching city.

    Args:
        destinations: Ranked KB destinations from Sage.
        start_date: ``YYYY-MM-DD`` trip start.
        end_date: ``YYYY-MM-DD`` trip end (exclusive — last night stayed).
        weather_by_city: ``{city_key: forecast_dict}`` from Oracle.

    Returns:
        List of day dicts (``day``, ``date``, ``city``, ``theme``,
        ``weather_summary``, ``activities``).
    """
    try:
        start = datetime.strptime(start_date, "%Y-%m-%d")
        end = datetime.strptime(end_date, "%Y-%m-%d")
    except ValueError:
        return [{"error": "invalid dates"}]

    total_days = max((end - start).days, 1)
    if not destinations:
        return [{"day": i + 1,
                 "date": (start + timedelta(days=i)).strftime("%Y-%m-%d"),
                 "city": "", "theme": "Free exploration",
                 "weather_summary": "", "activities": ["Free day"]}
                for i in range(total_days)]

    per_day = 2 if len(destinations) >= total_days * 1.5 else 1

    itinerary: list[dict[str, Any]] = []
    pool = list(destinations)

    for day_idx in range(total_days):
        date_obj = start + timedelta(days=day_idx)
        date_str = date_obj.strftime("%Y-%m-%d")
        chosen: list[dict[str, Any]] = []

        # Find the forecast for this exact day (first city with data)
        city_for_day = ""
        precip_today = 0.0
        for city, forecast in weather_by_city.items():
            for day in forecast.get("daily", []) or []:
                if day.get("date") == date_str:
                    city_for_day = city
                    precip_today = day.get("precipitation_mm") or 0
                    break
            if city_for_day:
                break

        wet_day = precip_today > 15
        ordered = sorted(pool, key=lambda e: (not _is_indoor(e)) if wet_day else _is_indoor(e))

        for entry in ordered[:per_day]:
            chosen.append(entry)
        for entry in chosen:
            pool.remove(entry)

        primary = chosen[0] if chosen else None
        day_city = (
            (primary.get("access") or {}).get("nearest_city", "").split(",")[0].strip().lower()
            if primary else city_for_day or ""
        )
        theme = "Indoor / cultural" if wet_day else (
            "Nature & adventure" if primary and not _is_indoor(primary) else "Sightseeing"
        )
        weather_summary = (
            f"{precip_today} mm rain expected" if precip_today
            else "Good weather forecast"
        )

        itinerary.append({
            "day": day_idx + 1,
            "date": date_str,
            "city": day_city,
            "theme": theme,
            "weather_summary": weather_summary,
            "activities": [e.get("name", "Local exploration") for e in chosen] or ["Free exploration"],
        })

    return itinerary


def _summary_line(state_like: dict[str, Any]) -> str:
    dest = state_like.get("destination", "Sri Lanka")
    days = state_like.get("trip_days") or len(state_like.get("itinerary", []))
    budget = state_like.get("budget_usd", 0)
    return f"A {days}-day Travion plan for {dest} on a ${budget:,.0f} USD budget."


@tool
def compile_travion_report_markdown(state: dict[str, Any]) -> str:
    """Compile the final TravionState into a Markdown travel report.

    Args:
        state: A completed TravionState dict.

    Returns:
        A Markdown string ready to be written to disk.
    """
    lines: list[str] = []
    dest = state.get("destination", "Sri Lanka")
    dates = state.get("travel_dates", {}) or {}
    group = state.get("group_size", 1)
    budget = state.get("budget_usd", 0.0)
    currency_line = f"${budget:,.0f} USD (~LKR {budget * USD_TO_LKR:,.0f})"

    lines.append(f"# Travion Travel Plan — {dest}")
    lines.append(f"**Dates:** {dates.get('start','?')} → {dates.get('end','?')}  |  "
                 f"**Travellers:** {group}  |  **Budget:** {currency_line}")
    lines.append("")
    lines.append("## Executive Summary")
    lines.append(state.get("executive_summary") or _summary_line(state))
    lines.append("")

    lines.append("## Cultural & Logistics Briefing")
    lines.append(state.get("cultural_briefing", ""))
    lines.append("")
    lines.append(f"**Visa:** {state.get('visa_tips','')}")
    lines.append("")
    lines.append(f"**Safety:** {state.get('safety_notes','')}")
    lines.append("")

    lines.append("## Weather Outlook")
    lines.append(f"**Overall suitability:** `{state.get('weather_suitability','unknown').upper()}`")
    lines.append("")
    lines.append("| Date | City | High | Low | Rain |")
    lines.append("|------|------|------|-----|------|")
    for city, forecast in (state.get("weather_by_city", {}) or {}).items():
        for day in forecast.get("daily", []) or []:
            lines.append(
                f"| {day.get('date','')} | {city} | "
                f"{day.get('temp_max','?')}°C | {day.get('temp_min','?')}°C | "
                f"{day.get('precipitation_mm','?')} mm |"
            )
    warnings = state.get("weather_warnings") or []
    if warnings:
        lines.append("")
        lines.append("**Warnings:**")
        for warning in warnings:
            lines.append(f"- {warning}")
    lines.append("")

    lines.append("## Day-by-Day Itinerary")
    for day in state.get("itinerary", []) or []:
        lines.append(f"### Day {day.get('day')} — {day.get('date')} ({day.get('theme','')})")
        lines.append(f"_City: {day.get('city','?')} · {day.get('weather_summary','')}_")
        for activity in day.get("activities", []) or []:
            lines.append(f"- {activity}")
        lines.append("")

    lines.append("## Budget Breakdown (per traveller per day)")
    lines.append("| Category | USD | LKR |")
    lines.append("|----------|-----|-----|")
    allocation = state.get("budget_allocation") or {}
    for key, value in allocation.items():
        if key in {"total_per_day", "total_per_person", "total_per_day_lkr"}:
            continue
        lines.append(f"| {key.capitalize()} | ${value:.2f} | LKR {value * USD_TO_LKR:,.0f} |")
    lines.append(
        f"| **Total / day** | ${allocation.get('total_per_day', 0):.2f} | "
        f"LKR {allocation.get('total_per_day_lkr', 0):,.0f} |"
    )
    lines.append("")
    lines.append(f"**Estimated total cost:** ${state.get('total_cost_estimate_usd', 0):,.2f}")
    lines.append(f"**Budget surplus:** ${state.get('budget_surplus_usd', 0):,.2f}")
    lines.append("")

    lines.append("## Packing List")
    for item in state.get("packing_list", []) or []:
        lines.append(f"- {item}")
    lines.append("")

    lines.append("---")
    lines.append(f"_Travion · request {state.get('request_id','?')} · "
                 f"generated {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}_")
    return "\n".join(lines)


@tool
def compile_travion_report_pdf(state: dict[str, Any], output_path: str) -> str:
    """Render a styled multi-page PDF of the Travion plan via reportlab.

    The PDF mirrors the Markdown report (cover page, itinerary table,
    budget breakdown, packing list). Tables and paragraphs use reportlab's
    Platypus story flow so long trips span multiple pages cleanly.

    Args:
        state: A completed TravionState dict.
        output_path: Absolute or relative path for the PDF output.

    Returns:
        The resolved output path on success, or an ``"error: ..."`` string.
    """
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import cm
        from reportlab.platypus import (
            PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
        )
    except ImportError as exc:
        return f"error: reportlab not available ({exc})"

    try:
        target = Path(output_path)
        target.parent.mkdir(parents=True, exist_ok=True)

        doc = SimpleDocTemplate(
            str(target), pagesize=A4,
            leftMargin=2 * cm, rightMargin=2 * cm,
            topMargin=2 * cm, bottomMargin=2 * cm,
            title=f"Travion — {state.get('destination', 'Sri Lanka')}",
        )
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "title", parent=styles["Title"],
            fontSize=28, leading=34, textColor=colors.HexColor("#0F4C5C"),
            spaceAfter=12,
        )
        h2 = ParagraphStyle(
            "h2", parent=styles["Heading2"],
            textColor=colors.HexColor("#0F4C5C"), spaceBefore=16, spaceAfter=6,
        )
        body = ParagraphStyle("body", parent=styles["BodyText"], fontSize=10.5, leading=14)

        story: list[Any] = []
        dates = state.get("travel_dates", {}) or {}
        story.append(Paragraph("Travion", title_style))
        story.append(Paragraph(f"<b>{state.get('destination','Sri Lanka')}</b>", h2))
        story.append(Paragraph(
            f"{dates.get('start','?')} → {dates.get('end','?')} · "
            f"{state.get('group_size',1)} traveller(s) · "
            f"${state.get('budget_usd',0):,.0f} USD budget",
            body,
        ))
        story.append(Spacer(1, 0.6 * cm))

        story.append(Paragraph("Executive Summary", h2))
        story.append(Paragraph(
            state.get("executive_summary") or _summary_line(state), body,
        ))

        story.append(Paragraph("Cultural & Logistics", h2))
        story.append(Paragraph(state.get("cultural_briefing", "") or "—", body))
        story.append(Spacer(1, 0.2 * cm))
        story.append(Paragraph(f"<b>Visa:</b> {state.get('visa_tips','')}", body))
        story.append(Paragraph(f"<b>Safety:</b> {state.get('safety_notes','')}", body))

        story.append(PageBreak())
        story.append(Paragraph("Day-by-Day Itinerary", h2))
        itinerary = state.get("itinerary") or []
        itinerary_rows = [["Day", "Date", "City", "Theme", "Activities"]]
        for day in itinerary:
            activities = "\n".join(day.get("activities", []) or [])
            itinerary_rows.append([
                str(day.get("day", "")),
                day.get("date", ""),
                day.get("city", ""),
                day.get("theme", ""),
                activities,
            ])
        if len(itinerary_rows) > 1:
            itinerary_table = Table(itinerary_rows, hAlign="LEFT",
                                    colWidths=[1 * cm, 2.5 * cm, 3 * cm, 3 * cm, 7 * cm])
            itinerary_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F4C5C")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#B0C4C8")),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ]))
            story.append(itinerary_table)

        story.append(PageBreak())
        story.append(Paragraph("Weather Outlook", h2))
        story.append(Paragraph(
            f"Overall suitability: <b>{state.get('weather_suitability','unknown').upper()}</b>",
            body,
        ))
        weather_rows = [["Date", "City", "High °C", "Low °C", "Rain (mm)"]]
        for city, forecast in (state.get("weather_by_city") or {}).items():
            for day in forecast.get("daily", []) or []:
                weather_rows.append([
                    day.get("date", ""), city,
                    str(day.get("temp_max", "?")),
                    str(day.get("temp_min", "?")),
                    str(day.get("precipitation_mm", "?")),
                ])
        if len(weather_rows) > 1:
            weather_table = Table(weather_rows, hAlign="LEFT",
                                  colWidths=[2.5 * cm, 3.5 * cm, 2 * cm, 2 * cm, 2.5 * cm])
            weather_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#125D7A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#B0C4C8")),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
            ]))
            story.append(weather_table)

        story.append(Paragraph("Budget (per traveller per day)", h2))
        allocation = state.get("budget_allocation") or {}
        budget_rows = [["Category", "USD", "LKR"]]
        for key, value in allocation.items():
            if key in {"total_per_day", "total_per_person", "total_per_day_lkr"}:
                continue
            budget_rows.append([
                key.capitalize(), f"${value:.2f}", f"LKR {value * USD_TO_LKR:,.0f}",
            ])
        budget_rows.append([
            "Total / day",
            f"${allocation.get('total_per_day', 0):.2f}",
            f"LKR {allocation.get('total_per_day_lkr', 0):,.0f}",
        ])
        if len(budget_rows) > 1:
            budget_table = Table(budget_rows, hAlign="LEFT",
                                 colWidths=[5 * cm, 3 * cm, 4 * cm])
            budget_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2E7D32")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#C9D8CB")),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
            ]))
            story.append(budget_table)

        story.append(PageBreak())
        story.append(Paragraph("Packing List", h2))
        for item in state.get("packing_list") or []:
            story.append(Paragraph(f"• {item}", body))

        story.append(Spacer(1, 0.6 * cm))
        story.append(Paragraph(
            f"<i>Travion · request {state.get('request_id','?')} · "
            f"generated {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}</i>",
            body,
        ))

        doc.build(story)
        return str(target)
    except Exception as exc:
        return f"error: {exc}"


_OUTPUTS_DIR = OUTPUTS_DIR  # re-export for other modules
