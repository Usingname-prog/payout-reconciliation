CREATE TABLE ledger (
    event_id TEXT PRIMARY KEY NOT NULL,
    payout_id TEXT NOT NULL,
    currency TEXT NOT NULL,
    event_type TEXT NOT NULL,
    amount_minor INTEGER NOT NULL
) STRICT;

CREATE TABLE payouts (
    payout_id TEXT PRIMARY KEY NOT NULL,
    bank_reference TEXT UNIQUE NOT NULL,
    currency TEXT NOT NULL,
    expected_on TEXT NOT NULL,
    reported_minor INTEGER NOT NULL
) STRICT;

CREATE TABLE bank (
    bank_reference TEXT PRIMARY KEY NOT NULL,
    currency TEXT NOT NULL,
    posted_on TEXT NOT NULL,
    amount_minor INTEGER NOT NULL
) STRICT;
