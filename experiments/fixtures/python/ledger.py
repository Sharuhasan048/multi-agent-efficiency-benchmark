"""Ledger engine for multi-file software benchmark."""

from __future__ import annotations

from models import Transaction
from validators import validate_amount, validate_tx_type


class Ledger:
    def __init__(self) -> None:
        self._accounts: set[str] = set()
        self._txs: list[Transaction] = []

    def add_account(self, name: str) -> None:
        clean = name.strip()
        if not clean:
            raise ValueError("Account name cannot be empty")
        self._accounts.add(clean)

    def record(self, tx_id: str, account: str, tx_type: str, amount: float, category: str) -> Transaction:
        if account not in self._accounts:
            raise KeyError(f"Unknown account: {account}")
        amt = validate_amount(amount)
        tt = validate_tx_type(tx_type)
        tx = Transaction(tx_id=tx_id, account=account, tx_type=tt, amount=amt, category=category)
        self._txs.append(tx)
        return tx

    def balance(self, account: str) -> float:
        if account not in self._accounts:
            raise KeyError(f"Unknown account: {account}")
        return round(sum(tx.signed_delta() for tx in self._txs if tx.account == account), 6)

    def transfer(self, tx_prefix: str, src: str, dst: str, amount: float, category: str = "transfer") -> None:
        # BUG: debits src before verifying dst exists (partial mutation!) and doesn't reject src == dst
        self.record(f"{tx_prefix}-out", src, "debit", amount, category)
        self.record(f"{tx_prefix}-in", dst, "credit", amount, category)

    def summary_by_category(self) -> dict[str, float]:
        # BUG: must normalize category keys with strip().lower() so "Food" and " food " merge cleanly
        out: dict[str, float] = {}
        for tx in self._txs:
            out[tx.category] = round(out.get(tx.category, 0.0) + tx.signed_delta(), 6)
        return out
