# Community Agent

Community analytics over exports **you supply** (CSV/JSON): member growth
rate, active ratio, and a clearly-labeled churn-ish proxy; an
approval-gated moderation queue; an announcement draft calendar
(draft → approved → scheduled); and an engagement report.
Python 3.12, standard library only; no network, no platform connection.
**Approval gates:** moderation decisions and announcement approvals
require a named human approver and are *recorded only* — no
auto-moderation action is executed and nothing auto-posts, ever.
Missing fields are unavailable with a reason, never invented. Example
data is labeled synthetic everywhere.

## Quick start

```bash
cd ~/workspace/community-agent
python3 -m community demo                      # labeled synthetic sample
python3 -m community members    members.csv    # date,members,active,joined,left
python3 -m community engagement engagement.csv # posts,likes,comments,shares
python3 -m community moderate queue.json m1 reject --approver Erik
python3 -m community announce drafts.json a1 --approver Erik --schedule 2027-01-05T09:00:00
python3 -m unittest discover -s tests -v       # 10 tests
```

JSON on stdout. Exit codes: **0** ok, **2** usage/input error (including
a missing `--approver`).

## Layout

```
community/core.py            member_analytics, ModerationQueue,
                             AnnouncementCalendar, engagement_report
community/cli.py             argparse subcommands + demo
community/langchain_tools.py 2 tools (plain functions if langchain_core absent)
examples/                    synthetic members CSV + community JSON (labeled)
learning.py / LEARNING.md    fleet feedback hook
```

## Demo (real run, synthetic data, 2026-12-24)

Members 1000 → **1165** (+16.5% growth), active ratio **46.35%**,
churn proxy **13.39%** (145 left / average members — labeled proxy, not
cohort churn); moderation queue 1 approved / 1 pending, action_executed
false; announcement approved + scheduled, posted false; engagement
**2240** interactions, 50.91/post. Sample numbers only.

## Honest limits / gates

- No Telegram/Discord/etc. connection; real numbers need Erik's export,
  and acting on a recorded decision (posting, removing) is Erik's tap in
  the real platform.
- Churn proxy and active ratio are bounded by the supplied snapshots.

## License

MIT — see LICENSE.
