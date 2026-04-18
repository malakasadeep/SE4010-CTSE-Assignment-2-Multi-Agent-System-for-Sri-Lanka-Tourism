"""Central configuration for Travion.

Keeps paths, model identifiers, Sri Lanka constants, and budget ratios
in one place so agents and tools never hard-code values.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# ── Paths (absolute, anchored to the repo root) ────────────────────────────
ROOT_DIR: Path = Path(__file__).resolve().parent.parent
DATA_DIR: Path = ROOT_DIR / "data"
OUTPUTS_DIR: Path = ROOT_DIR / "outputs"
LOGS_DIR: Path = ROOT_DIR / "monitoring" / "logs"
KNOWLEDGE_BASE_DIR: Path = ROOT_DIR / "knowledge_base" / "docs"
KNOWLEDGE_BASE_FILE: Path = KNOWLEDGE_BASE_DIR / "sri_lanka_knowledge_base.json"
IMAGE_METADATA_FILE: Path = KNOWLEDGE_BASE_DIR / "image_knowledge" / "metadata.json"

SQLITE_DB_PATH: Path = Path(os.getenv("SQLITE_DB_PATH", str(DATA_DIR / "travion_state.db")))
CHROMA_DB_PATH: Path = Path(os.getenv("CHROMA_DB_PATH", str(DATA_DIR / "chroma_db")))

for _d in (DATA_DIR, OUTPUTS_DIR, LOGS_DIR):
    _d.mkdir(parents=True, exist_ok=True)

# ── LLM (Ollama) ────────────────────────────────────────────────────────────
OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "llama3:8b")
OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
OLLAMA_TEMPERATURE: float = 0.1
OLLAMA_NUM_PREDICT: int = 1024

# ── Embeddings (RAG) ────────────────────────────────────────────────────────
EMBEDDING_MODEL_NAME: str = "all-MiniLM-L6-v2"
CHROMA_COLLECTION: str = "travion_sri_lanka_kb"

# ── Sri Lanka — supported cities + coordinates (for Open-Meteo) ─────────────
# Only cities covered by the knowledge base. Oracle clamps everything here.
SRI_LANKA_CITIES: dict[str, tuple[float, float]] = {
    "colombo": (6.9271, 79.8612),
    "kandy": (7.2906, 80.6337),
    "galle": (6.0535, 80.2210),
    "ella": (6.8667, 81.0466),
    "nuwara eliya": (6.9497, 80.7891),
    "sigiriya": (7.9570, 80.7603),
    "dambulla": (7.8675, 80.6519),
    "anuradhapura": (8.3114, 80.4037),
    "polonnaruwa": (7.9403, 81.0188),
    "trincomalee": (8.5874, 81.2152),
    "nilaveli": (8.7000, 81.1833),
    "jaffna": (9.6615, 80.0255),
    "matara": (5.9485, 80.5353),
    "mirissa": (5.9484, 80.4570),
    "hikkaduwa": (6.1388, 80.1017),
    "bentota": (6.4260, 80.0005),
    "negombo": (7.2083, 79.8358),
    "arugam bay": (6.8407, 81.8366),
    "haputale": (6.7683, 80.9608),
    "tissamaharama": (6.2770, 81.2871),
    "koslanda": (6.7400, 81.0336),
    "badulla": (6.9934, 81.0550),
    "weligama": (5.9745, 80.4296),
}

DEFAULT_CITY: str = "kandy"  # fallback when Sage returns no geo-resolvable destinations

# ── Budget split (Sri Lanka-tuned) ──────────────────────────────────────────
# SL accommodation+food is relatively cheap; activities (safari, cultural fees,
# train tickets, guides) take a larger slice than in a typical global split.
BUDGET_SPLIT: dict[str, float] = {
    "accommodation": 0.35,
    "food": 0.20,
    "activities": 0.25,
    "transport": 0.15,
    "miscellaneous": 0.05,
}

USD_TO_LKR: float = 320.0  # static fallback; real-time rate optional for a v2

# ── LangSmith observability ─────────────────────────────────────────────────
LANGCHAIN_TRACING_V2: bool = os.getenv("LANGCHAIN_TRACING_V2", "false").lower() == "true"
LANGCHAIN_PROJECT: str = os.getenv("LANGCHAIN_PROJECT", "travion")

# ── Agent identities ────────────────────────────────────────────────────────
AGENT_NAMES: dict[str, str] = {
    "navigator": "Travion Navigator",
    "sage": "Travion Sage",
    "oracle": "Travion Oracle",
    "architect": "Travion Architect",
}

AGENT_ICONS: dict[str, str] = {
    "navigator": "🧭",
    "sage": "📚",
    "oracle": "🌦",
    "architect": "📐",
}
