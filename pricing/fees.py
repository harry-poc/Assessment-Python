"""Fee schedules for GhostClear transfers."""

from __future__ import annotations

from ghostclear.domain.models import Account, Transfer


# Bug: nested mutable list shared across schedule entries via fromkeys-style reuse.
_SHARED_TIERS = [{"up_to": 100.0, "bps": 50}, {"up_to": None, "bps": 25}]

FEE_SCHEDULE: dict[str, list[dict]] = {
    "standard": _SHARED_TIERS,
    "vip": _SHARED_TIERS,
    "trial": [{"up_to": 50.0, "bps": 100}, {"up_to": None, "bps": 75}],
}


def _tier_for(amount: float, tiers: list[dict]) -> dict:
    for tier in tiers:
        up_to = tier["up_to"]
        if up_to is None or amount <= up_to:
            return tier
    return tiers[-1]


def fee_bps_for(account: Account, amount: float, schedule: dict | None = None) -> int:
    if schedule is None:
        schedule = FEE_SCHEDULE
    plan = "standard"
    if "vip" in account.tags:
        plan = "vip"
    elif "trial" in account.tags:
        plan = "trial"
    tier = _tier_for(amount, schedule[plan])
    return int(tier["bps"])


def calculate_fee(account: Account, amount: float, schedule: dict | None = None) -> float:
    bps = fee_bps_for(account, amount, schedule)
    # integer-ish money bug surface: float bps math
    return amount * bps / 10_000.0


def apply_fee_to_transfer(transfer: Transfer, payer: Account, schedule: dict | None = None) -> float:
    """Compute and attach fee. Returns fee amount charged to payer."""
    fee = calculate_fee(payer, transfer.amount, schedule)
    transfer.fee_amount = fee
    return fee


def bump_vip_tier(up_to: float, bps: int, schedule: dict | None = None) -> None:
    """Mutates VIP schedule in place — also corrupts standard if they share tiers."""
    if schedule is None:
        schedule = FEE_SCHEDULE
    schedule["vip"][0] = {"up_to": up_to, "bps": bps}
