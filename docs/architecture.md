# Travion — Architecture

This document describes the technical architecture of the Travion Multi-Agent
System (MAS): the agents, their tools, the shared state, the orchestration
layer, and the observability plane. It is written to be paired with the
technical report.

---

## 1. System Overview

Travion decomposes the complex task of Sri Lanka travel planning into four
cooperating specialist agents, each owned by one student. A LangGraph
`StateGraph` orchestrates them sequentially, passing a single shared
`TravionState` TypedDict along every edge.

```
User request
    │
    ▼
┌───────────────┐  halt on invalid
│  Navigator    │──────────────────▶ error summary
└───────┬───────┘
        │ validated
        ▼
┌───────────────┐
│     Sage      │  ChromaDB RAG + cultural briefing
└───────┬───────┘
        ▼
┌───────────────┐
│    Oracle     │  Open-Meteo weather + packing list
└───────┬───────┘
        ▼
┌───────────────┐
│   Architect   │  Itinerary + budget + Markdown + PDF
└───────┬───────┘
        ▼
  outputs/*.md + outputs/*.pdf
```

### 1.1 Why four agents?

The assignment is delivered by a team of four, and the rubric rewards clear
single-owner boundaries for each agent. We consolidated an earlier six-agent
design into four because:

- **Sage** combines RAG + destination enrichment — all destination data lives
  in the local knowledge base so we no longer need a separate API-driven
  destination agent.
- **Architect** combines itinerary + budget + report — these three steps all
  operate on the same consolidated plan state and a single student owning the
  end-to-end output produces a more coherent document.

---

## 2. Agent Responsibilities

### 2.1 Travion Navigator (Student 1 · Coordinator)

- **Goal:** validate the incoming request, reject anything non-Sri-Lanka, and
  block prompt-injection attempts before the pipeline proceeds.
- **Tool:** `validate_sri_lanka_request` — structural + security checks.
- **LLM use:** summarises the validated plan for traceability and primes
  downstream agents with a clean executive brief.
- **Routing:** writes `validated: bool` into state; a conditional edge halts
  the graph if validation fails.

### 2.2 Travion Sage (Student 2 · Knowledge / RAG)

- **Goal:** retrieve the most relevant destinations from the Sri Lanka
  knowledge base for the user's preferences and interest regions, then
  assemble a cultural briefing (etiquette, dress code, visa, safety).
- **Tools:**
  - `build_travion_vector_store` — one-shot ChromaDB build (idempotent)
  - `retrieve_sri_lanka_destinations` — semantic search + preference/region
    boosting
  - `summarise_cultural_briefing` — aggregates etiquette fields across the
    retrieved destinations
- **Hallucination guard:** Sage *only* returns destinations it found in the
  KB — no name is ever invented by the LLM.

### 2.3 Travion Oracle (Student 3 · Weather / Context)

- **Goal:** fetch real forecasts for every city Sage selected, classify the
  overall weather suitability, and generate a Sri Lanka-specific packing list.
- **Tools:**
  - `fetch_sri_lanka_weather_forecast` — Open-Meteo client with normalised
    daily schema and a safe fallback when an unknown city arrives
  - `classify_weather_suitability` — rule-based classifier returning
    `ideal / acceptable / avoid` with per-day warnings
  - `generate_packing_list` — deduplicated list combining baseline SL items,
    weather-derived additions, and preference-derived additions

### 2.4 Travion Architect (Student 4 · Plan Synthesis)

- **Goal:** merge destinations + weather + preferences into a day-by-day
  itinerary, allocate budget in both USD and LKR, and emit the final
  Markdown + PDF report.
- **Tools:**
  - `allocate_travion_budget` — applies the Sri Lanka-tuned split
    (35/20/25/15/5) across `trip_days` and `group_size`
  - `build_sri_lanka_itinerary` — one entry per day, biases indoor activities
    on wet days (>15 mm precipitation)
  - `compile_travion_report_markdown` — seven-section plain-text report
  - `compile_travion_report_pdf` — reportlab Platypus document with cover,
    destinations, weather, itinerary, budget, packing list, cultural briefing

---

## 3. Shared State (`TravionState`)

