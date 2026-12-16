"""Validate and load the three reconciliation exports."""

import csv
from datetime import date
from pathlib import Path
import re
import sqlite3

FIELDS = {
    "ledger": ("event_id", "payout_id", "currency", "event_type", "amount_minor"),
    "payouts": ("payout_id", "bank_reference", "currency", "expected_on", "reported_minor"),
    "bank": ("bank_reference", "currency", "posted_on", "amount_minor"),
}
CURRENCIES = {"EUR", "GBP", "USD"}
EVENT_TYPES = {"sale", "refund", "fee"}


def parse_date(value: str) -> str:
    parsed = date.fromisoformat(value)
    if parsed.isoformat() != value:
        raise ValueError("expected YYYY-MM-DD")
    return value


def convert(field: str, value: str) -> int | str:
    if field.endswith("_minor"):
        if not re.fullmatch(r"-?[0-9]{1,12}", value):
            raise ValueError("expected an integer amount in minor units (up to 12 digits)")
        return int(value)
    if field.endswith("_on"):
        return parse_date(value)
    if field == "currency":
        if value not in CURRENCIES:
            raise ValueError("expected EUR, GBP or USD")
        return value
    if field == "event_type":
        if value not in EVENT_TYPES:
            raise ValueError("expected sale, refund or fee")
        return value
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", value):
        raise ValueError("expected a 1–64 character alphanumeric identifier")
    return value


def load_inputs(db: sqlite3.Connection, directory: Path) -> None:
    for table, fields in FIELDS.items():
        path = directory / f"{table}.csv"
        placeholders = ", ".join("?" for _ in fields)
        statement = f"INSERT INTO {table} VALUES ({placeholders})"
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.reader(stream, strict=True)
            if next(reader, None) != list(fields):
                raise ValueError(f"{path.name} requires this header: {', '.join(fields)}.")
            for row in reader:
                location = f"{path.name} line {reader.line_num}"
                if len(row) != len(fields):
                    raise ValueError(f"{location}: expected {len(fields)} fields.")
                values = []
                for field, value in zip(fields, row, strict=True):
                    try:
                        values.append(convert(field, value))
                    except ValueError as error:
                        raise ValueError(f"{location}, {field}: {error}.") from error
                if table == "ledger":
                    event_type, amount = values[-2:]
                    if amount == 0 or (amount > 0) != (event_type == "sale"):
                        raise ValueError(f"{location}: sales must be positive and refunds or fees negative.")
                try:
                    db.execute(statement, values)
                except sqlite3.IntegrityError as error:
                    raise ValueError(f"{location}: duplicate identifier or bank reference.") from error


def write_csv(path: Path, fields: tuple[str, ...], rows) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(fields)
        writer.writerows(rows)
