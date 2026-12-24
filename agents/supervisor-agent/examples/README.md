# Examples — SYNTHETIC

`synthetic-workspace/` holds two **generated sample agent dirs**
(`alpha-agent` complete, `beta-agent` deliberately missing README/tests)
so `python3 -m supervisor demo --synthetic` shows the scan/health/report
shape without touching real agents. These are not Erik's real agents and
their counts must never be quoted as his workspace state. The plain
`demo` command scans Erik's actual `~/workspace` read-only instead.
