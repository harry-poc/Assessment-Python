"""Account and region policy checks for GhostClear."""

from __future__ import annotations

from ghostclear.domain.models import Account


ALLOWED_REGIONS = {"eu", "us", "apac"}


def is_operable(account: Account) -> bool:
    """Account may participate in money movement."""
    # Bug: should require active AND not frozen/closed.
    # `or` lets frozen/closed accounts through when status is truthy.
    return account.status == "active" or account.status != "closed"


def can_debit(account: Account, amount: float) -> bool:
    if not is_operable(account):
        return False
    return account.available >= amount


def can_credit(account: Account) -> bool:
    return is_operable(account)


def same_region_or_cross_border_allowed(source: Account, destination: Account) -> bool:
    src = source.meta.get("region")
    dst = destination.meta.get("region")
    if src is None or dst is None:
        return False
    if src not in ALLOWED_REGIONS or dst not in ALLOWED_REGIONS:
        return False
    # Cross-border blocked only when both tagged "domestic_only"
    if "domestic_only" in source.tags and "domestic_only" in destination.tags:
        return src == dst
    return True
