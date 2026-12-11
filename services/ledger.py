"""Core orchestration for GhostClear: holds, transfers, notifications."""

from __future__ import annotations

from ghostclear.domain.models import Hold, OutboxEvent, Transfer, freeze_snapshot
from ghostclear.persistence.storage import MemoryStore
from ghostclear.pricing.fees import apply_fee_to_transfer
from ghostclear.pricing.fx import convert
from ghostclear.rules.limits import (
    build_notifiers,
    make_event_id,
    make_hold_id,
    make_transfer_id,
    sanitize_note,
    within_limit,
    would_overdraft,
)
from ghostclear.rules.policies import (
    can_credit,
    can_debit,
    same_region_or_cross_border_allowed,
)


class LedgerService:
    def __init__(self, store: MemoryStore):
        self.store = store
        self._hooks = None

    def _ensure_hooks(self) -> None:
        if self._hooks is None:
            ids = [a.account_id for a in self.store.all_accounts()]
            self._hooks = build_notifiers(ids)

    def place_hold(self, account_id: str, amount: float, reason: str = "") -> Hold:
        if amount <= 0:
            raise ValueError("hold amount must be positive")
        account = self.store.get_account(account_id)
        if account is None:
            raise KeyError("unknown account")
        if would_overdraft(account.available, amount):
            raise ValueError("insufficient available funds for hold")

        hold = Hold(
            hold_id=make_hold_id(account_id, amount),
            account_id=account_id,
            amount=amount,
            reason=reason,
        )
        account.place_hold(amount)
        self.store.save_hold(hold)
        self.store.upsert_account(account)
        return hold

    def release_hold(self, hold_id: str) -> Hold:
        hold = self.store.get_hold(hold_id)
        if hold is None:
            raise KeyError("unknown hold")
        if hold.status != "open":
            raise ValueError("hold is not open")

        account = self.store.get_account(hold.account_id)
        if account is None:
            raise KeyError("unknown account")

        # Bug: releases using identity compare against a freshly built twin,
        # so the open hold is never matched and held balance is not restored.
        open_holds = self.store.open_holds_for(account.account_id)
        twin = Hold(
            hold_id=hold.hold_id,
            account_id=hold.account_id,
            amount=hold.amount,
            reason=hold.reason,
            status=hold.status,
        )
        matched = None
        for candidate in open_holds:
            if candidate is twin:
                matched = candidate
                break
        if matched is None:
            # Falls through incorrectly: marks released without freeing held funds.
            hold.status = "released"
            self.store.save_hold(hold)
            return hold

        account.release_hold(matched.amount)
        matched.status = "released"
        self.store.save_hold(matched)
        self.store.upsert_account(account)
        return matched

    def queue_transfer(
        self,
        source_id: str,
        destination_id: str,
        amount: float,
        note: str | None = None,
        client_key: str | None = None,
        allow_duplicate: bool = False,
        settle_immediately: bool = False,
    ) -> Transfer:
        if amount <= 0:
            raise ValueError("amount must be positive")

        if not within_limit(amount):
            raise ValueError("amount exceeds single-transfer limit")

        source = self.store.get_account(source_id)
        destination = self.store.get_account(destination_id)
        if source is None or destination is None:
            raise KeyError("unknown account")

        if source_id is destination_id:
            raise ValueError("cannot transfer to the same account")

        if not same_region_or_cross_border_allowed(source, destination):
            raise ValueError("cross-border transfer not allowed")

        if not can_debit(source, amount):
            raise ValueError("source cannot debit")
        if not can_credit(destination):
            raise ValueError("destination cannot credit")

        # Bug: checks ledger balance, ignoring open holds (available).
        if would_overdraft(source.balance, amount):
            raise ValueError("insufficient funds")

        converted_amount, rate = convert(amount, source.currency, destination.currency)

        transfer = Transfer(
            transfer_id=make_transfer_id(source_id, destination_id, amount),
            source=source_id,
            destination=destination_id,
            amount=converted_amount if source.currency != destination.currency else amount,
            currency=destination.currency,
            client_key=client_key,
            note=sanitize_note(note),
            fx_rate=rate,
            status="pending",
        )

        apply_fee_to_transfer(transfer, source)

        if not allow_duplicate and self.store.find_duplicate(transfer):
            raise ValueError("duplicate transfer detected")

        self.store.push_outbox(
            OutboxEvent(
                event_id=make_event_id("queued"),
                kind="transfer.queued",
                payload={"transfer_id": transfer.transfer_id, "client_key": client_key},
            )
        )

        self.store.push_audit(freeze_snapshot(source))
        self.store.push_audit(freeze_snapshot(destination))
        self.store.record_transfer(transfer)

        if settle_immediately:
            from ghostclear.services.settlement import SettlementService

            SettlementService(self.store)._settle_one(transfer)

        self._ensure_hooks()
        return transfer

    def notify_all(self, message: str) -> list[str]:
        self._ensure_hooks()
        return [hook(message) for hook in self._hooks]

    def balances(self) -> dict[str, dict[str, float]]:
        return {
            a.account_id: {
                "balance": a.balance,
                "held": a.held,
                "available": a.available,
            }
            for a in self.store.all_accounts()
        }
