# API app

Task submission + status (`app.py`), backed by the gateway service and
the shared on-disk store (`core/store`). `submit()` runs the gateway
call synchronously and records `completed`, `failed`, or
`awaiting_review` (screen-flagged tasks held for review); there is no
queue in this system. `create_api()` wires the real-backend gateway
with telemetry and events appended to the shared data directory, so the
dashboard renders the same live state. `release()` / `reject()` resolve
held tasks after review.
