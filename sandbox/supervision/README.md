# Fleet Supervision & Training

Erik's standing order (2026-12-24): constantly build, learn and train
all AI agents, always have supervision over all teams.

Honest mechanism: **feedback-driven adaptation, not ML/neural training.**
Agents improve via recorded experience, extracted lessons, bounded
parameter adaptation with audit, drift checks, and curriculum scheduling
(Agent Learning Core), plus real code fixes built from named gaps.

## Cycle (`python3 -m supervision.cycle --mode daily|weekly|full`)

1. **Registry** — discover fleet from index/org chart; register any
   missing agent in the Learning Core fleet registry (gap = fixed).
2. **Supervision** — health per agent/team/department: experiences,
   mean feedback, lessons, curriculum due, staleness, prior failures.
3. **Training** — sandbox scenario battery on a rotating 1/7 shard
   (daily; prior failures always retested) or full fleet (weekly).
   Outcomes recorded as experiences (feedback = pass rate in [-1,1],
   N/A excluded); lessons extracted from failures; bounded adaptation
   of `retest_priority` with audit; drift checked; curriculum updated.
4. **Gap scan** — failures become named fix tasks; coverage/staleness
   gaps listed. Nothing is faked as improved.

Reports: `supervision/reports/SUPERVISION_LATEST.md` (+ dated copies);
machine state: `supervision/state/cycle-*.json`.
Learning state: `~/workspace/agent-learning-core/fleet-state/`.

## Schedule

- Daily ~07:15 America/Chicago: training shard + supervision snapshot.
- Weekly Monday ~08:15 America/Chicago: full-fleet battery, deep
  build/audit — one genuine gap built/fixed, tested, pushed to
  Devteam713/ai-ecosystem under Erik's standing agent-repo approval
  (approval card may pop; if it expires, stage and report).

## Hard limits

Local only. No live trading, no sends/posts, no secrets, no real
accounts. Paper-only trading and defensive-only cyber boundaries are
unchanged. Report to main chat only failures/gaps/fixes daily, plus
the weekly summary — no noise.
