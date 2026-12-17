# Unified AI / SaaS discovery and toxic combinations (v0.3)
 
## Architecture and scope
Repository scans continue through existing LangGraph, Redis and database workflow. The ecosystem module is a separate authenticated ingestion path: authorized export → normalized metadata snapshot (CSV adapter or JSON SDK schema) → FastAPI validation → immutable PostgreSQL/SQLite snapshot → deterministic relationship and risk analysis → React Ecosystem map. No live external connector, agent execution, network probing or permission changes are performed. The scope is a metadata label, not access control or independently verified tenant identity. Use only approved, metadata-only exports.

The registry map automatically projects existing v0.2 agent records and their identity/data/application/tool signals. Resource IDs are deliberately agent-scoped and do not imply a shared resource or identity across deployments. Imported snapshots support exact registry fingerprint references, never name-based identity matching. The repository map and each import are separate views, not an automatically merged global graph.

## Sources and classification
| Source | Status |
|---|---|
| Local repository and GitHub | Existing v0.2 agent discovery; GitHub tested with mock in v0.2 |
| Generic normalized JSON import | Implemented |
| Generic CSV activity + optional governance catalog adapter | Implemented |
| IdP sign-in and OAuth grants (Entra ID, Okta, Google Workspace) | Future provider-specific collectors |
| CASB/SSE, proxy, DNS, endpoint/browser telemetry | Future authorized collectors |
| SaaS application APIs and SaaS-to-SaaS token/permission inventory | Future provider-specific collectors |
| Live cloud IAM and runtime tracing | Future; v0.2 external reports are supported separately |

A missing approval entry is **unknown**, not shadow. A connection to an explicitly unapproved AI/agent or SaaS/integration is flagged as shadow candidate. “Observed” is a collector assertion, not independently verified events. Each snapshot has scope, collector, unique reference and timezone-aware observation timestamp. A historical snapshot is not a statement of current entitlement.

## Get started
With platform running, open Ecosystem map → choose repository registry, or import `examples/ecosystem/demo-snapshot.json`. The demo is fictional. Run from project root for CLI:
```bash
export REGISTRY_API_KEY="your-configured-key"
python examples/ecosystem/import_snapshot.py examples/ecosystem/demo-snapshot.json
```
Alternatively normalize your authorized, sanitized CSV exports:
```bash
python -m examples.ecosystem.normalize_activity examples/ecosystem/demo-activity.csv \
  --catalog examples/ecosystem/demo-catalog.csv --scope demo/tenant \
  --collector generic-csv --reference demo-01 --observed-at 2025-01-01T00:00:00Z \
  --out normalized.json
python examples/ecosystem/import_snapshot.py normalized.json
```
PowerShell: set `$env:REGISTRY_API_KEY = "your-configured-key"` and run the Python command on one line. Output is created exclusively; choose a new output file for reruns.

The activity CSV requires the exact headers in demo-activity.csv. Each row has stable scoped IDs and typed source/target names, relation, evidence basis and metadata reference. The optional catalog provides approval, sensitivity, and boundary for matching IDs. Missing metadata stays unknown. The adapter rejects conflicting IDs and dangling/duplicate graph edges through snapshot validation. It does not parse vendor-native logs; write a trusted offline adapter that normalizes approved export fields. Study `app/ecosystem.py` for the schema and use `Snapshot.model_validate` before submission.

## API
All endpoints require X-API-Key.
- POST /api/v1/ecosystem/snapshots — validate and persist snapshot; same scope/collector/reference and equivalent payload is idempotent; conflicting payload gives 409.
- GET /api/v1/ecosystem/snapshots?scope=&limit=30&offset=0 — paginated metadata.
- GET /api/v1/ecosystem/snapshots/{id} — nodes, directed edges, counts and findings.
- GET /api/v1/ecosystem/registry-map?limit=20&offset=0 — paginated registry evidence graph.

A snapshot permits at most 500 nodes and 1,500 edges. JSON importer and CSV adapter limit files to 2 MB; production API ingress must enforce a request-body limit independently. Node kinds: agent, ai_app, saas_app, application (generic), integration, user, identity, data, tool. Valid edges: uses, runs_as, reads, writes, sends_to, integrates_with, invokes, administers. Evidence: observed, declared, reported_policy, inferred. Registry view exposes generic access signals, not explicit grant claims.

## Risk rules
| Rule | Evidence required | Candidate severity |
|---|---|---|
| Shadow AI / shadow SaaS | Typed unapproved AI/agent/SaaS/integration and actor usage, invocation, integration or sending relationship | High |
| Sensitive data to unapproved external app | Same actor reads sensitive/restricted data AND writes or sends to explicitly unapproved external app/integration | Critical |
| Unapproved application admin | Unapproved app/integration/agent administers another app | High |

Every finding cites edge IDs and nodes; “reported_observed” indicates all edges marked observed by the submitter, otherwise “potential”. Neither proves exploitation, transfer or effective permissions. Findings are scoped to one snapshot; no inferred transitive grants, policy engine, automatic blocking, cross-tenant joining or confidence from missing evidence. Output capped at 1,000 candidates, flagged if truncated. Reduce snapshot size and validate evidence before taking action.

## Upgrade/security
Back up DB. Preserve .env, Compose project and volume. Rebuild with `docker compose up -d --build --wait` or native `python -m alembic upgrade head`. Migration 0003 creates ecosystem_snapshots; existing records are not rewritten. Downgrade drops new snapshot history, so back it up before downgrade. The shared key is a development access control; enforce per-tenant authorization, least privilege, authenticated collectors, freshness, revocation, retention, audit and TLS before production. Do not import credentials, tokens, request contents, customer data or sensitive personal attributes.

Normalize only positive usage or capability assertions into edges; do not convert denied or failed events into reads, writes, or successful use. Keep the original evidence in the authorized source system. The model does not represent deny policies or transaction-level transfer outcomes.
