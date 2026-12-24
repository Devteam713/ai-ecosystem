# Incident Commander Agent

Availability-incident command over data **you supply** as JSON: outage
declaration + SEV1–SEV4 severity from supplied impact, roles/on-call roster
register, timeline builder from supplied events, and stakeholder update
**drafts**. Python 3.12, standard library only. **Distinct from cyber
incident response**: this is service-availability command, not forensics,
malware, or breach investigation. Missing data is **unavailable**, never
invented. Original code, no vendor branding.

## Hard boundary (SRE rule)

- **No infra changes, restarts, or rollbacks without explicit
  authorization** — and this agent never performs them at all. It also
  never pages or contacts anyone.
- **No invented telemetry**: severity, durations, and gaps come only from
  supplied fields/timestamps; missing impact means severity unavailable.
- **Drafts are approval-gated**: stakeholder updates are drafts with
  `sent: false`; a human approves and sends. Nothing is ever sent here.

The gate to real numbers is explicit: **Erik supplies the incident JSON**
(impact fields, roster, event log). Bundled examples are labeled synthetic
everywhere.

## Quick start

```bash
cd ~/workspace/incident-commander-agent
python3 -m incidentcmd demo
python3 -m incidentcmd declare  incident.json
python3 -m incidentcmd roster   roster.json
python3 -m incidentcmd timeline events.json [--gap-minutes 30]
python3 -m incidentcmd update   incident.json [--audience executives]
python3 -m unittest discover -s tests -v
```

JSON on stdout. Exit **0** ok, **2** input error (`error: ...` on stderr).

## What each command does (and its limits)

- **declare**: SEV1–SEV4 from supplied impact (`users_affected_pct`,
  `critical_function_down`, `data_loss`, `workaround_available`,
  `revenue_impact_usd_per_hour`). Thresholds are a labeled local policy
  heuristic, printed in full in the output — not an industry standard.
  No impact fields → not declared, severity unavailable. Update cadence
  per severity (SEV1 30m … SEV4 24h); `next_update_due` only when a
  timestamp is supplied. No incident ID is invented.
- **roster**: required roles (incident_commander, tech_lead,
  communications_lead, scribe) filled/unfilled, missing contacts flagged
  unavailable, on-call shift coverage hours, gaps and overlaps between
  supplied shifts. Nobody is paged.
- **timeline**: supplied events sorted by timestamp, first-to-last
  duration, silent gaps over the threshold (reported, never filled in),
  detected→declared/mitigated/resolved minutes when those milestone
  types are supplied. Untimestamped events are listed unplaced.
- **update**: stakeholder draft assembled only from supplied facts;
  missing facts render as `[unavailable: ...]`. Always `sent: false`,
  `approval_required: true`.

## LangChain tools

`incidentcmd/langchain_tools.py`: `declare_incident`, `roster_register`,
`build_timeline`, `draft_update` — JSON strings, `@tool`-wrapped when
`langchain_core` is importable, plain functions otherwise.
`SYSTEM_PROMPT.md` carries the boundary above.

## Demo (synthetic)

`python3 -m incidentcmd demo` on the synthetic examples (**synthetic
sample data**): synthetic checkout outage, 82% users affected + critical
function down → **SEV1**, 30-minute cadence, next update 14:47Z. Roster:
3/4 required roles filled (scribe unfilled), communications_lead missing
contact, 24.0 coverage hours with one 2.0-hour shift gap. Timeline:
6 placed events over 128 minutes, detected→declared 15 minutes,
detected→resolved 128 minutes, silent gaps of 45 and 35 minutes,
1 unplaced event. Update draft is SEV1, `sent: false`. 14 tests, all
passing.

## Honest limits / gates

- No pager, chat, status-page, monitoring, or ticketing connector is
  built or claimed; adding one is a separate approved step.
- Severity quality is whatever the supplied impact fields say; the agent
  cannot observe the outage itself.
- Root cause is never inferred from a timeline.

## License

MIT — see LICENSE.
