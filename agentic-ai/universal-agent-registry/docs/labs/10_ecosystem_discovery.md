# Lab 10 — Ecosystem discovery and toxic combinations

1. Start platform, scan local samples, open Ecosystem map and select the repository registry. Click agents and explore directed evidence relationships.
2. Import examples/ecosystem/demo-snapshot.json. Inspect the nine fictional assets and ten edge relationships.
3. Search for Demo analyst. Follow the usage edge to Unapproved AI assistant. Inspect the CRM-to-sync integration.
4. Review the toxic candidates. Expect two critical combinations (research agent and sync connector), shadow AI/SaaS candidates and an unapproved administration candidate. Inspect each exact relationship reference. These are hypothetical, not verified security incidents.
5. Repeat import. Snapshot ID remains the same. Export graph JSON. Change the reference before importing edited evidence; the original snapshot stays intact.
6. Run the CSV adapter command from docs/ECOSYSTEM_DISCOVERY.md; repeat with a different reference and without catalog. Missing sanction classifications stay unknown and no shadow or toxic combination is produced.
7. Run `python -m pytest -q tests/test_ecosystem.py`. Review scope isolation, evidence validation, idempotency and explicit registry matching.
