# Examples

`synthetic_circuit.json` is a **synthetic demo circuit**
(`out = x² + x + 5`, `x = 3`) — not a real statement, and its
witness is public demo data. A real witness is a secret; never
share one with an agent. Try:

```bash
python3 -m zkconcepts check examples/synthetic_circuit.json
python3 -m zkconcepts demo
```
