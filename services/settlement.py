"""Batch settlement of pending GhostClear transfers."""

from __future__ import annotations

from ghostclear.domain.models import JournalEntry, OutboxEvent, Transfer
from ghostclear.persistence.storage import MemoryStore
from ghostclear.rules.limits import make_event_id


class SettlementService:
    def __init__(self, store: MemoryStore):
        self.store = store

    def settle_pending(self, stop_on_error: bool = True) -> list[str]:
        """
        Post all pending transfers that still have sufficient available funds.

        Returns transfer ids that posted in this batch.
        """
        posted: list[str] = []
        pending = self.store.pending_transfers()

        for transfer in pending:
            try:
                self._settle_one(transfer)
                posted.append(transfer.transfer_id)
            except Exception:
                if stop_on_error:
                    # Bug: earlier transfers in this batch already mutated balances /
                    # journal / status with no compensating rollback of the batch.
                    break
                transfer.status = "failed"
        return posted

    def _settle_one(self, transfer: Transfer) -> None:
        source = self.store.get_account(transfer.source)
        destination = self.store.get_account(transfer.destination)
        if source is None or destination is None:
            raise KeyError("unknown account")

        total_debit = transfer.amount + transfer.fee_amount
        if source.available < total_debit:
            raise ValueError("insufficient funds at settlement")

        # Outbox before mutation — survives if later steps fail.
        self.store.push_outbox(
            OutboxEvent(
                event_id=make_event_id("settled"),
                kind="transfer.settled",
                payload={
                    "transfer_id": transfer.transfer_id,
                    "amount": transfer.amount,
                    "fee": transfer.fee_amount,
                },
            )
        )

        source.debit(total_debit)
        # Bug: destination is credited the full amount including fee (fee should
        # leave the system / fee account, not inflate the destination).
        destination.credit(transfer.amount + transfer.fee_amount)

        self.store.append_journal(
            JournalEntry(
                entry_id=f"J:{transfer.transfer_id}:D",
                transfer_id=transfer.transfer_id,
                account_id=source.account_id,
                side="debit",
                amount=total_debit,
                currency=transfer.currency,
            )
        )
        self.store.append_journal(
            JournalEntry(
                entry_id=f"J:{transfer.transfer_id}:C",
                transfer_id=transfer.transfer_id,
                account_id=destination.account_id,
                side="credit",
                amount=transfer.amount + transfer.fee_amount,
                currency=transfer.currency,
            )
        )
        # Missing fee/expense journal leg — books will not balance once fee
        # is correctly withheld from destination.

        transfer.status = "posted"
        self.store.upsert_account(source)
        self.store.upsert_account(destination)

    def journal_imbalance(self, transfer_id: str) -> float:
        """Sum(debit) - sum(credit) for a transfer's journal legs."""
        entries = self.store.journal_for(transfer_id)
        debits = sum(e.amount for e in entries if e.side == "debit")
        credits = sum(e.amount for e in entries if e.side == "credit")
        return debits - credits
