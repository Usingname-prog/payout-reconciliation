WITH ledger_totals AS (
    SELECT payout_id,
           count(*) AS event_count,
           min(currency) AS first_currency,
           max(currency) AS last_currency,
           sum(amount_minor) AS net_minor
    FROM ledger
    GROUP BY payout_id
), evidence AS (
    SELECT p.payout_id, p.bank_reference, p.currency, p.expected_on,
           date(p.expected_on, '+2 days') AS bank_deadline,
           p.reported_minor,
           coalesce(l.event_count, 0) AS ledger_event_count,
           CASE WHEN l.first_currency = p.currency AND l.last_currency = p.currency
                THEN l.net_minor END AS ledger_net_minor,
           b.posted_on AS bank_posted_on,
           b.currency AS bank_currency,
           b.amount_minor AS bank_amount_minor,
           CASE WHEN l.payout_id IS NULL THEN 'missing_ledger'
                WHEN l.first_currency <> p.currency OR l.last_currency <> p.currency
                     THEN 'ledger_currency_mismatch'
                WHEN l.net_minor <> p.reported_minor THEN 'ledger_amount_mismatch'
           END AS ledger_issue,
           CASE WHEN b.bank_reference IS NULL AND :as_of <= date(p.expected_on, '+2 days')
                     THEN 'pending_bank'
                WHEN b.bank_reference IS NULL THEN 'missing_bank'
                WHEN b.currency <> p.currency THEN 'bank_currency_mismatch'
                WHEN b.amount_minor <> p.reported_minor THEN 'bank_amount_mismatch'
                WHEN b.posted_on > date(p.expected_on, '+2 days') THEN 'late_bank'
           END AS bank_issue
    FROM payouts p
    LEFT JOIN ledger_totals l USING (payout_id)
    LEFT JOIN bank b ON b.bank_reference = p.bank_reference AND b.posted_on <= :as_of
)
SELECT *,
       ledger_net_minor - reported_minor AS ledger_minus_reported_minor,
       CASE WHEN bank_currency = currency
            THEN bank_amount_minor - reported_minor END AS bank_minus_reported_minor,
       CASE WHEN ledger_issue IS NOT NULL OR (bank_issue IS NOT NULL AND bank_issue <> 'pending_bank') THEN 'review'
            WHEN bank_issue = 'pending_bank' THEN 'pending'
            ELSE 'matched' END AS status
FROM evidence
ORDER BY payout_id;
