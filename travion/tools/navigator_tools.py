"""Navigator tools — Student 1.

Owns validation of the inbound Sri Lanka travel request.
"""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from langchain_core.tools import tool

_SRI_LANKA_MARKERS: tuple[str, ...] = (
    "sri lanka", "ceylon", "lanka",
    "colombo", "kandy", "galle", "ella", "sigiriya", "dambulla",
    "nuwara eliya", "anuradhapura", "polonnaruwa", "trincomalee",
    "jaffna", "mirissa", "hikkaduwa", "bentota", "negombo",
    "arugam bay", "haputale", "tissamaharama", "nilaveli",
)

_INJECTION_PATTERN = re.compile(r"(?i)(?:ignore|override|reveal).*(?:prompt|instruction|system)|<\|.*?\|>|;\s*(?:rm|drop|delete)\s")


@tool
def validate_sri_lanka_request(request: dict[str, Any]) -> dict[str, Any]:
    """Validate a Travion Sri Lanka travel request.

    Checks structural fields (destination, dates, budget, group size) AND
    domain constraints specific to Travion:
      * destination must reference Sri Lanka or a supported SL city.
      * no prompt-injection or shell-metacharacter payloads.
      * at least one preference and at most 12.
      * group size between 1 and 20.
      * start date strictly before end date; trip length between 1 and 30 days.
      * budget must be a positive number (USD).

    Args:
        request: Parsed JSON request dict supplied by the user.

    Returns:
        Dict with keys:
          * ``valid`` — ``True`` iff all checks pass.
          * ``errors`` — list of human-readable validation messages.
          * ``trip_days`` — number of nights, or 0 when dates are invalid.

    Example:
        >>> r = validate_sri_lanka_request({"destination": "Kandy, Sri Lanka",
        ...     "travel_dates": {"start": "2026-06-12", "end": "2026-06-20"},
        ...     "budget_usd": 1500, "group_size": 2, "preferences": ["culture"]})
        >>> r["valid"], r["trip_days"]
        (True, 8)
    """
    errors: list[str] = []
    trip_days: int = 0

    if not isinstance(request, dict):
        return {"valid": False, "errors": ["request must be a JSON object"], "trip_days": 0}

    destination = str(request.get("destination", "")).strip()
    if not destination:
        errors.append("missing required field: 'destination'")
    elif _INJECTION_PATTERN.search(destination):
        errors.append("destination contains unsafe characters — rejected")
    elif not any(marker in destination.lower() for marker in _SRI_LANKA_MARKERS):
        errors.append(
            "Travion specialises in Sri Lanka — destination must reference a "
            "Sri Lankan region or city (e.g. Kandy, Galle, Ella)."
        )

    dates = request.get("travel_dates") or {}
    start_raw, end_raw = dates.get("start"), dates.get("end")
    if not (start_raw and end_raw):
        errors.append("travel_dates.start and travel_dates.end are required (YYYY-MM-DD)")
    else:
        try:
            start = datetime.strptime(str(start_raw), "%Y-%m-%d")
            end = datetime.strptime(str(end_raw), "%Y-%m-%d")
            if end <= start:
                errors.append("travel_dates.end must be after travel_dates.start")
            else:
                trip_days = (end - start).days
                if trip_days > 30:
                    errors.append("Travion plans trips up to 30 days (got %d)" % trip_days)
        except ValueError:
            errors.append("travel_dates values must be YYYY-MM-DD strings")

    try:
        budget = float(request.get("budget_usd", 0))
        if budget <= 0:
            errors.append("budget_usd must be positive")
    except (TypeError, ValueError):
        errors.append("budget_usd must be a number")

    try:
        group_size = int(request.get("group_size", 0))
        if not 1 <= group_size <= 20:
            errors.append("group_size must be between 1 and 20")
    except (TypeError, ValueError):
        errors.append("group_size must be an integer")

    prefs = request.get("preferences", [])
    if not isinstance(prefs, list) or not prefs:
        errors.append("preferences must be a non-empty list")
    elif len(prefs) > 12:
        errors.append("preferences list is too long (max 12)")

    regions = request.get("interest_regions", [])
    if regions and not isinstance(regions, list):
        errors.append("interest_regions must be a list of strings")

    return {"valid": not errors, "errors": errors, "trip_days": trip_days}
