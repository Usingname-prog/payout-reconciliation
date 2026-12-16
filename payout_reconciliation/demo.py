"""Generate synthetic exports with exact matches and operational exceptions."""

from datetime import date, timedelta
from pathlib import Path
from random import Random

from .inputs import FIELDS, write_csv

DEMO_AS_OF = "2025-01-28"


def generate(directory: Path, seed: int) -> None:
    rng = Random(seed)
    ledger = []
    payouts = []
    bank = []
    for index in range(1, 25):
        payout_id = f"SYN-P-{index:03d}"
        bank_reference = f"SYN-B-{index:03d}"
        currency = "USD" if index % 3 == 0 else "EUR"
        other_currency = "EUR" if currency == "USD" else "USD"
        expected = date(2025, 1, 5) + timedelta(days=index % 12)
        if index in (8, 11):
            expected = date(2025, 1, 28 if index == 8 else 26)

        first = rng.randrange(3_000, 32_000)
        second = rng.randrange(1_000, 8_000)
        refund = -rng.randrange(100, 700)
        fee = -rng.randrange(50, 600)
        net = first + second + refund + fee
        reported = net + {1: 37, 9: 200}.get(index, 0)
        bank_amount = reported + {2: -125, 9: -300}.get(index, 0)

        if index != 5:
            for position, (kind, amount) in enumerate(
                (("sale", first), ("sale", second), ("refund", refund), ("fee", fee)), 1
            ):
                event_currency = other_currency if index == 6 and kind == "fee" else currency
                ledger.append((f"SYN-E-{index:03d}-{position}", payout_id, event_currency, kind, amount))
        payouts.append((payout_id, bank_reference, currency, expected.isoformat(), reported))
        if index not in (3, 11):
            delay = {7: 3, 10: 2}.get(index, 1)
            posted = (expected + timedelta(days=delay)).isoformat()
            bank.append((bank_reference, other_currency if index == 4 else currency, posted, bank_amount))

    ledger.extend((
        ("SYN-E-ORPHAN-1", "SYN-P-UNLINKED", "EUR", "sale", 1_200),
        ("SYN-E-ORPHAN-2", "SYN-P-UNLINKED", "EUR", "fee", -40),
    ))
    bank.extend((
        ("SYN-B-UNLINKED", "USD", "2025-01-15", 4_500),
        ("SYN-B-FUTURE", "EUR", "2025-01-29", 6_000),
    ))
    directory.mkdir(parents=True, exist_ok=True)
    for table, rows in (("ledger", ledger), ("payouts", payouts), ("bank", bank)):
        write_csv(directory / f"{table}.csv", FIELDS[table], rows)
