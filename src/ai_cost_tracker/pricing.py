"""Model prices in USD per 1,000 tokens."""

from __future__ import annotations

DEFAULT_PRICES = {
    "gpt-4o-mini": {"input": 0.00015, "output": 0.0006},
    "gpt-4o": {"input": 0.0025, "output": 0.01},
    "gpt-4.1-mini": {"input": 0.0004, "output": 0.0016},
    "claude-sonnet-4": {"input": 0.003, "output": 0.015},
}
FALLBACK = {"input": 0.001, "output": 0.003}


def estimate_cost(model, prompt_tokens, completion_tokens, prices=None):
    p = (prices or DEFAULT_PRICES).get(model, FALLBACK)
    return (prompt_tokens * p["input"] + completion_tokens * p["output"]) / 1000
