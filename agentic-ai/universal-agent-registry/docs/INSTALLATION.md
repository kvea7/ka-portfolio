# Operator guide

## 1. Docker deployment

Follow the root README quick start. Docker Desktop must be running on Windows/macOS; Linux requires Docker Engine and Compose v2. The host ports 3000 and 8000 are bound to loopback only. Redis and PostgreSQL have no published host ports.

Configuration in `.env`:
| Variable | Purpose |
|---|---|
| REGISTRY_API_KEY | Required shared administrative API key |
| POSTGRES_PASSWORD | Database password (use hex or alphanumeric to avoid URL encoding problems) |
| REPOSITORY_DIR | Host folder mounted read-only as /scan |
| GITHUB_REPOS | Comma-separated owner/repo allowlist, exact names |
| GITHUB_TOKEN | Optional GitHub token; do not share, read-only repository contents access |
| TRUSTED_PLUGINS | Comma-separated explicitly installed connector entry-point names |
| TRUSTED_DETECTORS | Comma-separated installed framework-rule entry-point names |
| SCAN_INTERVAL_SECONDS | Optional scheduler interval |

To scan your own source, set REPOSITORY_DIR to a trusted directory you own or are authorized to inspect. Use an absolute host path if needed (on Windows, use forward slash paths like C:/projects/agents). The container user UID 10001 needs read and traverse permissions. Recreate containers after changing environment or mount: `docker compose up -d --build --wait --force-recreate`. The local connector accepts only the configured root target ".".

### GitHub
1. Add one or more repositories to GITHUB_REPOS, for example `my-org/research-agent,my-org/support-agent`.
2. For private repositories, create a fine-grained token limited to selected repositories with **Contents: Read**. Follow organization policies; the GitHub app/token needs authorized access.
3. Set the token in the local untracked .env file, not in the UI or a request. It is passed only to the worker in Compose.
4. Recreate the services and start the github connector using the permitted repository from the dropdown.
5. The connector resolves the default branch to a commit and fetches Git tree and blob data. It does not clone or execute code. Tree truncation, unreadable files, file limits and parser errors are reported as warnings.

## 2. Native development (no Docker; SQLite + inline worker)

Python 3.11+, recommended 3.12; Node 22 recommended. This mode is intentionally single-machine, synchronous and suitable only for labs.

Linux/macOS/Git Bash:
```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
export REGISTRY_API_KEY=local-dev-only-change-me
export DATABASE_URL=sqlite:///./registry.db
export QUEUE_MODE=inline
export SCAN_ROOT="$PWD/samples"
python -m alembic upgrade head
python -m uvicorn app.main:app --port 8000
```

PowerShell:
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
$env:REGISTRY_API_KEY="local-dev-only-change-me"
$env:DATABASE_URL="sqlite:///./registry.db"
$env:QUEUE_MODE="inline"
$env:SCAN_ROOT=(Resolve-Path samples).Path
python -m alembic upgrade head
python -m uvicorn app.main:app --port 8000
```

In a second terminal:
```bash
cd frontend
npm ci
npm run dev
```
Open http://localhost:5173. Vite proxies /api and /health to port 8000. In inline mode the POST request waits for its scan; don't use this for large or remote repositories. The default database URL is SQLite, default queue mode is redis, so select inline explicitly. Native runs read environment variables, not .env automatically.

For native PostgreSQL+Redis, provision both services independently, set DATABASE_URL to `postgresql+psycopg://registry:password@localhost:5432/registry`, REDIS_URL, REGISTRY_API_KEY and QUEUE_MODE=redis in both API and worker terminals, run Alembic, then start `rq worker --url redis://localhost:6379/0 --serializer json discovery` in another Linux/WSL terminal. RQ's standard worker forks; use Docker/WSL on Windows. Configure GitHub variables in the worker too.

## 3. API walkthrough

Bash examples; replace KEY with your actual configured secret. PowerShell users can use curl.exe or Swagger UI. Avoid storing credentials in shell history.

