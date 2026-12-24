# Examples — SYNTHETIC SAMPLE DATA

`synthetic_awareness.json` is **generated sample data**: 40 invented
people (`personNN@example.invalid`) across 4 invented departments, 3
invented campaigns, training/policy records and a content calendar. It is
not any real organization's data and must be called synthetic whenever
its numbers are quoted.

Regenerate deterministically (counts are computed from the invented
participant rows so aggregates and participants agree):

```bash
python3 examples/generate_synthetic.py
python3 -m secaware demo
python3 -m secaware report examples/synthetic_awareness.json
```
