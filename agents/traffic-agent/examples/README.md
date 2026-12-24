# Examples — SYNTHETIC sample data

`synthetic_traffic.csv` is **synthetic, generated sample data**
(deterministic, seed 7): 1,875 hits / 900 sessions over 2026-05-04..
2026-05-24 for a fake `example.com`. It is **not Erik's data** and not
any real site's traffic. It exists so the demo and tests have something
to compute on; every number derived from it describes the sample only.

Deliberate features: a traffic spike on 2026-05-17 and a drop on
2026-05-21 (anomaly detection), ~4% bot user-agent hits (bot
heuristics), UTM-tagged campaign sessions (`spring_launch`), and a
`/` → `/pricing` → `/signup` → `/thank-you` funnel. The `# SYNTHETIC`
header comment makes the tool label it `synthetic_sample: true` in
coverage output.

Run: `python3 -m traffic demo`
