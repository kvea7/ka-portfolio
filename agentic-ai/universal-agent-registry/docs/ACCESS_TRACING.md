# Agent access tracing (v0.2.0)

The registry now exposes evidence-backed relationship maps for four categories:
- **Identity**: service accounts, IAM roles, principal identifiers, and unresolved credential-variable references.
- **Data**: dataset, object, table, storage/scope declarations and reported actions.
- **Application**: APIs, SaaS, cloud-service clients, and other named connected systems.
- **Tool**: explicitly attached agent tools, which can lead to a data or application relationship.

**This is an access-evidence registry, not an effective-permission oracle.** Seeing a tool, credential variable name, URL host, client constructor or a declaration does not establish that a principal is authorized. External reports are submitted assertions from a collector; the MVP does not independently authenticate that collector, inspect the provider policy, resolve IAM groups, confirm network reachability, or verify that a runtime event really occurred. All effective-access fields remain unknown. A denied event at one time or deployment is not a universal deny; absence of evidence is not proof of no access.

## How to use

1. Upgrade to v0.2 (see root README); run the local sample scan.
2. Open **Access tracing** and choose researcher (CrewAI) or support (Strands).
3. The four category cards show relationships. Select a category to filter the evidence list. Each row has target, intended/reported action, linked identity/tool if known, evidence basis, provenance, and (for reports) deployment, outcome and time. The trace export contains the latest stored repository links and the **current page** of external reports only.
4. To record externally obtained evidence, choose Add external report, enter only sanitized metadata and submit. The UI labels it reported policy or reported runtime; it is not a verified grant. You can also import JSONL with examples/access-reporter/submit.py.
5. Reports remain after rescans; static links reflect the latest observation of that specific candidate. Historical observed metadata remains available through the existing observations API. If a scan reports warnings, its coverage may be incomplete.

### Evidence types

| Basis | Origin | Meaning |
|---|---|---|
| Inferred | Static Python AST | Explicit tools list, recognized SDK service client, HTTP literal hostname/method, known credential-variable reference. No literal credential values, headers, bodies, HTTP paths or query strings are retained. |
| Declared | Root agent-access.json | Developer-supplied association binding exact path, symbol and framework to specific identity, data, application and tool labels/actions. Unverified. |
| Reported policy | Authenticated external report endpoint | Collector assertion of a scoped policy decision (allowed, denied, unknown) for a named deployment and timestamp. |
| Reported runtime | Authenticated external report endpoint | Collector assertion of a scoped observed event (succeeded, denied, unknown) for a named deployment and timestamp. |

Report labels do not confer permission or execute an operation. A registry fingerprint is a source identity, not a runtime principal. Runtime deployment IDs and principals must be supplied by the collector; they are not automatically correlated.

## Repository declarations

Place agent-access.json at the root of a configured source. Both local and GitHub connectors accept the file; GitHub fetches the manifest from the same pinned tree as the code. Review the samples/agent-access.json example. The fields are bounded, and unknown fields are rejected. Do not include real credentials, content or sensitive free text. A declaration maps to exactly one discovered candidate using path, symbol and framework:

```json
{
  "version": 1,
  "agents": [
    {
      "path": "agents/crewai_agent.py",
      "symbol": "researcher",
      "framework": "CrewAI",
      "links": [
        {"kind":"identity","resource":"demo:role/research-reader","action":"assume"},
        {"kind":"data","resource":"demo:s3/research-documents","action":"s3:GetObject","via_identity":"demo:role/research-reader","via_tool":"lookup_evidence"}
      ]
    }
  ]
}
```

Manifest links are labeled declared. The sample resource labels are fictional, not evidence of live accounts. Invalid or unmatched entries surface a scan warning. Symlinked, unreadable or oversized manifests are not read. The scanner recognizes simple literal tools lists, bounded to 50 items, associates module-level uniquely named function definitions when possible, and returns at most 100 unique inferred signals per candidate. More complex imports, function shadowing, wrappers, runtime tools, graph node bindings and dynamic values may be missed or misattributed. It does not execute the code, call listed resources, enumerate credentials, or inspect a credential store.

## API

- GET /api/v1/agents/{fingerprint}/access?limit=100&offset=0 — repository links, externally reported evidence, total report count, categories without evidence on the current view, latest observation job and effective_access=unknown.
- POST /api/v1/agents/{fingerprint}/access-reports — submit one external policy snapshot/runtime relationship. Includes resource kind/name, exact action, via_identity (required for data/application), optional via_tool, collector, unique reference, deployment, outcome and timezone-aware observed_at. Requires the registry API key. Reusing the same collector/reference for identical metadata is idempotent; a conflicting reuse returns HTTP 409.
- GET /api/v1/agents/{fingerprint}/observations — historical discovery metadata including links after migrating and rescanning.

Use Swagger UI to inspect the schemas and manually submit authorized evidence. The report importer provides a repeatable bridge for existing collectors. Do not send provider credentials or actual data in any field. Metadata may itself be sensitive.

## Data flow and storage

Sources -> Python AST + optional manifest -> LangGraph normalization -> Agent.access_links (latest stored snapshot) and Observation.metadata_json (history) -> access API -> dashboard.

Authorized external collector -> evidence report API -> access_reports (timestamped submissions) -> access API -> dashboard. Reports are not overwritten by scans. Review status resets when the repository constructor or traced access metadata changes; ownership stays. Location-only evidence line shifts do not reset the review. Historical external reports are separate from repository review and do not change an approval into an attested permission decision.

Migration 0002 adds the new columns and report table without deleting v0.1 data. Before upgrading an existing installation, back up the PostgreSQL inventory and use the same Compose project name and database volume. Rescan to populate access evidence. Do not run down -v unless deliberately resetting a disposable environment.

## Enterprise extensions (not implemented)

- Read-only IAM policies, roles, trust relationships, groups, workload identities and cloud resource policy evaluation.
- SaaS connector consent/grant inventory, data catalogs and database permission interrogation.
- Runtime event collectors (e.g., OpenTelemetry, audit trails, application logs), with reliable deployment/source identity correlation.
- Effective-permission evaluation accounting for conditions, explicit denies, resource policies, boundaries, delegation, token scope, tenant and deployment context.
- Per-collector authentication, attested evidence provenance, freshness/revocation, tenant-specific authorization, immutable auditing, change alerts and continuous policy reconciliation.

For exact current permissions, an organization must integrate authoritative policy evaluators and verified runtime telemetry for each target environment; static evidence and reports alone are insufficient.
