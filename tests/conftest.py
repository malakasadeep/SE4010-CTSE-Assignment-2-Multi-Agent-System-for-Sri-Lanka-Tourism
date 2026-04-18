"""Shared fixtures for the Travion test harness."""

from __future__ import annotations

from typing import Any

import pytest


@pytest.fixture
def valid_request() -> dict[str, Any]:
    """A fully valid Sri Lanka travel request."""
    return {
        "destination": "Sri Lanka — Cultural Triangle & Hill Country",
        "travel_dates": {"start": "2026-06-12", "end": "2026-06-20"},
        "budget_usd": 1500,
        "group_size": 2,
        "home_country": "United Kingdom",
        "preferences": ["culture", "nature", "tea plantations", "ancient ruins"],
        "interest_regions": ["Kandy", "Ella", "Sigiriya"],
    }


@pytest.fixture
def sample_destinations() -> list[dict[str, Any]]:
    """A minimal set of KB-style destinations for unit tests."""
    return [
        {
            "name": "Temple of the Tooth",
            "location_type": "Temple",
            "short_description": "Sacred Buddhist temple in Kandy.",
            "coordinates": "7.2936° N, 80.6413° E",
            "vibe_tags": ["Sacred", "Cultural", "Historic"],
            "access": {"nearest_city": "Kandy, 1 km"},
            "culture": {
                "etiquette": "Remove shoes and cover shoulders before entering.",
                "dress_code": "Modest clothing required.",
            },
            "travel_tips": {"safety_tips": "Keep valuables in a zipped bag in the crowded shrine."},
        },
        {
            "name": "Sigiriya",
            "location_type": "Rock Formation and Archaeological Site",
            "short_description": "Ancient rock fortress with frescoes.",
            "coordinates": "7.9570° N, 80.7603° E",
            "vibe_tags": ["Adventure", "Historic", "Iconic"],
            "access": {"nearest_city": "Dambulla, 17 km"},
            "adventure": {"safety_tips": "Start the climb before 09:00 to avoid heat."},
        },
        {
            "name": "Ella Rock",
            "location_type": "Mountain Range",
            "short_description": "Scenic hike in the hill country.",
            "coordinates": "6.8667° N, 81.0466° E",
            "vibe_tags": ["Adventure", "Nature", "Scenic"],
            "access": {"nearest_city": "Ella, 3 km"},
        },
    ]


@pytest.fixture
def sample_forecast() -> dict[str, Any]:
    """A plausible 8-day Open-Meteo-style forecast for Kandy."""
    return {
        "city": "kandy",
        "coordinates": {"lat": 7.29, "lon": 80.63},
        "daily": [
            {"date": "2026-06-12", "temp_max": 29, "temp_min": 22, "precipitation_mm": 2, "wind_max_kmh": 14, "weather_code": 2},
            {"date": "2026-06-13", "temp_max": 30, "temp_min": 23, "precipitation_mm": 5, "wind_max_kmh": 18, "weather_code": 3},
            {"date": "2026-06-14", "temp_max": 28, "temp_min": 22, "precipitation_mm": 0, "wind_max_kmh": 12, "weather_code": 1},
            {"date": "2026-06-15", "temp_max": 31, "temp_min": 23, "precipitation_mm": 18, "wind_max_kmh": 20, "weather_code": 80},
            {"date": "2026-06-16", "temp_max": 32, "temp_min": 24, "precipitation_mm": 30, "wind_max_kmh": 26, "weather_code": 95},
            {"date": "2026-06-17", "temp_max": 29, "temp_min": 22, "precipitation_mm": 3, "wind_max_kmh": 15, "weather_code": 2},
            {"date": "2026-06-18", "temp_max": 30, "temp_min": 22, "precipitation_mm": 1, "wind_max_kmh": 11, "weather_code": 1},
            {"date": "2026-06-19", "temp_max": 29, "temp_min": 22, "precipitation_mm": 2, "wind_max_kmh": 13, "weather_code": 2},
        ],
    }


@pytest.fixture
def complete_state(valid_request: dict[str, Any],
                   sample_destinations: list[dict[str, Any]],
                   sample_forecast: dict[str, Any]) -> dict[str, Any]:
    """A fully populated TravionState for Architect-level tests."""
    return {
        **valid_request,
        "request_id": "testrun1",
        "validated": True,
        "trip_days": 8,
        "retrieved_destinations": sample_destinations,
        "cultural_briefing": "Respect temple etiquette; Kandy ceremonies occur most evenings.",
        "safety_notes": "Watch valuables on trains; keep water intake high.",
        "visa_tips": "Apply for ETA online before departure.",
        "weather_by_city": {"kandy": sample_forecast},
        "weather_suitability": "acceptable",
        "weather_warnings": ["Heavy rain expected in kandy on 2026-06-16 (30 mm)."],
        "packing_list": ["Compact umbrella", "Light cotton clothing"],
    }
