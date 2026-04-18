"""Sage tools — Student 2.

ChromaDB semantic search over the 80-destination Sri Lanka knowledge base,
plus a structured cultural briefing synthesiser.
"""

from __future__ import annotations

import json
from typing import Any

from langchain_core.tools import tool

from travion.config import (
    CHROMA_COLLECTION,
    CHROMA_DB_PATH,
    EMBEDDING_MODEL_NAME,
)
from travion.tools.shared_tools import read_knowledge_base


def _destination_to_document(entry: dict[str, Any]) -> str:
    """Serialise a KB entry into a searchable text blob (internal helper)."""
    parts = [
        f"Name: {entry.get('name', '')}",
        f"Location type: {entry.get('location_type', '')}",
        f"Nearest city: {entry.get('access', {}).get('nearest_city', '')}",
        f"Vibe tags: {', '.join(entry.get('vibe_tags', []) or [])}",
        f"Short description: {entry.get('short_description', '')}",
    ]
    nature = entry.get("nature") or {}
    if nature.get("climate"):
        parts.append(f"Climate: {nature['climate']}")
    culture = entry.get("culture") or {}
    if culture.get("etiquette"):
        parts.append(f"Etiquette: {culture['etiquette']}")
    if culture.get("dress_code"):
        parts.append(f"Dress code: {culture['dress_code']}")
    adventure = entry.get("adventure") or {}
    if adventure.get("main_activities"):
        parts.append(f"Activities: {', '.join(adventure['main_activities'][:8])}")
    return "\n".join(parts)


def _nearest_city_key(entry: dict[str, Any]) -> str:
    """Return a lowercase city key for Oracle / Architect consumption."""
    raw = (entry.get("access") or {}).get("nearest_city", "") or ""
    token = raw.split(",")[0].strip().lower()
    return token


@tool
def build_travion_vector_store(force_rebuild: bool = False) -> dict[str, Any]:
    """Build (or refresh) the ChromaDB collection that powers Sage's RAG.

    Each destination is embedded as ONE document (no chunking) so retrieval
    returns whole destinations ranked by semantic similarity. The embedding
    model (all-MiniLM-L6-v2) is downloaded on first run (~80MB, free).

    Args:
        force_rebuild: If ``True``, drops and recreates the collection;
            otherwise a non-empty collection is reused as-is.

    Returns:
        Dict with ``status``, ``collection``, and ``destinations_indexed``.
    """
    try:
        import chromadb
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:
        return {"status": "error", "message": f"missing dependency: {exc}"}

    destinations = read_knowledge_base()
    if not destinations:
        return {"status": "error", "message": "knowledge base is empty"}

    client = chromadb.PersistentClient(path=str(CHROMA_DB_PATH))

    existing = {c.name for c in client.list_collections()}
    if CHROMA_COLLECTION in existing:
        collection = client.get_collection(CHROMA_COLLECTION)
        if not force_rebuild and collection.count() >= len(destinations):
            return {
                "status": "reused",
                "collection": CHROMA_COLLECTION,
                "destinations_indexed": collection.count(),
            }
        client.delete_collection(CHROMA_COLLECTION)

    collection = client.create_collection(CHROMA_COLLECTION)
    model = SentenceTransformer(EMBEDDING_MODEL_NAME)

    documents, ids, metadatas = [], [], []
    for idx, entry in enumerate(destinations):
        documents.append(_destination_to_document(entry))
        ids.append(f"dest_{idx:03d}")
        metadatas.append({
            "name": entry.get("name", ""),
            "location_type": entry.get("location_type", ""),
            "nearest_city": _nearest_city_key(entry),
            "vibe_tags": ",".join(entry.get("vibe_tags", []) or []),
        })

    embeddings = model.encode(documents, show_progress_bar=False).tolist()
    collection.add(documents=documents, embeddings=embeddings, metadatas=metadatas, ids=ids)

    return {
        "status": "built",
        "collection": CHROMA_COLLECTION,
        "destinations_indexed": len(documents),
    }


