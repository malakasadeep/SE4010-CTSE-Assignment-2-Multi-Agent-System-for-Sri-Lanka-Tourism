# Travion — Advanced AI Travel Planner

**SE4010 CTSE Assignment 2 · Multi-Agent System for Sri Lanka Tourism**

Travion is a locally-hosted Multi-Agent System that turns a one-page JSON
request into a polished, research-grade Sri Lanka travel plan — delivered as
both Markdown and a styled PDF. Four specialised agents collaborate through a
LangGraph `StateGraph`, backed entirely by open-source components and a local
Ollama SLM. Zero paid APIs.

---

## Agent Architecture

```
        User Request (JSON)
                │
                ▼
   ┌─────────────────────────────┐
   │ 🧭 Travion Navigator (S1)   │  Validates request, rejects non-SL trips,
   │                             │  blocks prompt-injection, halts on errors
   └──────────────┬──────────────┘
                  │ (validated)
                  ▼
   ┌─────────────────────────────┐
   │ 📚 Travion Sage (S2)        │  ChromaDB RAG over 80-destination SL
   │                             │  knowledge base + cultural briefing
   └──────────────┬──────────────┘
                  ▼
   ┌─────────────────────────────┐
   │ 🌦 Travion Oracle (S3)      │  Open-Meteo forecasts per city,
   │                             │  suitability classifier, packing list
   └──────────────┬──────────────┘
                  ▼
   ┌─────────────────────────────┐
   │ 📐 Travion Architect (S4)   │  Day-by-day itinerary + LKR/USD budget
   │                             │  + Markdown & PDF report
   └──────────────┬──────────────┘
                  ▼
       outputs/travion_plan_<id>.md
       outputs/travion_plan_<id>.pdf
```

Every edge passes a single shared `TravionState` TypedDict — LangGraph
guarantees no context is lost between agents. Navigator's conditional route
halts the pipeline early if the request is invalid.

---

## Per-Student Contribution Map

| # | Student owns | Agent | Tool | Tests |
|---|---|---|---|---|
| 1 | Coordinator | `travion/agents/navigator.py` | `validate_sri_lanka_request` | `tests/test_navigator.py` |
| 2 | Knowledge / RAG | `travion/agents/sage.py` | `retrieve_sri_lanka_destinations` + `summarise_cultural_briefing` | `tests/test_sage.py` |
| 3 | Weather / Context | `travion/agents/oracle.py` | `fetch_sri_lanka_weather_forecast` + `classify_weather_suitability` + `generate_packing_list` | `tests/test_oracle.py` |
| 4 | Itinerary / Report | `travion/agents/architect.py` | `allocate_travion_budget` + `build_sri_lanka_itinerary` + `compile_travion_report_pdf` | `tests/test_architect.py` |

See [docs/individual_contributions.md](docs/individual_contributions.md) for
per-student proof-of-work detail.

---

## Tech Stack

| Layer | Component |
|---|---|
| Orchestration | LangGraph `StateGraph` |
| LLM | `llama3:8b` via Ollama (local, CPU/GPU) |
| RAG | ChromaDB + `sentence-transformers/all-MiniLM-L6-v2` |
| Weather | Open-Meteo (no key, free) |
| Persistence | SQLite (`data/travion_state.db`) |
| Report | reportlab (PDF) + Markdown |
| Observability | LangSmith `@traceable` · JSONL traces · Rich dashboard |
| Testing | pytest + `llm_judge` / `live` / `network` markers |

---

## Setup

```bash
# 1. Install Ollama and pull the model
ollama pull llama3:8b

# 2. Install Python deps
pip install -r requirements.txt

# 3. Copy env template (edit LANGCHAIN_API_KEY if using LangSmith)
cp .env.example .env
```

The knowledge base (`knowledge_base/docs/sri_lanka_knowledge_base.json` — 80
destinations) and sample request (`data/sample_request.json`) ship with the
repo; no extra data download needed.

---

## Running Travion

```bash
# One-shot plan
python main.py data/sample_request.json

# Custom request
python main.py path/to/your_request.json
```

Outputs are written to `outputs/` and per-request JSONL traces to
`monitoring/logs/<request_id>.jsonl`.

### Live dashboard

```bash
# In a second terminal:
python -m travion.observability.dashboard --live

# Or inspect a finished run:
python -m travion.observability.dashboard <request_id>
```

---

## Running the Tests

```bash
# Full unit + integration suite (offline)
pytest tests/ -v

# LLM-as-a-Judge scenarios (requires Ollama)
pytest tests/ -v -m llm_judge

# End-to-end pipeline (requires Ollama + network)
pytest tests/ -v -m live
```

Markers are declared in `pytest.ini`. The harness in
`tests/test_harness.py` pins the four per-student modules so each contribution
is always exercised.

---

## Sample Request

```json
{
  "destination": "Sri Lanka — Cultural Triangle & Hill Country",
  "travel_dates": { "start": "2026-06-12", "end": "2026-06-20" },
  "budget_usd": 1500,
  "group_size": 2,
  "home_country": "United Kingdom",
  "preferences": ["culture", "nature", "tea plantations", "ancient ruins", "vegetarian food"],
  "interest_regions": ["Kandy", "Sigiriya", "Ella", "Nuwara Eliya", "Galle"]
}
```

`interest_regions` narrows Sage's RAG search and tells Oracle which cities to
fetch weather for.

---

## Repository Layout

```
travel_mas/
├── travion/                        # Main package
│   ├── agents/                     # Navigator · Sage · Oracle · Architect
│   ├── tools/                      # Per-agent tools + shared helpers
│   ├── observability/              # JSONL logger + Rich dashboard
│   ├── config.py · state.py · llm.py · orchestrator.py
├── knowledge_base/docs/            # 80 SL destinations + 240 images
├── data/sample_request.json        # Demo input
├── outputs/                        # Generated .md + .pdf
├── monitoring/logs/                # JSONL traces per request_id
├── tests/                          # Unified harness + per-student tests
├── docs/                           # architecture.md · individual_contributions.md
├── main.py                         # CLI entry point
└── requirements.txt
```

---

## Free APIs / Services Used

- **Ollama** — local LLM runtime (no key)
- **Open-Meteo** — weather forecasts (no key)
- **LangSmith** — optional tracing (free tier)
- **ChromaDB** — embedded vector store (no server)
- **sentence-transformers** — local embedding model (no key)

No paid keys required for any part of the pipeline.
