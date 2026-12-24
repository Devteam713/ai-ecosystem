# API Management Agent

Endpoint register, versioning/deprecation tracker, rate-limit plan
calculator, **key-by-reference** rotation tracker, and usage analytics
from supplied logs. Python 3.12, standard library only.

**Safety invariant: no live gateway/API calls, no infra changes, no key
values.** Keys are tracked by vault reference only; secret-shaped input is
refused un-echoed. Rate-limit output is a plan, not an applied limit.
Missing data is **unavailable**, never invented. Example data is synthetic.

## Quick start

```bash
cd ~/workspace/api-management-agent
python3 -m apimgmt demo
python3 -m apimgmt add endpoint --method GET --path /v2/orders --version v2 --owner erik
python3 -m apimgmt add endpoint --method GET --path /v1/orders --version v1 --status deprecated --deprecated-on 2026-09-01 --sunset-on 2026-12-01
python3 -m apimgmt add key --key-ref vault:api/orders-prod --owner erik --created-on 2026-09-01 --rotate-days 90 --scope orders:read
python3 -m apimgmt deprecations --today 2026-12-24
python3 -m apimgmt rotations --today 2026-12-24
python3 -m apimgmt ratelimit --total-rps 1000 --clients 50
python3 -m apimgmt usage usage_log.csv
python3 -m apimgmt list
python3 -m unittest discover -s tests -v   # 10 tests
# Store commands accept --store path (default apimgmt-store.json)
```

JSON on stdout. Exit **0** ok, **2** input error.

## Features and limits

- **Endpoint register**: method/path/version/owner/status
  (active/deprecated/sunset/planned), deprecation + sunset dates.
- **Deprecation report**: versions in use; flags past-sunset endpoints
  still listed and sunsets inside a 90-day warn window. Nothing is shut down.
- **Rate-limit plan**: even split of usable capacity (after headroom)
  across clients; token-bucket refill/burst + daily quota at limit.
  Arithmetic only — real fairness needs per-client traffic data.
- **Key rotation tracker**: reference, owner, created, rotate interval,
  scope; due/overdue computed. The key value never enters this system.
- **Usage analytics**: supplied CSV `endpoint,status,latency_ms[,count]`;
  totals, 4xx/5xx error rate, weighted avg latency, top endpoints.
  No percentiles (aggregated input can't support them honestly).

## LangChain tools

`apimgmt/langchain_tools.py`: `deprecations`, `plan_rate_limit`,
`key_rotations`, `usage_report`. `SYSTEM_PROMPT` requires reference-only
keys and synthetic labeling.

## Demo (real run on labeled synthetic data)

`python3 -m apimgmt demo` — **generated sample data, not any real API's
records** (as-of 2026-12-24):

- 3 endpoints, versions v1+v2; EP-2 (GET /v1/orders) **past sunset**
  (2026-12-01) still listed deprecated
- Keys: KEY-1 rotation **overdue** (due 2026-11-30); KEY-2 scheduled
- Rate-limit example (1000 rps, 50 clients, 20% headroom): **16 rps/client**,
  burst 32 tokens, daily quota 1,382,400 at limit
- Usage: 1270 requests, 20 errors (**1.57%**), avg latency 95.7 ms

## Honest limits / gates

- **Real data gate:** Erik maintains the register / exports usage logs.
  No gateway connector is built or claimed.
- Rotation/deprecation enforcement stays with Erik and his gateway tooling.
- Single JSON store, last-writer-wins.

## License

MIT — see LICENSE.
