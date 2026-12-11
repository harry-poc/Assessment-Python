# GhostClear — Senior Python Fix Assessment (30 min)

Multi-currency clearing ledger with holds, tiered fees, FX conversion, settlement batches, journal legs, and an outbox. Planted correctness bugs throughout. Built for **senior engineers**: find and patch, not essay.

## Repository layout

```text
.
├── README.md
├── QUESTIONS.md
├── pyproject.toml
└── src/
    └── ghostclear/
        ├── __init__.py
        ├── __main__.py              # seed + demo fixture
        ├── domain/
        │   ├── __init__.py
        │   └── models.py            # Account, Hold, Transfer, Journal, Outbox
        ├── persistence/
        │   ├── __init__.py
        │   └── storage.py           # in-memory store + indexes
        ├── rules/
        │   ├── __init__.py
        │   ├── limits.py            # limits, ids, notifiers, ranking
        │   └── policies.py          # frozen/closed + cross-border
        ├── pricing/
        │   ├── __init__.py
        │   ├── fees.py              # tiered fee schedules
        │   └── fx.py                # rate table + conversion
        └── services/
            ├── __init__.py
            ├── ledger.py            # holds + queue-transfer
            └── settlement.py        # batch settle + journal
```

Python 3.10+. No third-party runtime deps. Package lives under `src/` (`pyproject.toml` points setuptools there).

## Money flow

1. **Queue** — `LedgerService.queue_transfer` validates policy/limits, applies FX + fee metadata, writes audit/outbox, records a `pending` transfer.
2. **Settle** — `SettlementService.settle_pending` posts pending transfers: debit source (amount + fee), credit destination, append journal, mark `posted`.

Holds reserve `Account.held` and reduce `available` without changing ledger `balance` until consumed or released.

## Candidate instructions

1. **Clock starts at 30 minutes.**
2. Read `QUESTIONS.md`, then patch modules under `src/ghostclear/` in place.
3. Land all **P0** fixes; take **P1** only if P0 is done.
4. Leave a short NOTES blurb (what you fixed / what you’d do next).
5. Do not rewrite the architecture or flatten the package tree. Smallest correct change wins.

## Interviewer signal

In thirty minutes a strong senior usually:

- flips identity checks to value checks where it matters (`is` on ids and hold matching)
- fixes late-binding closures
- deep-copies (or otherwise isolates) audit snapshots
- replaces broken equality-based “duplicates” with a real idempotency rule (`client_key`)
- routes spend checks through **available** funds, not raw balance
- restores held amounts on release
- then, if time remains: policy `or`/`and`, FX inverse rates, shared fee tier mutability, settlement fee/journal/outbox ordering

They name float money and batch atomicity as follow-ups instead of boiling the ocean.

## Reviewer note

Leave the traps in the repo when you send it. The defects *are* the assessment.

---

do not run it.
