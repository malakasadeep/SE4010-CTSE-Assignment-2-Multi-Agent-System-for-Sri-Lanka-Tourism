"""Ollama LLM factory.

Single entry point so every agent shares identical decoding settings.
"""

from __future__ import annotations

from langchain_ollama import ChatOllama

from travion.config import (
    OLLAMA_BASE_URL,
    OLLAMA_MODEL,
    OLLAMA_NUM_PREDICT,
    OLLAMA_TEMPERATURE,
)


def get_llm(temperature: float | None = None) -> ChatOllama:
    """Return a configured ChatOllama client.

    Args:
        temperature: Override the default deterministic temperature (0.1).
            Only use this for the Architect's creative executive summary.

    Returns:
        A ChatOllama instance pointing at the local Ollama server.
    """
    return ChatOllama(
        model=OLLAMA_MODEL,
        base_url=OLLAMA_BASE_URL,
        temperature=OLLAMA_TEMPERATURE if temperature is None else temperature,
        num_predict=OLLAMA_NUM_PREDICT,
    )
