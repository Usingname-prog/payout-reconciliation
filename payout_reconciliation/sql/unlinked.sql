SELECT 'ledger' AS source, l.payout_id AS reference, l.currency,
       count(*) AS record_count, sum(l.amount_minor) AS net_minor
FROM ledger l
WHERE NOT EXISTS (SELECT 1 FROM payouts p WHERE p.payout_id = l.payout_id)
GROUP BY l.payout_id, l.currency
UNION ALL
SELECT 'bank', b.bank_reference, b.currency, 1, b.amount_minor
FROM bank b
WHERE b.posted_on <= :as_of
  AND NOT EXISTS (SELECT 1 FROM payouts p WHERE p.bank_reference = b.bank_reference)
ORDER BY source, reference, currency;
