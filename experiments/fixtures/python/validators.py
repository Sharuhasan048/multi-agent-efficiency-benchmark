"""Validators for multi-file software benchmark."""

from __future__ import annotations

ALLOWED_TYPES = frozenset({"credit", "debit", "refund"})


def validate_amount(amount: float) -> float:
    # BUG: must reject bool, non-numeric, NaN, Inf, and <= 0 amounts with ValueError
    return float(amount)


def validate_tx_type(tx_type: str) -> str:
    norm = str(tx_type).strip().lower()
    if norm not in ALLOWED_TYPES:
        raise ValueError(f"Unsupported tx_type: {tx_type!r}")
    return norm
