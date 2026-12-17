# External access evidence reporter

The sample reporter accepts normalized JSONL records from an **authorized external collector**, validates them, and submits each report to the registry. It is an ingestion bridge, not a cloud connector or a permission evaluator. For production exports, use an approved collector that can map runtime/deployment IDs to the correct registry fingerprint and attach evidence of policy evaluation or an actual runtime event.

Each line has the format (replace placeholders with an actual registered fingerprint, appropriate timestamp, and authorized evidence):
```json
{"agent_id":"REPLACE_WITH_64_HEX_REGISTRY_FINGERPRINT","report":{"kind":"data","resource":"demo:bucket","action":"s3:GetObject","via_identity":"demo:role/research-reader","via_tool":"lookup_evidence","evidence_type":"policy_snapshot","outcome":"allowed","collector":"demo-policy-export","reference":"snapshot-demo:edge-1","deployment":"demo","observed_at":"2026-01-01T00:00:00Z"}}
```

This is illustrative, not a live permission report. Use a unique collector/reference pair per relationship; an unchanged report is idempotent and a conflicting reference is rejected. Keep all identifiers metadata-only; never include actual data, prompts, secrets, tokens, headers, signed URLs or sensitive free text.

Run with the registry started, Python package installed, and REGISTRY_API_KEY exported in a local terminal:
```bash
python examples/access-reporter/submit.py access-events.jsonl
```

REGISTRY_URL defaults to http://127.0.0.1:8000. For a remote authorized deployment, supply a trusted HTTPS URL; the application requires further authentication, authorization, isolation and transport hardening before remote use. This reporter does not follow redirects. The importer prints counts rather than request bodies or credentials.
