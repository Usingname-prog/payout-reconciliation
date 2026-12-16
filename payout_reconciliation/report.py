"""Compare reports at payout grain and count exceptions per currency."""

from collections import Counter, defaultdict
from contextlib import closing
import json
from pathlib import Path
import sqlite3

from .inputs import load_inputs, parse_date, write_csv

SQL = Path(__file__).with_name("sql")


def query(db: sqlite3.Connection, filename: str, as_of: str) -> tuple[tuple[str, ...], list[dict]]:
    cursor = db.execute((SQL / filename).read_text(encoding="utf-8"), {"as_of": as_of})
    fields = tuple(description[0] for description in cursor.description)
    return fields, [dict(row) for row in cursor]


def summarize(payouts: list[dict], unlinked: list[dict], as_of: str) -> dict:
    by_currency = defaultdict(lambda: Counter(payouts=0, matched=0, pending=0, review=0, reported_minor=0))
    issues = Counter()
    for row in payouts:
        currency = by_currency[row["currency"]]
        currency["payouts"] += 1
        currency[row["status"]] += 1
        currency["reported_minor"] += row["reported_minor"]
        issues.update(row[field] for field in ("ledger_issue", "bank_issue") if row[field] is not None)
    return {
        "as_of": as_of,
        "payouts": len(payouts),
        "statuses": {status: sum(row["status"] == status for row in payouts)
                     for status in ("matched", "pending", "review")},
        "by_currency": {key: dict(value) for key, value in sorted(by_currency.items())},
        "issues": dict(sorted(issues.items())),
        "unlinked_groups": len(unlinked),
        "unlinked_records": sum(row["record_count"] for row in unlinked),
    }


def reconcile(directory: Path, output: Path, as_of: str) -> dict:
    parse_date(as_of)
    if directory.resolve() == output.resolve():
        raise ValueError("The report directory must differ from the input directory.")
    with closing(sqlite3.connect(":memory:")) as db:
        db.row_factory = sqlite3.Row
        db.executescript((SQL / "schema.sql").read_text(encoding="utf-8"))
        with db:
            load_inputs(db, directory)
        payout_fields, payouts = query(db, "reconcile.sql", as_of)
        unlinked_fields, unlinked = query(db, "unlinked.sql", as_of)

    summary = summarize(payouts, unlinked, as_of)
    output.mkdir(parents=True, exist_ok=True)
    write_csv(output / "payouts.csv", payout_fields, ([row[key] for key in payout_fields] for row in payouts))
    write_csv(output / "unlinked.csv", unlinked_fields, ([row[key] for key in unlinked_fields] for row in unlinked))
    (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary
