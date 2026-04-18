"""Tests for Travion Sage — Student 2.

RAG tests exercise the real ChromaDB + SentenceTransformer stack when
available; otherwise they are skipped. The cultural-briefing synthesiser
is tested offline with static fixtures.
"""

from __future__ import annotations

import json
from typing import Any

import pytest

from travion.tools.sage_tools import (
    build_travion_vector_store,
    retrieve_sri_lanka_destinations,
    summarise_cultural_briefing,
)
from travion.tools.shared_tools import read_knowledge_base

pytest.importorskip("chromadb", reason="chromadb is required for Sage RAG tests")


def _kb_names() -> set[str]:
    return {d.get("name", "") for d in read_knowledge_base()}


@pytest.fixture(scope="module")
def vector_store_built() -> dict[str, Any]:
    result = build_travion_vector_store.invoke({"force_rebuild": False})
    if result.get("status") == "error":
        pytest.skip(f"vector store unavailable: {result.get('message')}")
    return result


def test_vector_store_indexes_whole_kb(vector_store_built: dict[str, Any]) -> None:
    kb = read_knowledge_base()
    assert vector_store_built["destinations_indexed"] == len(kb)


def test_retrieve_returns_only_real_destinations(vector_store_built: dict[str, Any]) -> None:
    """Hallucination guard: Sage never fabricates destinations."""
    results = retrieve_sri_lanka_destinations.invoke({
        "query": "ancient ruins cultural sites", "preferences": ["culture"],
        "regions": ["Sigiriya"], "top_k": 5,
    })
    assert 1 <= len(results) <= 5
    kb_names = _kb_names()
    for entry in results:
        assert entry.get("name") in kb_names, f"hallucinated destination: {entry.get('name')}"


def test_region_filter_boosts_target_cities(vector_store_built: dict[str, Any]) -> None:
    results = retrieve_sri_lanka_destinations.invoke({
        "query": "things to see", "preferences": [],
        "regions": ["Kandy"], "top_k": 8,
    })
    kandy_hits = [r for r in results if "kandy" in ((r.get("access") or {}).get("nearest_city", "").lower())]
    assert kandy_hits, "region filter failed to surface Kandy destinations"


def test_preference_boost_changes_ranking(vector_store_built: dict[str, Any]) -> None:
    nature = retrieve_sri_lanka_destinations.invoke({
        "query": "Sri Lanka highlights", "preferences": ["nature"],
        "regions": [], "top_k": 5,
    })
    culture = retrieve_sri_lanka_destinations.invoke({
        "query": "Sri Lanka highlights", "preferences": ["culture"],
        "regions": [], "top_k": 5,
    })
    assert [d.get("name") for d in nature] != [d.get("name") for d in culture]


def test_cultural_briefing_offline(sample_destinations: list[dict[str, Any]]) -> None:
    briefing = summarise_cultural_briefing.invoke({"destinations": sample_destinations})
    assert set(briefing.keys()) == {"cultural", "safety", "visa"}
    assert "shoes" in briefing["cultural"].lower() or "modest" in briefing["cultural"].lower()
    assert briefing["visa"], "visa guidance must never be empty"


def test_cultural_briefing_fallback_when_empty() -> None:
    briefing = summarise_cultural_briefing.invoke({"destinations": []})
    assert all(briefing.values()), "fallback briefing must never have empty fields"
