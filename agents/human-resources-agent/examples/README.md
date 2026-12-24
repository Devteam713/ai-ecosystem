# Examples — SYNTHETIC sample data

`synthetic_hr.json` is **synthetic, generated sample data** (deterministic,
seed 42; 24 active + 4 terminated fictional employees, `example.com`
emails, 555 phone numbers). It is **not Erik's data** and not any real
company's HR records. It exists so the demo and tests have something to
compute on; every number derived from it describes the sample only. The
`"synthetic": true` flag makes the tool label it `synthetic_sample: true`
in coverage output. Demo as-of date: 2026-12-01.

Deliberate sample features: an overlapping approved PTO pair in
Engineering, a pending request exceeding a known balance, overdue
onboarding tasks and reviews, expired/expiring certifications, and
incomplete policy acknowledgments.

Run: `python3 -m hragent demo`
