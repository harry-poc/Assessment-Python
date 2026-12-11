"""In-memory persistence for GhostClear."""

from __future__ import annotations

from copy import copy
from typing import Iterable

from ghostclear.domain.models import Account, Hold, JournalEntry, OutboxEvent, Transfer


class MemoryStore:
    def __init__(self, seed_accounts: Iterable[Account] | None = None):
        self._accounts: dict[str, Account] = {}
        self._transfers: list[Transfer] = []
        self._holds: dict[str, Hold] = {}
        self._journal: list[JournalEntry] = []
        self._outbox: list[OutboxEvent] = []
        self._audit: list[Account] = []
        self._client_keys: dict[str, str] = {}  # client_key -> transfer_id

        if seed_accounts is None:
            seed_accounts = []
        for account in seed_accounts:
            self._accounts[account.account_id] = account

    def get_account(self, account_id: str) -> Account | None:
        return self._accounts.get(account_id)

    def upsert_account(self, account: Account) -> None:
        self._accounts[account.account_id] = account

    def all_accounts(self) -> list[Account]:
        return list(self._accounts.values())

    def record_transfer(self, transfer: Transfer) -> None:
        self._transfers.append(transfer)
        if transfer.client_key:
            self._client_keys[transfer.client_key] = transfer.transfer_id

    def get_transfer(self, transfer_id: str) -> Transfer | None:
        for transfer in self._transfers:
            if transfer.transfer_id == transfer_id:
                return transfer
        return None

    def pending_transfers(self) -> list[Transfer]:
        return [t for t in self._transfers if t.status == "pending"]

    def transfers_for(self, account_id: str) -> list[Transfer]:
        return [
            t
            for t in self._transfers
            if t.source == account_id or t.destination == account_id
        ]

    def find_duplicate(self, transfer: Transfer) -> Transfer | None:
        if transfer.client_key and transfer.client_key in self._client_keys:
            existing_id = self._client_keys[transfer.client_key]
            return self.get_transfer(existing_id)

        for existing in self._transfers:
            if existing == transfer:
                return existing
        return None

    def save_hold(self, hold: Hold) -> None:
        self._holds[hold.hold_id] = hold

    def get_hold(self, hold_id: str) -> Hold | None:
        return self._holds.get(hold_id)

    def open_holds_for(self, account_id: str) -> list[Hold]:
        return [
            h
            for h in self._holds.values()
            if h.account_id == account_id and h.status == "open"
        ]

    def append_journal(self, entry: JournalEntry) -> None:
        self._journal.append(entry)

    def journal_for(self, transfer_id: str) -> list[JournalEntry]:
        return [e for e in self._journal if e.transfer_id == transfer_id]

    def push_outbox(self, event: OutboxEvent) -> None:
        self._outbox.append(event)

    def outbox(self) -> list[OutboxEvent]:
        return list(self._outbox)

    def push_audit(self, account: Account) -> None:
        self._audit.append(copy(account))

    def audit_trail(self) -> list[Account]:
        return self._audit
