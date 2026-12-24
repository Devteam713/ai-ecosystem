# Examples — SYNTHETIC SAMPLE DATA

`synthetic_cases.json` contains two **generated, fictional** incident
cases (a mailbox compromise and an exposed admin page), built with this
package's own API so their evidence hash chains verify. They are not
Erik's or anyone's real incidents, assets, or logs; every evidence item
hashes synthetic text, and the file is labeled `"synthetic": true`, which
propagates a `data_label` into every CLI/tool output that reads it.

Case 2 deliberately has no `occurred_at` (MTTD unavailable) and no
post-incident review (lessons unavailable) — missing data stays missing.
