"""GhostClear demo entrypoint — used as the assessment fixture."""

from ghostclear.domain.models import Account
from ghostclear.persistence.storage import MemoryStore
from ghostclear.pricing.fees import bump_vip_tier
from ghostclear.rules.limits import rank_accounts
from ghostclear.services.ledger import LedgerService
from ghostclear.services.settlement import SettlementService


def bootstrap() -> LedgerService:
    seed = [
        Account(
            "A1",
            "Ada",
            currency="USD",
            balance=1_000.0,
            tags=["vip"],
            meta={"region": "eu"},
        ),
        Account(
            "A2",
            "Ben",
            currency="USD",
            balance=500.0,
            tags=["standard"],
            meta={"region": "us"},
        ),
        Account(
            "A3",
            "Cara",
            currency="EUR",
            balance=200.0,
            tags=["trial"],
            meta={"region": "eu"},
        ),
        Account(
            "A4",
            "Drew",
            currency="USD",
            balance=50.0,
            status="frozen",
            tags=["standard", "domestic_only"],
            meta={"region": "us"},
        ),
    ]
    store = MemoryStore(seed)
    return LedgerService(store)


def demo() -> None:
    service = bootstrap()
    settlement = SettlementService(service.store)

    # Mutating VIP tiers also mutates standard because of shared tier list.
    bump_vip_tier(up_to=250.0, bps=10)

    hold = service.place_hold("A1", 400.0, reason="card auth")
    service.release_hold(hold.hold_id)

    service.queue_transfer("A1", "A2", 100.0, note="payroll", client_key="ck-1")
    service.queue_transfer("A1", "A2", 100.0, note="payroll-retry", client_key="ck-2")
    service.queue_transfer("A2", "A3", 50.0, note="fx probe")

    posted = settlement.settle_pending(stop_on_error=True)

    print("balances:", service.balances())
    print("posted:", posted)
    print("ranked:", [a.account_id for a in rank_accounts(service.store.all_accounts())])
    print("notices:", service.notify_all("heartbeat"))
    print("audit_len:", len(service.store.audit_trail()))
    print("outbox_len:", len(service.store.outbox()))
    if posted:
        print("journal_imbalance:", settlement.journal_imbalance(posted[0]))


if __name__ == "__main__":
    demo()
