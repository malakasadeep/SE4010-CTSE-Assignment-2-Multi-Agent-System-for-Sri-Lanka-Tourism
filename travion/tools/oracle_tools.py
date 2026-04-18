"""Oracle tools — Student 3.

Open-Meteo forecasts (free, no key) for Sri Lankan cities plus suitability
classification and a context-aware packing list.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

import requests
from langchain_core.tools import tool

from travion.config import DEFAULT_CITY, SRI_LANKA_CITIES

_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"


def _resolve_city(city: str) -> tuple[str, tuple[float, float]]:
    """Return ``(normalised_key, (lat, lon))`` for a requested city name."""
    key = (city or "").strip().lower()
    if key in SRI_LANKA_CITIES:
        return key, SRI_LANKA_CITIES[key]
    for known in SRI_LANKA_CITIES:
        if known in key or key in known:
            return known, SRI_LANKA_CITIES[known]
    return DEFAULT_CITY, SRI_LANKA_CITIES[DEFAULT_CITY]


@tool
def fetch_sri_lanka_weather_forecast(
    city: str,
    start_date: str,
    end_date: str,
) -> dict[str, Any]:
    """Fetch a daily weather forecast for a Sri Lankan city via Open-Meteo.

    Open-Meteo supports past + up to 16 future days. Travion clamps the
    request to that window and returns a uniform schema regardless of the
    original API response shape.

    Args:
        city: Sri Lankan city name (case-insensitive). Unknown inputs fall
            back to the default city (Kandy).
        start_date: Trip start in ``YYYY-MM-DD``.
        end_date: Trip end in ``YYYY-MM-DD``.

    Returns:
        Dict with:
          * ``city`` — normalised lowercase key.
          * ``coordinates`` — ``{"lat": float, "lon": float}``.
          * ``daily`` — list of per-day dicts: ``date``, ``temp_max``,
            ``temp_min``, ``precipitation_mm``, ``wind_max_kmh``,
            ``weather_code``.
          * ``error`` — optional string when the API call failed.
    """
    city_key, (lat, lon) = _resolve_city(city)
    try:
        datetime.strptime(start_date, "%Y-%m-%d")
        datetime.strptime(end_date, "%Y-%m-%d")
    except ValueError:
        return {"city": city_key, "coordinates": {"lat": lat, "lon": lon},
                "daily": [], "error": "invalid date format"}

    params = {
        "latitude": lat,
        "longitude": lon,
        "start_date": start_date,
        "end_date": end_date,
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum,windspeed_10m_max,weathercode",
        "timezone": "Asia/Colombo",
    }
    try:
        response = requests.get(_FORECAST_URL, params=params, timeout=15)
        response.raise_for_status()
        raw = response.json().get("daily", {}) or {}
    except requests.RequestException as exc:
        return {"city": city_key, "coordinates": {"lat": lat, "lon": lon},
                "daily": [], "error": f"Open-Meteo request failed: {exc}"}

    dates = raw.get("time", []) or []
    daily: list[dict[str, Any]] = []
    for idx, day in enumerate(dates):
        def _get(key: str, default: Any = None) -> Any:
            values = raw.get(key, []) or []
            return values[idx] if idx < len(values) else default

        daily.append({
            "date": day,
            "temp_max": _get("temperature_2m_max"),
            "temp_min": _get("temperature_2m_min"),
            "precipitation_mm": _get("precipitation_sum"),
            "wind_max_kmh": _get("windspeed_10m_max"),
            "weather_code": _get("weathercode"),
        })

    return {"city": city_key, "coordinates": {"lat": lat, "lon": lon}, "daily": daily}


@tool
def classify_weather_suitability(forecast: dict[str, Any]) -> dict[str, Any]:
    """Score overall travel suitability from a single-city forecast.

    Scoring bands (based on the daily means across the trip):
      * ``ideal`` — 22–32 °C and precipitation < 8 mm/day
      * ``acceptable`` — 18–34 °C and precipitation < 20 mm/day
      * ``avoid`` — anything outside the acceptable band

    Args:
        forecast: Dict returned by :func:`fetch_sri_lanka_weather_forecast`.

    Returns:
        Dict with ``suitability`` (str), ``avg_temp_max`` (float),
        ``avg_precipitation_mm`` (float), and ``warnings`` (list of human
        readable risk strings — heavy rain days, heat spikes, etc.).
    """
    daily = forecast.get("daily") or []
    if not daily:
        return {"suitability": "unknown", "avg_temp_max": 0.0,
                "avg_precipitation_mm": 0.0, "warnings": ["no forecast data"]}

    temps = [d.get("temp_max") for d in daily if d.get("temp_max") is not None]
    rains = [d.get("precipitation_mm") or 0 for d in daily]

    avg_temp = sum(temps) / len(temps) if temps else 0.0
    avg_rain = sum(rains) / len(rains) if rains else 0.0

    if 22 <= avg_temp <= 32 and avg_rain < 8:
        suitability = "ideal"
    elif 18 <= avg_temp <= 34 and avg_rain < 20:
        suitability = "acceptable"
    else:
        suitability = "avoid"

    warnings: list[str] = []
    city = forecast.get("city", "selected region")
    for day in daily:
        if (day.get("precipitation_mm") or 0) >= 25:
            warnings.append(
                f"Heavy rain expected in {city} on {day.get('date')} "
                f"({day.get('precipitation_mm')} mm)."
            )
        if (day.get("temp_max") or 0) >= 34:
            warnings.append(
                f"Hot day in {city} on {day.get('date')} "
                f"({day.get('temp_max')} °C max)."
            )
        if (day.get("wind_max_kmh") or 0) >= 45:
            warnings.append(
                f"Strong winds in {city} on {day.get('date')} "
                f"({day.get('wind_max_kmh')} km/h)."
            )

    return {
        "suitability": suitability,
        "avg_temp_max": round(avg_temp, 1),
        "avg_precipitation_mm": round(avg_rain, 1),
        "warnings": warnings,
    }


@tool
def generate_packing_list(
    weather_by_city: dict[str, dict[str, Any]],
    preferences: list[str] | None = None,
) -> list[str]:
    """Compose a Sri Lanka-specific packing list from aggregated forecasts.

    Args:
        weather_by_city: Mapping of city name to a forecast dict (as returned
            by :func:`fetch_sri_lanka_weather_forecast`).
        preferences: Traveller interests (tea plantations, beach, hiking,
            safari, temples, ancient ruins…). Drives activity-specific items.

    Returns:
        De-duplicated list of packing recommendations, baseline items first.
    """
    baseline = [
        "Passport + ETA printout", "Travel insurance documents",
        "Universal power adapter (Type D/G)", "Light cotton clothing",
        "Comfortable walking shoes", "Reusable water bottle",
        "Basic medicine kit (oral rehydration salts, paracetamol)",
        "Mosquito repellent (DEET 30%+)", "Sunscreen SPF 50+", "Sunglasses",
    ]

    items: list[str] = list(baseline)
    all_days: list[dict[str, Any]] = []
    for forecast in weather_by_city.values():
        all_days.extend(forecast.get("daily") or [])

    if all_days:
        max_temps = [d.get("temp_max", 28) or 28 for d in all_days]
        rains = [d.get("precipitation_mm", 0) or 0 for d in all_days]
        min_temps = [d.get("temp_min", 22) or 22 for d in all_days]

        if max(max_temps, default=0) >= 32:
            items += ["Wide-brim hat", "Breathable long-sleeve shirt (sun protection)"]
        if min(min_temps, default=30) <= 16:
            items += ["Fleece or warm jacket (hill country evenings)"]
        if sum(rains) / max(len(rains), 1) >= 5 or max(rains, default=0) >= 10:
            items += ["Compact umbrella", "Waterproof jacket", "Quick-dry clothes", "Dry bag for electronics"]

    prefs = {p.lower() for p in (preferences or [])}
    extras: dict[str, list[str]] = {
        "beach": ["Swimwear", "Flip-flops", "Reef-safe sunscreen", "Beach towel"],
        "hiking": ["Hiking shoes with grip", "Trekking socks", "Head torch"],
        "trekking": ["Hiking shoes with grip", "Trekking socks", "Head torch"],
        "safari": ["Neutral-coloured clothing", "Binoculars", "Telephoto camera / phone zoom"],
        "temples": ["Modest long-sleeve top", "Loose trousers or sarong", "Easy slip-on shoes"],
        "ancient ruins": ["Modest long-sleeve top", "Loose trousers or sarong", "Easy slip-on shoes"],
        "tea plantations": ["Light sweater", "Rain shell", "Camera"],
        "nature": ["Insect repellent wipes", "Camera"],
        "culture": ["Small gift from home country (homestay hosts appreciate)"],
        "surf": ["Rashguard", "Reef-safe sunscreen"],
    }
    for pref in prefs:
        items.extend(extras.get(pref, []))

    seen: set[str] = set()
    deduped: list[str] = []
    for item in items:
        if item not in seen:
            deduped.append(item)
            seen.add(item)
    return deduped
