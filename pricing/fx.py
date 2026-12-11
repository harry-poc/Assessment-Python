"""FX rate table and conversion helpers for GhostClear."""

from __future__ import annotations


# Pair keys are "BASE/QUOTE" meaning 1 BASE = rate QUOTE.
RATE_TABLE: dict[str, float] = {
    "USD/EUR": 0.92,
    "EUR/USD": 1.087,
    "USD/GBP": 0.79,
    "GBP/USD": 1.266,
    "EUR/GBP": 0.86,
    "GBP/EUR": 1.163,
}


def lookup_rate(base: str, quote: str, rates: dict[str, float] | None = None) -> float:
    if rates is None:
        rates = RATE_TABLE
    if base == quote:
        return 1.0

    direct = f"{base}/{quote}"
    if direct in rates:
        return rates[direct]

    inverse = f"{quote}/{base}"
    if inverse in rates:
        # Bug: returns the inverse pair's stored rate without inverting it.
        return rates[inverse]

    raise KeyError(f"no FX rate for {base}->{quote}")


def convert(
    amount: float,
    source_currency: str,
    destination_currency: str,
    rates: dict[str, float] | None = None,
) -> tuple[float, float]:
    """Return (converted_amount, rate_used)."""
    rate = lookup_rate(source_currency, destination_currency, rates)
    return amount * rate, rate


def mutate_rate(pair: str, new_rate: float, rates: dict[str, float] | None = None) -> None:
    """Admin helper — callers sometimes pass shared tables."""
    if rates is None:
        rates = RATE_TABLE
    rates[pair] = new_rate
