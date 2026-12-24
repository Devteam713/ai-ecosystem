# Examples — SAMPLE DATA ONLY

Every file here is invented sample data for demo/tests. Nothing is a real
customer, order, or credential.

- `sample_customers.csv` — 10 rows with **planted PII shapes** (example.com
  emails, 555-010-xxxx phones, SSN-shaped strings, the well-known test card
  4111-1111-1111-1111) and **planted quality issues**: one exact duplicate
  row (C005 twice, so `customer_id` also duplicates), null email/phone/age/
  status cells, ages -5 and 999 (out of 0-120 range), a `bogus-status`
  value, and one malformed email (`not-an-email`).
- `sample_orders.json` — 6 clean sample orders.
- `sample_inventory.csv` — 5 clean sample inventory rows.
- `sample_rules.json` — quality rules for `sample_customers.csv`
  (age range, status allowed values, email format).
