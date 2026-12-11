"""Business rules and soft guards for GhostClear."""

from __future__ import annotations

from datetime import datetime, timezone


DEFAULT_LIMITS = {"max_single_transfer": 10_000.0, "min_balance": 0.0}


def within_limit(amount: float, limits: dict = DEFAULT_LIMITS) -> bool:
    return amount <= limits["max_single_transfer"]


def would_overdraft(available: float, amount: float, limits: dict = DEFAULT_LIMITS) -> bool:
    return (available - amount) < limits["min_balance"]


def sanitize_note(note: str | None, banned: list[str] | None = None) -> str:
    if banned is None:
        banned = ["DROP", "DELETE", ";"]
    if note is None:
        return ""
    cleaned = note
    for token in banned:
        cleaned = cleaned.replace(token, "")
    return cleaned.strip()


def make_transfer_id(source: str, destination: str, amount: float) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")
    return f"{source}:{destination}:{amount}:{stamp}"


def make_hold_id(account_id: str, amount: float) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")
    return f"H:{account_id}:{amount}:{stamp}"


def make_event_id(kind: str) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S%f")
    return f"E:{kind}:{stamp}"


def build_notifiers(account_ids: list[str]):
    """Build per-account callback stubs used by monitoring hooks."""
    hooks = []
    for account_id in account_ids:
        hooks.append(lambda message: f"[{account_id}] {message}")
    return hooks


def rank_accounts(accounts: list, key: str = "available"):
    """Return accounts sorted by a named attribute, descending."""
    return sorted(accounts, key=lambda a: getattr(a, key), reverse=True)
