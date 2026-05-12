# Prices in USD per 1 million tokens
# Source: openrouter.ai/models

PRICES: dict[str, dict[str, float]] = {
    "openai/gpt-4o-mini": {"input": 0.15, "output": 0.60},
    "openai/gpt-4o": {"input": 2.50, "output": 10.00},
    "mistralai/mistral-7b-instruct": {"input": 0.03, "output": 0.055},
    "mistralai/mistral-large": {"input": 2.00, "output": 6.00},
    "anthropic/claude-sonnet-4-5": {"input": 3.00, "output": 15.00},
    "anthropic/claude-3-haiku": {"input": 0.25, "output": 1.25},
    "google/gemma-3-4b-it:free": {"input": 0.0, "output": 0.0},
    "meta-llama/llama-3.2-3b-instruct:free": {"input": 0.0, "output": 0.0},
    "mistralai/mistral-7b-instruct:free": {"input": 0.0, "output": 0.0},
}

DEFAULT_PRICE = {"input": 0.0, "output": 0.0}


def calculate_cost(model: str, input_tokens: int, output_tokens: int) -> float:
    price = PRICES.get(model, DEFAULT_PRICE)
    cost = (input_tokens * price["input"] + output_tokens * price["output"]) / 1_000_000
    return round(cost, 8)
