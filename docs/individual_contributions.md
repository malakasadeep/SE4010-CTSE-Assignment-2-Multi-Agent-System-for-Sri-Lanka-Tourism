# Travion — Individual Contributions

Proof-of-work per student, mapped to the SE4010 CTSE Assignment 2 rubric.
Each student owns exactly one agent, at least one custom tool with type hints
+ docstrings + error handling, and the test module that validates their own
agent's behaviour.

> **How to fill this in:** each student should replace the `<fill in>`
> placeholders with their own name, student ID, and a short note on the main
> challenge they solved. Everything else — files, tools, tests — is already
> in place and will show up in the git log under each author's commits.

---

## Student 1 — Travion Navigator (Coordinator)

- **Name / Student ID:** `<fill in>`
- **Agent:** [travion/agents/navigator.py](../travion/agents/navigator.py)
- **Custom tool:** [travion/tools/navigator_tools.py](../travion/tools/navigator_tools.py)
  — `validate_sri_lanka_request`
- **Tests:** [tests/test_navigator.py](../tests/test_navigator.py)

### Responsibilities
- Validate the inbound JSON request (destination, dates, budget, group size,
  preferences, regions).
- Reject non-Sri-Lanka destinations and malformed dates.
- Block prompt-injection attempts (regex-based probe rejection).
- Summarise the validated brief with the LLM to seed downstream agents.
- Drive the conditional edge that halts the graph when validation fails.

### Key challenges solved
- `<fill in — e.g. choosing the right set of prompt-injection patterns
  without false-positives on benign preference strings like "learn history">`
- `<fill in>`

### How to run just this student's tests
```bash
pytest tests/test_navigator.py -v
```

---

## Student 2 — Travion Sage (Knowledge / RAG)

- **Name / Student ID:** `<fill in>`
- **Agent:** [travion/agents/sage.py](../travion/agents/sage.py)
- **Custom tools:** [travion/tools/sage_tools.py](../travion/tools/sage_tools.py)
  — `build_travion_vector_store`, `retrieve_sri_lanka_destinations`,
  `summarise_cultural_briefing`
- **Tests:** [tests/test_sage.py](../tests/test_sage.py)

### Responsibilities
- Build and persist a ChromaDB vector store over the 80-destination Sri
  Lanka knowledge base.
- Semantic search + preference/region boost scoring.
- Return full KB records so downstream agents can use coordinates, entrance
  fees, opening hours, etc.
- Aggregate a cultural briefing (etiquette, dress, visa, safety) from the
  retrieved destinations — no LLM hallucination.

### Key challenges solved
- `<fill in — e.g. making retrieval idempotent so the store only rebuilds
  when the KB file changes>`
- `<fill in>`

### How to run just this student's tests
```bash
pytest tests/test_sage.py -v
```

---

## Student 3 — Travion Oracle (Weather / Context)

- **Name / Student ID:** `<fill in>`
- **Agent:** [travion/agents/oracle.py](../travion/agents/oracle.py)
- **Custom tools:** [travion/tools/oracle_tools.py](../travion/tools/oracle_tools.py)
  — `fetch_sri_lanka_weather_forecast`, `classify_weather_suitability`,
  `generate_packing_list`
- **Tests:** [tests/test_oracle.py](../tests/test_oracle.py)

### Responsibilities
- Fetch forecasts from Open-Meteo for every city Sage selected.
- Normalise the Open-Meteo response into a stable daily schema (date,
  temp_max, temp_min, precipitation_mm, wind_max_kmh).
- Classify overall suitability with per-day warnings.
- Generate a deduplicated packing list combining SL baseline items,
  weather-driven extras (umbrella, thermal layer), and preference-driven
  extras (swimwear, modest temple clothing).

### Key challenges solved
- `<fill in — e.g. building a safe fallback when an unknown city name arrives
  so the pipeline never crashes on bad input>`
- `<fill in>`

### How to run just this student's tests
```bash
pytest tests/test_oracle.py -v
```

---

## Student 4 — Travion Architect (Plan Synthesis)

- **Name / Student ID:** `<fill in>`
- **Agent:** [travion/agents/architect.py](../travion/agents/architect.py)
- **Custom tools:** [travion/tools/architect_tools.py](../travion/tools/architect_tools.py)
  — `allocate_travion_budget`, `build_sri_lanka_itinerary`,
  `compile_travion_report_markdown`, `compile_travion_report_pdf`
- **Tests:** [tests/test_architect.py](../tests/test_architect.py)

### Responsibilities
- Allocate budget in USD + LKR across five categories using the Sri
  Lanka-tuned split.
- Build a one-entry-per-day itinerary; bias indoor activities when a day's
  forecast shows >15 mm rain.
- Generate a seven-section Markdown report.
- Produce the final PDF using reportlab Platypus — cover page, destination
  cards, weather table, itinerary, budget, packing list.

### Key challenges solved
- `<fill in — e.g. making the PDF layout robust when cities/days vary>`
- `<fill in>`

### How to run just this student's tests
```bash
pytest tests/test_architect.py -v
```

---

## Shared Deliverables (owned by all four)

- `travion/orchestrator.py` — LangGraph StateGraph assembly + conditional
  routing.
- `travion/state.py` — shared `TravionState` TypedDict.
- `travion/observability/` — JSONL logger + Rich dashboard.
- `tests/conftest.py` — fixtures shared across all student test modules.
- `tests/test_end_to_end.py` — one golden-path integration test.
- `docs/architecture.md` — system architecture narrative.
- `README.md` — project overview, setup, demo instructions.

---

## Commit Attribution

Each student commits their own agent file, tool file, and test file. Running
`git log --author=<name>` on each student will show the individual
contribution trail, which — together with this document — maps cleanly to the
rubric's 20% × 4 individual-contribution rows.
