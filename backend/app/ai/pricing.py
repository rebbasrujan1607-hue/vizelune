"""Standard short-context prices, in integer nanodollars per token.

Source: OpenAI API pricing, reviewed 2026-12-19. Estimates, not invoices.
"""
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Literal

ModelId = Literal["gpt-6-luna", "gpt-6.1-terra", "gpt-6.2-sol"]
NANOS_PER_USD = 1_000_000_000
MAX_INPUT_TOKENS = 32_000
MAX_OUTPUT_TOKENS = 24_576
PRICE_VALID_THROUGH = date(2027, 1, 18)


def pricing_current():
    return datetime.now(timezone.utc).date() <= PRICE_VALID_THROUGH


@dataclass(frozen=True)
class Price:
    input: int
    cached: int
    write: int
    output: int

    def reserve(self, input_tokens: int, output_tokens: int) -> int:
        return input_tokens * max(self.input, self.cached, self.write) + output_tokens * self.output

    def usage_cost(self, usage) -> int:
        i, o, cached, writes, reasoning = (
            usage.input_tokens, usage.output_tokens, usage.cached_tokens,
            usage.cache_write_tokens, usage.reasoning_tokens,
        )
        if (any(type(n) is not int or n < 0 for n in (i, o, cached, writes, reasoning))
                or cached + writes > i or reasoning > o):
            raise ValueError("Invalid usage")
        short, long = usage.write_30m_tokens, usage.write_12h_tokens
        if short is None and long is None:
            write_cost = writes * self.write
        else:
            if (type(short) is not int or type(long) is not int or min(short, long) < 0
                    or short + long != writes):
                raise ValueError("Invalid cache usage")
            write_cost = short * (self.input * 5 // 4) + long * self.write
        return (i - cached - writes) * self.input + cached * self.cached + write_cost + o * self.output


# Cache writes use the higher 12-hour rate as a conservative estimate.
PRICES: dict[str, Price] = {
    "gpt-6-luna": Price(100, 10, 250, 500),
    "gpt-6.1-terra": Price(1000, 50, 2500, 5000),
    "gpt-6.2-sol": Price(2000, 100, 5000, 10000),
}


def estimate_input(messages: str, schema: str) -> int:
    """Conservative UTF-8 byte proxy plus framing allowance; no network tokenizer."""
    return len(messages.encode("utf-8")) + len(schema.encode("utf-8")) + 4096
