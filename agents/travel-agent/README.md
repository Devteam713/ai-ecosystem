# Travel Agent

Trip planning over data **you supply**: trip plan (dates, destinations,
budget categories), budget tracker (planned vs spent, remaining, per-day),
day-by-day itinerary with overlap/invalid-time conflict flags, packing
checklist state, and currency conversion with a **user-supplied rate only**.
Python 3.12, standard library only; no network, no connectors.
**No booking** — nothing here books, holds, or live-prices flights/hotels,
and no live exchange rate is fetched or claimed. Missing inputs return
`{"value": null, "available": false, "reason": ...}`, never invented.
Bundled example data is labeled synthetic everywhere it appears.

## Quick start

```bash
cd ~/workspace/travel-agent
python3 -m travel demo                       # labeled synthetic sample
python3 -m travel plan      trip.json        # {trip:{name,start,end,destinations,budget}}
python3 -m travel budget    budget.json      # {planned, expenses, days}
python3 -m travel itinerary trip.json        # {itinerary:[{date,start,end,title}]}
python3 -m travel packing   trip.json        # {packing:{items,packed}}
python3 -m travel convert 100 --rate 0.92 --from USD --to EUR   # your rate
python3 -m travel convert 100                # -> unavailable, no rate supplied
python3 -m unittest discover -s tests -v     # 11 tests
```

JSON on stdout. Exit codes: **0** ok, **2** usage/input error.

## Layout

```
travel/core.py            plan_trip, budget_tracker, itinerary,
                          PackingChecklist, convert_currency
travel/cli.py             argparse subcommands + demo
travel/langchain_tools.py 3 tools (plain functions if langchain_core absent)
examples/                 synthetic_trip.json (labeled synthetic)
learning.py / LEARNING.md fleet feedback hook (see LEARNING.md)
```

## Demo (real run, synthetic data, 2026-12-24)

5-day synthetic trip, budget total **1450.00** (290.00/day); spent
**847.50** of planned (58.45%, 169.50/day, 602.50 remaining, no category
over); itinerary flags the deliberate 09:00–11:00 / 10:30–12:00 overlap;
packing 60% (3/5); 100 USD → **92.00 EUR** at the user-supplied 0.92 rate.
Sample numbers only — not a real trip.

## Honest limits / gates

- Planning math only. Real prices, availability, booking, and live FX
  rates require Erik to supply them or approve a connector — none built.
- Itinerary conflicts are same-day time overlaps; travel time between
  items is not modeled.

## License

MIT — see LICENSE.