```bash
export KEY=local-dev-only-change-me
BASE=http://localhost:8000/api/v1
curl -fsS http://localhost:8000/health
curl -fsS -H "X-API-Key: $KEY" "$BASE/plugins"
curl -fsS -H "X-API-Key: $KEY" -H "Content-Type: application/json" \
  -d '{"plugin":"local","target":"."}' "$BASE/discovery/jobs"
curl -fsS -H "X-API-Key: $KEY" "$BASE/discovery/jobs"
curl -fsS -H "X-API-Key: $KEY" "$BASE/agents?limit=20&offset=0"
curl -fsS -H "X-API-Key: $KEY" "$BASE/summary"
```

In Swagger UI, enter X-API-Key in each protected operation's header. Job status: queued, running, completed, partial, failed. A partial job retains detected candidates while surfacing coverage warnings.

| Endpoint | Method | Function |
|---|---|---|
| /health | GET | DB/queue readiness (does not prove worker readiness) |
| /api/v1/plugins | GET | Installed connectors/authorized targets |
| /api/v1/discovery/jobs | POST | Create discovery job |
| /api/v1/discovery/jobs | GET | Latest jobs, limit up to 100 |
| /api/v1/discovery/jobs/{id} | GET | Single job |
| /api/v1/agents | GET | Filter and paginate q/framework/status/limit/offset |
| /api/v1/agents/{fingerprint} | GET | Candidate record |
| /api/v1/agents/{fingerprint} | PATCH | Set review status and optional owner |
| /api/v1/agents/{fingerprint}/observations | GET | Latest 100 observations |
| /api/v1/summary | GET | Whole-registry counters |
| /api/v1/agents/{fingerprint}/access | GET | Latest source evidence and paginated reported evidence |
| /api/v1/agents/{fingerprint}/access-reports | POST | Submit metadata-only scoped external access report |

Review body example: `{"status":"approved","owner":"platform-engineering"}`. Approval is a registry label only: it does not authorize deployment, invoke the agent, or validate security.

## 4. Troubleshooting

| Symptom | Check |
|---|---|
| 401 | Key mismatch; enter exact configured key, restart changed containers |
| 400 unauthorized target | Connector name and target must be on server allowlist |
| Job remains queued | Worker logs, Redis health, queue name discovery |
| Failed job | Check API/worker logs; validate mount/repo access; submit a new job |
| No results | Source contains only imports, non-Python source or unsupported constructors |
| Partial results | Job warnings (max 500 Python files, 256 KB/file, tree truncation, syntax errors) |
| GitHub token errors | Allowlist names, private repo permissions, rate limits and worker environment |
| Dashboard requests fail | Check API health and proxy; local API must use port 8000 |
| Database connection fails | Password and URL encoding, health checks, credentials in existing volume |
| Schema missing | Run alembic upgrade head; Compose API runs it on startup |

Backup Postgres before upgrading (`pg_dump`), rotate the admin key and token if exposed, and do not expose this MVP publicly.

## 5. Continuous delivery

The CI workflow tests backend and frontend and verifies the real Compose stack. The optional release workflow triggers on a new v* Git tag or manual Actions run. It runs tests and Compose smoke checks, then builds and publishes SHA-tagged backend and dashboard container images to GitHub Container Registry (GHCR). It needs repository Actions enabled and package write permission. It does not deploy to a production environment. For deployment, use an approved Compose override with these images in place of build instructions, or your managed Kubernetes rollout following your organization's review, identity, secrets and network policies. Validate CI and release workflow runs in your repository.

For the v0.2 dashboard and evidence schema, see [ACCESS_TRACING.md](ACCESS_TRACING.md). The new Alembic migration is applied automatically by Compose, or run alembic upgrade head in native mode after backing up existing data.

## v0.3 upgrade and ecosystem map
Back up the existing inventory and preserve the original Compose project name, volume, and .env. Rebuild and restart; Alembic upgrades to 0003. Select Ecosystem map in the dashboard and upload examples/ecosystem/demo-snapshot.json (fictional fixture). For native development, run alembic upgrade head first. See [ECOSYSTEM_DISCOVERY.md](ECOSYSTEM_DISCOVERY.md).