A single `TypedDict` (with `total=False`) defined in
[travion/state.py](../travion/state.py) carries data between agents.
Namespaced groups make ownership explicit:

- **Request:** `destination`, `travel_dates`, `budget_usd`, `group_size`,
  `home_country`, `preferences`, `interest_regions`, `request_id`
- **Navigator:** `validated`, `validation_errors`, `trip_days`
- **Sage:** `retrieved_destinations`, `cultural_briefing`
- **Oracle:** `weather_by_city`, `weather_suitability`, `packing_list`
- **Architect:** `itinerary`, `budget_allocation`, `total_cost_estimate_usd`,
  `budget_surplus_usd`, `executive_summary`, `report_markdown_path`,
  `report_pdf_path`

Because every update is merged into the same dict, LangGraph guarantees that
later agents never lose earlier context — a major rubric requirement.

---

## 4. Orchestration Flow

`travion/orchestrator.py` builds the graph:

```python
workflow = StateGraph(TravionState)
workflow.add_node("navigator", navigator_agent)
workflow.add_node("sage", sage_agent)
workflow.add_node("oracle", oracle_agent)
workflow.add_node("architect", architect_agent)

workflow.set_entry_point("navigator")
workflow.add_conditional_edges(
    "navigator", route_after_navigator,
    {"continue": "sage", "halt": END},
)
workflow.add_edge("sage", "oracle")
workflow.add_edge("oracle", "architect")
workflow.add_edge("architect", END)
```

Each node receives the current state, invokes its tools, optionally calls the
LLM, and returns a partial dict that LangGraph merges.

---

## 5. Observability Plane

Three complementary layers:

1. **LangSmith** — every agent function is wrapped with `@traceable`,
   producing a hierarchical trace (free tier).
2. **JSONL traces** — `travion/observability/logger.py` appends one line per
   agent to `monitoring/logs/<request_id>.jsonl` with inputs summary, outputs
   summary, duration, and token-count estimates. Machine-readable for
   post-mortem.
3. **Rich terminal dashboard** — `python -m travion.observability.dashboard`
   renders either a live-tailing view or a finished-run summary of the JSONL
   trace.

Additionally, `travion/tools/shared_tools.py::persist_state` writes a snapshot
into SQLite (`data/travion_state.db`) after each agent, giving an auditable
crash-safe record per request.

---

## 6. Security & Robustness

- **Prompt injection:** Navigator's validator rejects payloads matching a
  regex targeting common injection phrases (`ignore previous`, `rm -rf`,
  `<|im_start|>`, …) before the LLM ever sees them.
- **Domain lock-in:** Navigator rejects destinations that don't mention Sri
  Lanka or a covered city — a non-SL request cannot reach Sage.
- **Hallucination guard:** Sage retrieves *only* from the KB; Architect names
  only the destinations Sage already returned.
- **Graceful degradation:** every agent catches Ollama unavailability and
  returns a structured fallback so the pipeline still produces a report.
- **Error channels:** tools return structured `{"error": ...}` dicts instead
  of raising, so agents can surface errors in the final report without
  crashing the graph.

---

## 7. Free-Component Justification

| Concern | Component | Why free works here |
|---|---|---|
| LLM | Ollama + `llama3:8b` | Local, no key, sufficient for structured-output tasks |
| Vector store | ChromaDB (embedded) | No server, persists to `data/chroma_db/` |
| Embeddings | `sentence-transformers/all-MiniLM-L6-v2` | Small, fast, runs on CPU |
| Weather | Open-Meteo | No key; deterministic schema |
| Tracing | LangSmith free tier | Optional — JSONL fallback keeps logging even if disabled |
| PDF | reportlab | Open-source, professional-grade output |

No paid API is on the critical path.

---

## 8. Extensibility

Adding a new agent — say a `Scout` that surfaces live events — only requires:
1. a new file in `travion/agents/`
2. a new tool module in `travion/tools/`
3. wiring one more node + edge in `orchestrator.py`
4. a new `tests/test_scout.py`

The rest of the system (state, logger, dashboard, PDF renderer) handles the
new fields generically as long as they follow the TypedDict convention.
