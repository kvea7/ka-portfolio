# Architecture and engineering decisions

## System view

```mermaid
flowchart LR
  UI[React dashboard] --> API[FastAPI / API key]
  CRON[Optional interval scheduler] --> API
  API --> DB[(PostgreSQL)]
  API --> Q[(Redis / RQ)]
  Q --> W[RQ Worker]
  W --> G[LangGraph workflow]
  G --> P[Trusted discovery plugins]
  P --> LOC[Read-only local mount]
  P --> GH[GitHub REST API]
  P --> AST[Python AST detectors]
  G --> DB
```

SQLite and inline execution are supported for the laptop development path; production-targeted Compose uses PostgreSQL and Redis. Nginx serves built React assets and proxies same-origin API calls. FastAPI authenticates every /api/v1 request, verifies the configured allowable target, stores a queued job and submits it. RQ runs the deterministic workflow independently.

### Discovery workflow

```mermaid
flowchart TD
  A[Job row: queued] --> B[Worker: running]
  B --> C[Discover: connector and framework rules]
  C --> D[Normalize and fingerprint]
  D --> E[Transactional upsert and observations]
  E --> F{Coverage warnings?}
  F -->|No| G[Completed]
  F -->|Yes| H[Partial]
  B -.exception.-> I[Failed]
  C -.exception.-> I
  D -.exception.-> I
  E -.exception.-> I
```

LangGraph StateGraph holds job_id, connector, target, ScanResult and deduplicated candidates. It is useful for explicit node boundaries and later conditional enrichment; no LLM or external calls beyond authorized connector APIs are needed. Nodes are synchronous and the graph runs in a worker. Upsert commits inventory, observations and final job status in one transaction. Uncaught failures are recorded with a sanitized exception type. RQ timeout/worker failure is reconciled when job status is queried. Redis and DB operations are not atomic together; add transactional outbox and reconciliation for production.

## Data model

```mermaid
erDiagram
  AGENTS ||--o{ OBSERVATIONS : seen_as
  JOBS ||--o{ OBSERVATIONS : produces
  AGENTS {
    string fingerprint PK
    string name
    string framework
    string source_type
    string source_id
    string path
    string symbol
    float confidence
    string status
    string owner
    string content_hash
    datetime first_seen
    datetime last_seen
  }
  JOBS {
    string id PK
    string plugin
    string target
    string status
    int candidates
    int files_scanned
  }
  OBSERVATIONS {
    string job_id PK, FK
    string fingerprint PK, FK
    json metadata_json
    datetime seen_at
  }
```

The fingerprint hashes a canonical JSON array of source type, source identity (local root or GitHub repository ID), relative path, scoped symbol and framework. Line shifts do not affect identity. Repeated calls sharing a name get ordinal suffixes. Constructor AST content hashes and access metadata hashes are separate; a changed constructor or traced access signature resets review to review_required and preserves owner. A file rename, scope/name change or moving the local mount can create a new identity. Reordering anonymous repeated calls can change identity. Associated tools and code elsewhere can change without changing this hash. Review is not an attestation.

Source records are intentional rather than pretending to resolve logical agents across repositories and deployments. A future schema can add logical_agent, agent_version, deployment, dependency and alias tables; use explicit identity annotations and provenance for cross-source linking.

## Heuristics and coverage

The Python AST detector resolves straightforward imports and matches recognized constructor calls. It doesn't execute user code, resolve all alias shadowing, trace dataflow, inspect dynamic imports, or infer every graph's meaning. Confidence 0.70 (graph construction) or 0.85 (other recognized constructors) represents signal strength only. Retain evidence (constructor name, file, line and revision), not source code or literal input arguments. Scans are bounded by 500 Python files and 256 KB per file; invalid/oversized files and GitHub partial trees are visible. Files excluded by design (non-Python, hidden, generated or symlinked paths) are not counted as scanned.

## Scaling beyond MVP

Partition queues by connector and tenant; add a scheduler lease, unique active jobs per target, retry with backoff, API rate limits, per-source coverage manifests and scan completeness metrics. Run statically analyzed code in isolated workers for hostile repositories. Add OIDC and least-privilege roles, audit events, retention, signing and encrypted secret management. For robust versioning and lifecycle, use full semantic fingerprints or repository commit/tree linkage and explicit retired records only after complete scans. Record observations in append-only storage and add inventory change events.

## Official references
- LangGraph graph API: https://docs.langchain.com/oss/python/langgraph/graph-api
- GitHub trees API: https://docs.github.com/en/rest/git/trees
- GitHub blobs API: https://docs.github.com/en/rest/git/blobs
- RQ jobs/results: https://python-rq.org/docs/results/
- FastAPI: https://fastapi.tiangolo.com/
- SQLAlchemy: https://docs.sqlalchemy.org/
- Alembic: https://alembic.sqlalchemy.org/
- Docker Compose: https://docs.docker.com/compose/

## v0.2 Agent access tracing

The access scanner enriches each candidate with evidence metadata; the worker persists the latest links and historical observations. A separate access_reports table stores time/deployment-scoped submitted policy/runtime reports. The API exposes both with explicit provenance; it does not calculate effective permission. See [ACCESS_TRACING.md](ACCESS_TRACING.md).

## v0.3 AI and SaaS ecosystem
```mermaid
flowchart LR
 A[Authorized CSV or JSON exports] --> B[Normalize and validate snapshot]
 B --> C[Authenticated FastAPI ingestion]
 C --> D[(Immutable ecosystem snapshots)]
 D --> E[Scoped risk and graph analysis]
 E --> F[React ecosystem map]
 G[(Existing agent registry)] --> H[Agent-scoped graph projection]
 H --> F
```
Existing LangGraph repository discovery is unchanged. Ecosystem ingestion is synchronous and bounded. Snapshot rules operate only within explicitly supplied scope and time; exact registry fingerprint matching is optional. No automatically merged live graph or current entitlement computation. See [ECOSYSTEM_DISCOVERY.md](ECOSYSTEM_DISCOVERY.md).
