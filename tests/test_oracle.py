"""Tests for Travion Oracle — Student 3.

The live weather fetch is skipped when the network is unavailable; the
classifier and packing list run entirely offline against fixtures.
"""

from __future__ import annotations

from typing import Any

import pytest

from travion.tools.oracle_tools import (
    classify_weather_suitability,
    fetch_sri_lanka_weather_forecast,
    generate_packing_list,
)


def test_classifier_ideal_weather() -> None:
    forecast = {"city": "kandy", "daily": [
        {"date": "2026-06-12", "temp_max": 28, "temp_min": 22, "precipitation_mm": 2, "wind_max_kmh": 10},
        {"date": "2026-06-13", "temp_max": 29, "temp_min": 22, "precipitation_mm": 1, "wind_max_kmh": 12},
    ]}
    result = classify_weather_suitability.invoke({"forecast": forecast})
    assert result["suitability"] == "ideal"
    assert 25 <= result["avg_temp_max"] <= 30
    assert result["warnings"] == []


def test_classifier_avoid_band() -> None:
    forecast = {"city": "kandy", "daily": [
        {"date": "2026-06-12", "temp_max": 36, "temp_min": 24, "precipitation_mm": 40, "wind_max_kmh": 30},
        {"date": "2026-06-13", "temp_max": 37, "temp_min": 24, "precipitation_mm": 45, "wind_max_kmh": 40},
    ]}
    result = classify_weather_suitability.invoke({"forecast": forecast})
    assert result["suitability"] == "avoid"
    assert len(result["warnings"]) >= 2  # both heavy rain and heat


def test_classifier_handles_empty_forecast() -> None:
    result = classify_weather_suitability.invoke({"forecast": {"daily": []}})
    assert result["suitability"] == "unknown"


def test_classifier_flags_individual_days(sample_forecast: dict[str, Any]) -> None:
    result = classify_weather_suitability.invoke({"forecast": sample_forecast})
    assert any("2026-06-16" in w for w in result["warnings"]), \
        "must raise a warning for the 30mm rain day"


def test_packing_list_adds_rain_gear(sample_forecast: dict[str, Any]) -> None:
    items = generate_packing_list.invoke({
        "weather_by_city": {"kandy": sample_forecast},
        "preferences": ["culture"],
    })
    assert "Compact umbrella" in items
    assert "Passport + ETA printout" in items  # baseline present


def test_packing_list_adds_beach_items_for_beach_preference(sample_forecast: dict[str, Any]) -> None:
    items = generate_packing_list.invoke({
        "weather_by_city": {"kandy": sample_forecast},
        "preferences": ["beach"],
    })
    assert "Swimwear" in items
    assert "Flip-flops" in items


def test_packing_list_is_deduplicated(sample_forecast: dict[str, Any]) -> None:
    items = generate_packing_list.invoke({
        "weather_by_city": {"kandy": sample_forecast, "galle": sample_forecast},
        "preferences": ["beach", "temples", "hiking"],
    })
    assert len(items) == len(set(items))


def test_temple_preference_reinforces_modest_clothing(sample_forecast: dict[str, Any]) -> None:
    items = generate_packing_list.invoke({
        "weather_by_city": {"kandy": sample_forecast},
        "preferences": ["temples"],
    })
    assert any("Modest" in item for item in items)


@pytest.mark.network
def test_live_weather_fetch_returns_schema() -> None:
    """Hits Open-Meteo. Skip when network is unavailable."""
    import socket
    try:
        socket.create_connection(("api.open-meteo.com", 443), timeout=3).close()
    except OSError:
        pytest.skip("network unavailable")

    forecast = fetch_sri_lanka_weather_forecast.invoke({
        "city": "kandy", "start_date": "2026-06-12", "end_date": "2026-06-14",
    })
    assert forecast.get("city") == "kandy"
    assert forecast.get("coordinates", {}).get("lat")
    assert forecast.get("daily"), forecast
    first = forecast["daily"][0]
    assert set(first.keys()) >= {"date", "temp_max", "temp_min", "precipitation_mm"}


def test_unknown_city_falls_back_to_default() -> None:
    """Property: unknown input never raises and always resolves to a real SL city."""
    # Use invalid dates to keep the call offline — we only test the resolver.
    forecast = fetch_sri_lanka_weather_forecast.invoke({
        "city": "atlantis", "start_date": "nope", "end_date": "nope",
    })
    assert forecast["city"] in {"kandy", "colombo"}
