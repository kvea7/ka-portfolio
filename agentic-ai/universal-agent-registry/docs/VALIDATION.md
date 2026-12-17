# Validation record

Performed on the packaged source in the authoring workspace using Python 3.12 and Node 24. Node 22 is configured for Docker and CI.

| Check | Outcome |
|---|---|
| Python compilation of app, migrations and tests | Passed |
| Pytest suite | 19 passed, 1 skipped (live Redis required) |
| API end-to-end via TestClient | Passed; auth, target checks, 5 sample candidates, repeated upserts, evidence, reviews, changed-content invalidation, partial/failure status |
| Nine framework rules, import-only control, fingerprint behavior, symlink/invalid syntax handling | Passed |
| GitHub connector using mocked REST tree/commit/blob responses | Passed; no live repository credentials used |
| Scheduler active-target skipping | Passed (mock API) |
| Installed example detector entry point | Passed; only loaded when explicitly trusted |
| SQLite Alembic upgrade and check | Passed; no pending schema changes |
| PostgreSQL migration offline SQL generation | Passed; no real PostgreSQL server connected |
| React Vite production build | Passed (28 modules transformed) |
| Live HTTP smoke using Uvicorn, SQLite, Vite proxy | Passed: dashboard HTML, readiness, local scan and five records |
| Full browser interaction / visual check | Not completed: Chromium executable unavailable in workspace |
| Compose and CI/release YAML parse | Passed |
| Docker Compose, live PostgreSQL, live Redis worker | Not executed: Docker/real services unavailable in the workspace |
| Live cloud and runtime connectors | Not implemented |
| GitHub Actions workflows | Configured, not executed against a user's repository |

The backend test uses an isolated temporary SQLite DB by default, even if DATABASE_URL points to a real database. To run service tests use a fresh disposable PostgreSQL database ending in _test and a separate empty Redis instance. Set TEST_DATABASE_URL and REDIS_URL, then TEST_REDIS=1. Tests create/drop their own tables and consume the discovery queue. Never point them at a shared environment.

CI includes migration upgrade/check/downgrade on PostgreSQL, real Redis worker test, frontend build and full Compose smoke scan. Release workflow runs a Compose scan before image publication. These are checks the consumer must run; passing local validation is not proof of successful remote execution.

## Repeat validation

```bash
python -m pip install -c requirements-tested.txt -e ".[dev]"
python -m pytest -q
python -m compileall -q app migrations tests
cd frontend
npm ci
npm run build
```

The included requirements-tested.txt lists direct versions used for validation; it is not a fully locked transitive dependency manifest. package-lock.json pins npm dependencies. Docker images are tagged, not pinned by digest. For production, generate a fully reviewed lock file, scan dependencies and pin image digests.

## v0.2.0 access tracing validation

| Check | Outcome |
|---|---|
| Complete pytest suite | 26 passed, 1 skipped (live Redis required) |
| Directly attached tool attribution and source metadata suppression | Passed; unrelated function access was not attributed; literal query/credential values were not stored |
| Local declaration and GitHub commit-pinned declaration | Passed (local fixture and GitHub mock) |
| Evidence API, authentication, idempotency, conflict handling, input validation and report retention after rescan | Passed |
| Review reset when traced access changes; stable access hash on line movement | Passed |
| SQLite upgrade from 0001 to 0002 with existing record | Passed; prior name, owner, review status retained; alembic check passed |
| PostgreSQL migration offline SQL generation | Passed; live PostgreSQL not executed |
| React production build | Passed |
| Live native HTTP via Vite proxy | Passed: five candidates, researcher four access categories and seven repository evidence links; example runtime report stored and retrieved |
| Full browser interaction, live GitHub/IAM/SaaS, Docker/PostgreSQL/Redis | Not verified; browser executable and real services unavailable. Cloud-policy and automatic telemetry connectors are not implemented. |

The original v0.1 validation above is retained for historical reference. All reported sample relationships are fictional or static signals; no actual AWS, SaaS, data store or agent invocation was performed. The external report used in the smoke test was illustrative and not a verified outcome from a real provider or application.

## v0.3 ecosystem discovery validation
- Full pytest suite: **32 passed, 1 skipped** (live Redis required).
- Python compilation passed; React production build passed (30 modules).
- SQLite Alembic 0002 → 0003 upgrade and schema check passed; existing five agent records preserved in native HTTP smoke test.
- PostgreSQL migration SQL generated offline, no real database server exercised in this turn.
- Scoped import, schema validation, immutable idempotency/conflict, explicit fingerprint mapping, risk candidate evidence, cross-scope isolation and CSV normalization tested.
- Native HTTP demo import produced 9 assets, 10 relationships and 7 risk candidates (2 critical). All fictional.
- Docker, live SaaS/IdP or cloud IAM, live Redis, and full browser interaction not verified. CI Compose smoke includes snapshot import; configured but not executed in a remote repository.
