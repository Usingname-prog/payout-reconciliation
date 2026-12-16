# Payout Reconciliation

This AI-assisted portfolio project compares transaction ledger activity, payment processor payouts and bank statement entries. Its reports distinguish fully reconciled payouts, transfers still inside the settlement window and discrepancies that need review. The pipeline runs locally with Python and SQLite.

## Example results

The reproducible synthetic snapshot contains 24 payouts. The same run surfaces three unlinked records across two groups. Those records remain outside the payout counts.

| Currency | Processor payouts | Matched | Pending | Review |
| --- | ---: | ---: | ---: | ---: |
| EUR | 16 | 9 | 2 | 5 |
| USD | 8 | 5 | 0 | 3 |
| **Total** | **24** | **14** | **2** | **8** |

The payout `SYN-P-009` appears once even though it has four ledger events and two separate discrepancies. Its ledger total is 200 USD cents below the processor's report and its bank amount is 300 USD cents below the report. The example uses invented transactions and settlement references throughout.

[Snapshot summary](docs/example-summary.json) · [Payout details](docs/example-payouts.csv) · [Unlinked records](docs/example-unlinked.csv)

## Installation and usage

Use Python 3.11 or 3.12 with SQLite 3.37 or later. The project uses Python's standard library and requires no dependency installation. Run from the repository root.

```bash
python -m payout_reconciliation demo --seed 42 --output artifacts/demo
python -m unittest discover -s tests -v
```

The demo writes seeded inputs under `artifacts/demo/inputs/` and the rendered reports under `artifacts/demo/report/`. Replay the snapshot using the same inputs or substitute compatible exports.

```bash
python -m payout_reconciliation run \
  --input artifacts/demo/inputs \
  --as-of 2025-01-28 \
  --output artifacts/replay
```

## Inputs and method

Use the headers below in the listed order. Identifiers are case-sensitive and may contain letters, digits, underscores and hyphens. Dates use YYYY-MM-DD. Values ending in `_minor` are signed integers of up to 12 digits. The supported currencies are EUR, GBP and USD, each with 100 minor units per major unit.

| File | Header | Grain |
| --- | --- | --- |
| `ledger.csv` | `event_id,payout_id,currency,event_type,amount_minor` | One sale, refund or fee per event ID |
| `payouts.csv` | `payout_id,bank_reference,currency,expected_on,reported_minor` | One processor payout per payout ID and bank reference |
| `bank.csv` | `bank_reference,currency,posted_on,amount_minor` | One posted bank entry per bank reference |

The pipeline validates headers, amounts, reference keys, currency codes and dates before generating reports. Sales are positive and fees and refunds are negative. Duplicate keys fail input loading, preventing duplicate bank hits from multiplying payouts. A local database holds the validated snapshot in memory.

The SQL groups ledger rows by payout ID before joining the processor report. The bank comparison uses the exact reference and considers postings through the inclusive `--as-of` date. Currency mismatches suppress amount comparisons for the affected leg. Bank entries that are absent through the expected date plus two calendar days remain pending. Missing entries after that date and entries posted after the deadline are flagged for review. A bank currency or amount mismatch takes precedence over a late-posting flag for the same bank entry.

## Outputs

| File in `report/` | Contents |
| --- | --- |
| `payouts.csv` | One row per processor payout, values from all three sources, signed differences and the outcome of each comparison |
| `unlinked.csv` | Ledger groups without a listed processor payout, and bank entries through the cutoff without a listed reference |
| `summary.json` | Counts by status and currency, issue counts and the number of unlinked records |

A payout is **matched** if both legs agree and the bank posting is on time. A payout is **pending** if the ledger agrees and the bank entry is still within the settlement window. Other discrepancies require **review**. Issue counts are per leg, so a payout can contribute two issues. Totals containing money are reported separately by currency.

## Implementation and limitations

[CSV validation](payout_reconciliation/inputs.py) loads [the schema](payout_reconciliation/sql/schema.sql). [The payout query](payout_reconciliation/sql/reconcile.sql) and [the unlinked-record query](payout_reconciliation/sql/unlinked.sql) feed [the reporting module](payout_reconciliation/report.py). [CI](.github/workflows/tests.yml) runs the unit tests and the full demonstration on both supported Python versions.

The cutoff applies only to bank posting dates. The ledger and processor files must already reflect the desired snapshot. The model assumes one bank entry per reference, a two-calendar-day grace period and exact minor-unit equality. Split settlements, FX conversion, business-day calendars and unidentified references would require different matching rules. All published example values were generated for this project.
