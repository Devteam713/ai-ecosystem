# Examples

`synthetic_graph.json` is a **synthetic demo graph** — invented
addresses/amounts forming a peel chain plus a co-spend, not real
chain data. Try:

```bash
python3 -m onchain_forensics analyze examples/synthetic_graph.json
python3 -m onchain_forensics trace examples/synthetic_graph.json --address synthetic-addr-A
python3 -m onchain_forensics demo
```
