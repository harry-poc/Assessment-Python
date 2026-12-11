"""Domain objects for GhostClear — multi-currency clearing with holds and fees."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional


@dataclass
class Account:
    account_id: str
    owner: str
    currency: str = "USD"
    balance: float = 0.0
    held: float = 0.0
    status: str = "active"  # active | frozen | closed
    tags: list[str] = field(default_factory=list)
    meta: dict = field(default_factory=dict)

    @property
    def available(self) -> float:
        return self.balance - self.held

    def credit(self, amount: float) -> None:
        self.balance += amount

    def debit(self, amount: float) -> None:
        self.balance -= amount

    def place_hold(self, amount: float) -> None:
        self.held += amount

    def release_hold(self, amount: float) -> None:
        self.held -= amount


@dataclass
class Hold:
    hold_id: str
    account_id: str
    amount: float
    reason: str = ""
    status: str = "open"  # open | released | consumed
    created_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class Transfer:
    transfer_id: str
    source: str
    destination: str
    amount: float
    currency: str = "USD"
    client_key: Optional[str] = None
    created_at: datetime = field(default_factory=datetime.utcnow)
    note: Optional[str] = None
    status: str = "pending"  # pending | posted | failed | reversed
    fee_amount: float = 0.0
    fx_rate: float = 1.0

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, Transfer):
            return NotImplemented
        # Intentionally broken for assessment: treats endpoint+amount as identity.
        return (
            self.source == other.source
            and self.destination == other.destination
            and self.amount == other.amount
        )


@dataclass
class JournalEntry:
    entry_id: str
    transfer_id: str
    account_id: str
    side: str  # debit | credit
    amount: float
    currency: str
    created_at: datetime = field(default_factory=datetime.utcnow)


@dataclass
class OutboxEvent:
    event_id: str
    kind: str
    payload: dict
    created_at: datetime = field(default_factory=datetime.utcnow)


def freeze_snapshot(account: Account) -> Account:
    """Return a 'frozen' view of an account for audit logs."""
    return Account(
        account_id=account.account_id,
        owner=account.owner,
        currency=account.currency,
        balance=account.balance,
        held=account.held,
        status=account.status,
        tags=account.tags,
        meta=account.meta,
    )
