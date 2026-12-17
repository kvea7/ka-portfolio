# Universal AI Agent Discovery & Registry

A self-hosted, evidence-first agent inventory MVP for platform engineering teams. Discover Python agent candidates in local and GitHub repositories, normalize them through LangGraph, deduplicate them in PostgreSQL, and inspect or review findings in a React dashboard. v0.2 adds agent access tracing for identities, tools, data and applications. v0.3 adds scoped AI/SaaS ecosystem maps, import adapters and evidence-based toxic combination candidates.

**Version:** 0.3.0 — developer/learning release; not a production-hardened enterprise CMDB.

## Quick start — Docker Desktop or Docker Engine

Requirements: Docker with Compose v2, an internet connection to download images/packages, and a terminal. No LLM key or AI service is required for the sample inventory.

1. Extract the ZIP and enter the `universal-agent-registry` directory.
2. Copy `.env.example` to `.env`. On Linux/macOS: `cp .env.example .env`. On PowerShell: `Copy-Item .env.example .env`.
3. Edit the file. Replace both demo credentials, using a long random API key (e.g. `python -c "import secrets; print(secrets.token_hex(32))"`) and a random **alphanumeric** PostgreSQL password (URL reserved characters must be percent-encoded separately if used). Leave the sample repository directory unchanged.
4. Run:

   ```bash
   docker compose up -d --build --wait
   docker compose ps
   ```

5. Open **http://localhost:3000**. Enter the API key from your `.env` file. Choose **Discovery jobs** → connector `local` → target `.` → **Start discovery**. Wait for completion.
6. Open **Agent inventory**. The samples produce five candidates: LangGraph, CrewAI, Strands Agents, OpenAI Agents SDK and PydanticAI. Click a record to see static evidence, observations and review controls.
7. Run a second scan. The count stays five, but each record gains a new observation. The dashboard's export button exports the *current filtered page* only.

8. Open **Access tracing** and select researcher or support to inspect the inferred and fictional declared relationships. Add externally obtained policy/runtime evidence using the report form or API. The registry labels reported assertions separately and does not claim live effective access.

9. Open **Ecosystem map** to explore repository evidence or import the fictional `examples/ecosystem/demo-snapshot.json`. See [ecosystem discovery](docs/ECOSYSTEM_DISCOVERY.md) and [Lab 10](docs/labs/10_ecosystem_discovery.md).

### Upgrade from v0.1.0 or v0.2.0

Back up your inventory and use the same Compose project name and database volume. Copy the new source over your project without replacing your existing local .env file. Then run `docker compose up -d --build --wait`. The API applies migrations through 0003. Rescan to populate access relationships. Do not delete volumes with down -v. For native use run `python -m alembic upgrade head` before restarting the API. See [access tracing guide](docs/ACCESS_TRACING.md).

FastAPI interactive endpoint documentation: http://localhost:8000/docs. JSON API: http://localhost:8000/openapi.json. Inventory data is persisted in the PostgreSQL volume. Redis queues jobs for a separate RQ worker.

```bash
docker compose logs -f api worker
docker compose down
# Destructive reset (removes ALL database and queue data):
# docker compose down -v
```

### Schedule automatic discovery

After configuring permitted targets, enable the optional single-replica scheduler:

```bash
docker compose --profile scheduled up -d --build --wait
docker compose logs -f scheduler
```

It submits a scan immediately, then every `SCAN_INTERVAL_SECONDS` (default 3600, minimum 60). It skips targets with queued/running jobs among the latest 100 jobs. For enterprise scale, replace this with a durable scheduler and a distributed lock. Stop it with `docker compose stop scheduler`.

## Integration coverage

| Integration | Status in this release |
|---|---|
| Local or read-only mounted repositories | Working; Python AST scan, tested with fixtures |
| GitHub.com repositories | Implemented; mocked API test passed, live credentials not tested |
| Python framework detectors | Working heuristic rules for LangGraph, LangChain, CrewAI, Strands, OpenAI Agents SDK, AutoGen, PydanticAI, Google ADK, Semantic Kernel |
| Ecosystem snapshots and CSV adapter | Implemented; authorized normalized metadata only; no live SaaS/IdP connector |
| Plugin SDK | Working Python entry-point loading, explicitly trusted plugins/detectors |
| PostgreSQL, Redis, RQ worker | Implementation and Compose/CI configuration included; real-service tests provided, not executed in authoring environment |
| Docker Compose | Configuration included; parsed as YAML, full stack not executed in authoring environment |
| Agent access tracing | Implemented: source heuristics, exact manifest declarations, submitted external reports and per-agent dashboard. Effective permissions remain unknown. |
| Dashboard | React production build passed; browser E2E unavailable in authoring environment |
| GitLab, Bitbucket, Azure Repos | Future connector targets |
| AWS Bedrock/AgentCore, Azure AI Foundry, Vertex AI | Future managed-agent API connectors |
| Kubernetes, Docker, OpenShift, VMs, functions | Future runtime connectors |
| MCP, A2A, automatic telemetry collection, non-Python repos, n8n/Dify | Future adapters/detectors |
| Cross-source logical identity, deployments, dependency graph, OIDC/RBAC, marketplace, governance policies | Future modules |

Discovery is not the same as execution or proof of autonomy. An AST candidate may be a graph builder or agent-like object; confidence is heuristic, not a calibrated probability. No system can detect all agents with no metadata or access. Records are not removed when a scan misses them. See [architecture](docs/ARCHITECTURE.md) and [coverage roadmap](docs/CONNECTORS.md).

## Learn and extend

- [Installation, configuration, troubleshooting, API examples](docs/INSTALLATION.md)
- [Architecture and data model](docs/ARCHITECTURE.md)
- [Plugin SDK and connector roadmap](docs/CONNECTORS.md)
- [Security and production readiness](docs/SECURITY.md)
- [Ten hands-on learning labs](docs/labs/README.md)
- [Access tracing and evidence reporting](docs/ACCESS_TRACING.md)
- [AI/SaaS ecosystem discovery](docs/ECOSYSTEM_DISCOVERY.md)
- [Validation results](docs/VALIDATION.md)
- `examples/custom-detector/` installable custom framework rule example; `examples/connector-template/` unregistered cloud/runtime connector scaffold
- `tests/` pytest suite; `.github/workflows/ci.yml` automated test, migration and Compose smoke checks

## Repository map

```text
app/
  main.py         FastAPI endpoints
  config.py       settings, authorized sources
  db.py           persistence models
  workflow.py     LangGraph + upsert transaction
  fingerprint.py  stable source identity
  access.py       normalized access links, static inference and manifests
  queue.py        Redis/RQ job submission
  scheduler.py    optional recurring scan client
  plugins/
    base.py       connector SDK
    manager.py    trusted entry-point discovery
    local.py      local repository scanner
    github.py     GitHub repository scanner
    detectors.py  AST framework rules and detector extensions
frontend/         React/Vite, Nginx
migrations/       Alembic baseline and access trace upgrade
samples/          static source fixtures
tests/            backend/API/queue/scheduler tests
examples/         extension example
docs/             operator guide and learning labs
.github/          CI workflow
compose.yaml      database, queue, API, worker, dashboard, scheduler
```
