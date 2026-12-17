# Discovery SDK and extension roadmap

## Two plugin layers

1. A discovery connector returns ScanResult for an authorized source. Implement the DiscoveryPlugin ABC in app/plugins/base.py: name, description, targets(settings), discover(target, settings). The core orchestrator validates the returned model, fingerprints candidates and handles storage.
2. A framework detector matches module prefixes and constructors without executing code. Built-ins live in app/plugins/detectors.py; third-party rule factories return FrameworkRule. The local and GitHub connectors both load explicitly trusted rules.

Standalone connector package entry points:
```toml
[project.entry-points."agent_registry.discovery"]
my_connector = "my_package.connector:MyConnector"
```
Install the package in the same Python environment/image as API and worker, set TRUSTED_PLUGINS=my_connector and restart both. Entry point name must match plugin.name. Do not load unreviewed packages. A detector entry point uses agent_registry.detectors; use examples/custom-detector as a working package.

## Connector development contract

- Use read-only APIs and explicit target allowlists. Do not discover arbitrary hosts or run agents.
- Normalize stable provider-specific identity into Candidate.source_id and path/symbol/framework.
- Use evidence types that are verifiable and never expose secrets; avoid embedding full source or prompts.
- Return bounded batches, warning on truncation, timeouts or skipped resources.
- Raise on source-wide failure; do not silently return an empty inventory.
- Mock all external calls in pytest; add credential-gated integration tests and rate-limit handling.

## Future adapters (not implemented / not registered)

| Connector | Authorized API or signal | Candidate identity |
|---|---|---|
| AWS | Region/account-scoped managed agent inventory APIs | Account/region/resource ARN or resource ID |
| Azure | AI Foundry project-level inventory APIs | Subscription/project/resource ID |
| Google Cloud | Project/location-scoped Vertex agent resources | Full resource name |
| Kubernetes | Namespace-scoped workload and service reads; opt-in labels/annotations | Cluster identity + namespace + workload identity |
| Docker | Authorized daemon metadata; no socket mount by default | Daemon identity and container/workload labels |
| GitLab / Bitbucket / Azure Repos | Read-only tree/blob APIs | Provider/repo ID/path/symbol |
| A2A | Trusted Agent Card URLs with explicit allowlist | Verified card identity; card is self-reported evidence |
| MCP | Authorized server capability metadata | MCP server/tool relationship; server alone is not an agent |
| OpenTelemetry | Structured agent spans and tool-call metadata | Instrumentation agent identity and deployment |
| Java/JS/Go/.NET | Tree-sitter or language-native parsers | Repository/path/symbol |
| n8n/Dify/Flowise | Scoped workflow metadata APIs | Workspace/workflow/node ID |

The cloud/runtime list is a roadmap, not functioning integrations. Use current official provider docs before implementing APIs, as services and authentication requirements change. For a realistic enterprise rollout implement cloud and runtime connectors separately, then link them to source records using trusted deployment annotations.

## Ecosystem metadata adapters
The v0.3 generic CSV activity/catalog adapter and normalized JSON importer are implemented in examples/ecosystem. They ingest authorized exports, not vendor-native source APIs. Provider-specific CASB, IdP, OAuth grants, SaaS audit and MCP/runtime collectors remain future integration work. See [ECOSYSTEM_DISCOVERY.md](ECOSYSTEM_DISCOVERY.md).
