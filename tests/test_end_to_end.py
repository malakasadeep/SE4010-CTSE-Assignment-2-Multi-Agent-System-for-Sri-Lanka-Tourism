"""End-to-end integration test.

Runs the orchestrator end-to-end only when Ollama is reachable, so CI
without a local Ollama server still goes green via ``pytest -m "not live"``.
"""

from __future__ import annotations

import socket

import pytest

from travion.config import OLLAMA_BASE_URL


def _ollama_reachable() -> bool:
    try:
        host = OLLAMA_BASE_URL.split("://", 1)[-1].split(":")[0]
        port = int(OLLAMA_BASE_URL.rsplit(":", 1)[-1].strip("/"))
        socket.create_connection((host, port), timeout=2).close()
        return True
    except (OSError, ValueError):
        return False


@pytest.mark.live
def test_full_pipeline_runs() -> None:
    if not _ollama_reachable():
        pytest.skip(f"Ollama not reachable at {OLLAMA_BASE_URL}")

    from travion.orchestrator import run

    final_state = run("data/sample_request.json")
    assert final_state["validated"] is True
    assert final_state["retrieved_destinations"], "Sage produced no destinations"
    assert final_state["weather_by_city"], "Oracle produced no forecast"
    assert final_state["itinerary"], "Architect produced no itinerary"
    assert final_state["report_markdown_path"], "no markdown report"
    assert final_state["report_pdf_path"], "no pdf report"
