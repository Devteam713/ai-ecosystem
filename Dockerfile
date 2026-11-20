# Sentenial-X / ai-ecosystem dashboard image (SX-07).
#
# Stdlib-only: the only runtime dependency is Python itself
# (pyproject.toml declares dependencies = []). No package installs.
#
# No secrets are baked in: provider keys arrive as environment variables
# at run time only (see .env.example for the placeholder list). No .env
# file is copied: see .dockerignore. The dashboard has no
# authentication, so the published port must stay localhost-only (see
# compose.app.yaml) unless authentication is added first.
#
# This Dockerfile is statically validated (FROM, USER, HEALTHCHECK, no
# secret material, .dockerignore hygiene) but has NOT been built or run
# in this environment: the container runtime cannot start here. A real
# `docker build` / `docker run` is still pending real infrastructure.

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Copy only what the server needs at runtime. Tests, docs, and the
# monitoring configs stay out of the image; they are verified from a
# clean tree copy instead (see docs/roadmap.md, SX-07).
COPY pyproject.toml ./
COPY core/ ./core/
COPY apps/ ./apps/
COPY agents/ ./agents/
COPY tools/ ./tools/
COPY configs/ ./configs/

RUN useradd --create-home --uid 10001 app
USER app

# Data lives outside the image. Mount a named volume at /data in
# production; without one the container's store is ephemeral. Rolling
# back the image never touches /data (see deploy/rollback.md).
VOLUME /data
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=4)"

CMD ["python3", "-m", "apps.dashboard.server", "--host", "0.0.0.0", "--port", "8000", "--data-dir", "/data"]
