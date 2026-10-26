## Sentenial-X Operational Dashboard

The Sentenial-X dashboard is the frontend entry point for monitoring and interacting with the "ai-ecosystem" platform.

The current implementation is a static HTML sketch intended to establish the dashboard layout and user experience. It does not currently display verified live API data, model activity, telemetry, or persisted evidence.

Current status

Capability| Status
Static dashboard layout| Present
Live API integration| Not implemented
Real-time task status| Not implemented
Model routing and execution metrics| Not implemented
Alethia/LES entropy and trust-vector visualization| Planned
Prometheus/Grafana integration| Planned
Evidence persistence views| Requires verified persistence integration
Authentication and access control| Must be implemented and verified before production use

Do not use the dashboard as a source of operational truth until its data sources and displayed values have been connected and validated.

Project files

apps/dashboard/
├── README.md
└── index.html

"index.html" contains the current static dashboard sketch.

Running locally

Because the current dashboard is static HTML, you can open "index.html" directly in a browser.

Alternatively, from the "ai-ecosystem/" project root, start a local static file server:

python -m http.server 8080 --directory apps/dashboard

Then open:

http://localhost:8080

This serves static files only. It does not start the Sentenial-X API, connect a model, or enable live monitoring.

Planned integration architecture

The intended dashboard data flow is:

Sentenial-X API
      |
      v
Task status and results
      |
      v
Operational dashboard

Model gateway
      |
      v
Metadata-only telemetry
      |
      v
Prometheus metrics --> Grafana dashboards and alerts

Alethia / LES
      |
      v
Trust vectors and linguistic entropy
      |
      v
Dashboard visualizations (planned)

The diagram describes intended integrations, not verified production behavior. The Prometheus/Grafana pipeline and Alethia/LES visualization path must be implemented and tested before being represented as operational.

Planned dashboard capabilities

Task operations

- Submit or inspect tasks through the Sentenial-X API.
- Display task identifiers and lifecycle states.
- Distinguish queued, running, completed, and failed tasks where those states are supported by the API.
- Show sanitized error information without exposing secrets or internal sensitive data.

Model gateway observability

- Display model routing decisions and request timings from metadata-only telemetry.
- Show adapter and deployment status only when reliable health information is available.
- Surface retries, failures, and policy rejections using verified event data.

Alethia / LES integration

- Visualize linguistic entropy measurements and trust-vector signals after their interfaces are integrated.
- Show measurement timestamps, context, and applicable thresholds.
- Distinguish observed measurements from calculated, simulated, or unavailable values.
- Avoid implying that entropy or trust scores alone prove a threat has been prevented.

Monitoring

- Integrate Prometheus metrics and Grafana dashboards after the monitoring pipeline is configured.
- Display data freshness and monitoring health.
- Avoid presenting missing metrics as zero, since “no data” and “zero activity” are different things.

Evidence and audit views

- Present evidence references and lifecycle history only after the persistence and integrity guarantees are verified.
- Clearly distinguish in-memory task state from durable records.
- Apply access controls to sensitive evidence and audit information.

API integration requirements

Before connecting the dashboard to the API:

1. Confirm the actual API routes and request/response schemas in "apps/api/app.py".
2. Define a consistent response format for task status, errors, and timestamps.
3. Configure the dashboard API base URL for local development and deployment.
4. Handle HTTP errors, unavailable services, timeouts, and stale data.
5. Ensure authentication and authorization are enforced by the backend.
6. Avoid exposing provider API keys or other secrets in frontend code.
7. Validate cross-origin settings if the dashboard and API are hosted on different origins.

The dashboard must use the API's actual contract rather than relying on assumed endpoints.

Development guidelines

- Keep the frontend separate from gateway execution and policy enforcement.
- Treat all dashboard input as untrusted.
- Render API-provided content safely; do not inject untrusted strings as raw HTML.
- Label demo, fake-adapter, and simulated data explicitly.
- Display timestamps and metric units consistently.
- Include loading, empty, stale, and error states.
- Never make security decisions solely in the frontend.
- Do not claim an action succeeded until the backend confirms its outcome.

Validation checklist

Before considering the dashboard operational:

- [ ] Connect it to verified API endpoints.
- [ ] Test task submission and status retrieval.
- [ ] Confirm displayed results match API responses.
- [ ] Label fake, simulated, and live data distinctly.
- [ ] Add loading, empty, stale-data, and error states.
- [ ] Validate frontend rendering of untrusted API content.
- [ ] Verify backend access controls and deployment configuration.
- [ ] Integrate Prometheus/Grafana only after metrics are exposed and tested.
- [ ] Add Alethia/LES visualizations only after their data contracts are defined.
- [ ] Verify evidence persistence before showing records as durable audit evidence.

Roadmap references

- SX-03: Prometheus and Grafana monitoring.
- SX-06: FastAPI and React operational dashboard connected to live API data.
- SX-02: Alethia/LES semantic survivability integration.
- SX-01: Live telemetry and evidence pipeline.

The dashboard is a presentation layer for Sentenial-X. Policy enforcement, model execution, telemetry generation, and evidence integrity belong to their respective backend components.
