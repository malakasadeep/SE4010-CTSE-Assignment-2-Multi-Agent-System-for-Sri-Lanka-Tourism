"""Unified harness — importable pytest entry for the whole suite.

Run everything except Ollama-only tests:
    pytest tests/

Run only the LLM-as-a-Judge scenarios (requires Ollama):
    pytest tests/ -m llm_judge

Run the full end-to-end pipeline (requires Ollama + network):
    pytest tests/ -m live
"""

from __future__ import annotations


def test_harness_manifest() -> None:
    """Pin the four per-student test modules that make up the harness."""
    modules = [
        "tests.test_navigator",
        "tests.test_sage",
        "tests.test_oracle",
        "tests.test_architect",
        "tests.test_end_to_end",
    ]
    for module in modules:
        __import__(module)
