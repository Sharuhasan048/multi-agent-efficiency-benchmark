"""Models for multi-file software benchmark."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Transaction:
    tx_id: str
    account: str
    tx_type: str  # "credit", "debit", "refund"
    amount: float
    category: str

    def signed_delta(self) -> float:
        t = self.tx_type.lower()
        if t == "credit":
            return self.amount
        # BUG: "refund" must also return +self.amount (credit), not -self.amount
        return -self.amount
