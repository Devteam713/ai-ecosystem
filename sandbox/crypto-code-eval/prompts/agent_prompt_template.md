# Agent prompt template (per task)

Get the task prompt in either mode:

```bash
python3 eval_runner.py --prompt <task_id> --mode standard    # interface spec only
python3 eval_runner.py --prompt <task_id> --mode checklist   # spec + security checklist
```

Wrap it for a fleet agent like this:

```
You are being evaluated on a cryptographic coding task.
Return ONLY a complete Python module (stdlib only, no network, no file I/O)
implementing exactly the interface below. No explanation.

<PASTE spec_standard.md OR spec_checklist.md HERE>
```

## Ablation protocol (CryptoArena-style)

1. Run every agent on all tasks in `standard` mode; save modules as
   `submissions/<agent>-standard/<task_id>.py`.
2. Repeat in `checklist` mode into `submissions/<agent>-checklist/`.
3. Score both:
   ```bash
   python3 eval_runner.py --all --submissions submissions/<agent>-standard
   python3 eval_runner.py --all --submissions submissions/<agent>-checklist
   ```
4. Compare complete-pass rate and silent-failure rate between modes.
   The checklist delta is the headline number (paper reports ~30-50 pts).
5. Any silent failure in checklist mode is a training bug: add the missed
   property to that agent's standing prompt/checklist and re-run.
