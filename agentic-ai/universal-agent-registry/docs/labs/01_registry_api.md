# Lab 01 — Registry API and persistence

**Goal:** understand HTTP API routing, schema migration and authenticated API calls. Duration: 25 minutes.

1. Follow docs/INSTALLATION.md (Docker or native).
2. Open /docs and inspect request/response schemas. Try GET /health, GET /api/v1/agents without a key, then with a key.
3. In POST /api/v1/discovery/jobs set header X-API-Key and body {"plugin":"local","target":"."}. Copy the returned job id.
4. Poll GET /api/v1/discovery/jobs/{id}; then GET /api/v1/agents. Query q=researcher.
5. Restart the API (not deleting the DB volume) and repeat GET /agents.

Expected: health ok, missing key 401, completed job, five records, search finds one researcher, records survive restart.
Exercise: submit target ".." and verify HTTP 400. Explain why a target is an authorized source alias rather than an arbitrary user-supplied path.
Files: app/main.py, app/schemas.py, app/db.py, migrations/versions/0001_baseline.py.
Reading: https://fastapi.tiangolo.com/tutorial/ and https://alembic.sqlalchemy.org/en/latest/tutorial.html.