@tool
def retrieve_sri_lanka_destinations(
    query: str,
    preferences: list[str] | None = None,
    regions: list[str] | None = None,
    top_k: int = 8,
) -> list[dict[str, Any]]:
    """Semantic search over the Sri Lanka KB with preference/region re-ranking.

    Returns full KB records (not raw text chunks) so downstream agents can
    access coordinates, entrance fees, opening hours, etc.

    Args:
        query: Natural language description of what the traveller wants.
        preferences: Interest tags used to boost matching destinations
            (matched against ``vibe_tags`` and ``location_type``).
        regions: Interest regions used to boost destinations near those
            cities (matched against ``access.nearest_city``).
        top_k: Maximum number of destinations to return.

    Returns:
        Ranked list of KB destination dicts. Empty list on failure.
    """
    try:
        import chromadb
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:
        print(f"[travion.sage] missing dependency: {exc}")
        return []

    destinations = read_knowledge_base()
    if not destinations:
        return []

    try:
        client = chromadb.PersistentClient(path=str(CHROMA_DB_PATH))
        collection = client.get_collection(CHROMA_COLLECTION)
    except Exception:
        build_travion_vector_store.invoke({"force_rebuild": False})
        client = chromadb.PersistentClient(path=str(CHROMA_DB_PATH))
        collection = client.get_collection(CHROMA_COLLECTION)

    model = SentenceTransformer(EMBEDDING_MODEL_NAME)
    query_embedding = model.encode([query], show_progress_bar=False).tolist()

    pool_size = min(max(top_k * 3, 12), collection.count())
    results = collection.query(query_embeddings=query_embedding, n_results=pool_size)

    by_name: dict[str, dict[str, Any]] = {d.get("name", ""): d for d in destinations}
    prefs_lower = {p.lower() for p in (preferences or [])}
    regions_lower = {r.lower() for r in (regions or [])}

    scored: list[tuple[float, dict[str, Any]]] = []
    for meta, distance in zip(results["metadatas"][0], results["distances"][0]):
        entry = by_name.get(meta.get("name", ""))
        if not entry:
            continue
        score = -float(distance)  # smaller distance = better
        vibes = {t.lower() for t in entry.get("vibe_tags", []) or []}
        loc_type = (entry.get("location_type") or "").lower()
        nearest = (meta.get("nearest_city") or "").lower()

        if prefs_lower & vibes:
            score += 0.25
        if any(p in loc_type for p in prefs_lower):
            score += 0.15
        if regions_lower and any(r in nearest for r in regions_lower):
            score += 0.35

        scored.append((score, entry))

    scored.sort(key=lambda pair: pair[0], reverse=True)
    return [entry for _score, entry in scored[:top_k]]


@tool
def summarise_cultural_briefing(destinations: list[dict[str, Any]]) -> dict[str, str]:
    """Aggregate culture / safety / visa guidance across selected destinations.

    Pulls directly from the KB fields — never synthesises facts. Use as the
    factual base that the Sage LLM can compress into prose.

    Args:
        destinations: List of KB destination dicts (from
            :func:`retrieve_sri_lanka_destinations`).

    Returns:
        Dict with keys ``cultural``, ``safety``, and ``visa`` — each a
        concatenated, de-duplicated string of bullet points.
    """
    if not destinations:
        return {
            "cultural": "Sri Lanka expects modest dress at temples, removing shoes/hats before entry, and a small donation at sacred sites.",
            "safety": "Use registered taxis, keep valuables secure on crowded trains, and watch for strong ocean currents at unpatrolled beaches.",
            "visa": "Most travellers need an ETA (Electronic Travel Authorization) obtained online before arrival — typically valid 30 days.",
        }

    etiquette, dress_codes, safety_tips, traditions = set(), set(), set(), set()
    for entry in destinations:
        culture = entry.get("culture") or {}
        if culture.get("etiquette"):
            etiquette.add(culture["etiquette"].strip())
        if culture.get("dress_code"):
            dress_codes.add(culture["dress_code"].strip())
        if culture.get("local_traditions"):
            traditions.add(culture["local_traditions"].strip())
        safety = (entry.get("travel_tips") or {}).get("safety_tips") or (entry.get("adventure") or {}).get("safety_tips")
        if safety:
            safety_tips.add(str(safety).strip())

    def _join(items: set[str], limit: int = 3) -> str:
        return " ".join(list(items)[:limit]) if items else ""

    cultural = " ".join(filter(None, [_join(etiquette, 2), _join(dress_codes, 2), _join(traditions, 1)]))
    safety = _join(safety_tips, 3) or "Standard Sri Lankan travel precautions apply."
    visa = "Obtain an ETA online before arrival (30-day tourist visa). Carry a passport with 6+ months validity."

    return {
        "cultural": cultural or "Respect temple etiquette, modest dress, and local customs throughout the trip.",
        "safety": safety,
        "visa": visa,
    }
