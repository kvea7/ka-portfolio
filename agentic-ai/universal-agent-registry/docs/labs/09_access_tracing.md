# Lab 09 — Agent access tracing and access evidence

**Goal:** identify the difference between inferred relationships, source declarations, policy decisions and observed runtime events. Duration: 45 minutes.

1. Upgrade with migration 0002 (or use a fresh disposable project), start and scan the local sample.
2. In Access tracing select researcher. Inspect lookup_evidence, inferred AWS S3 service-client metadata, unresolved AWS_PROFILE reference and the fictional declared research-reader identity, research catalog and research-documents target.
3. Filter by evidence type and category. Explain why none of the repository relationships constitutes an effective permission grant.
4. Open support and verify ticket_lookup and example.invalid destination evidence—no repository scan contacts that domain.
5. Inspect samples/agent-access.json and change one DECLARED demo action in a disposable copy. Rescan the same configured mount. Review the change, verify review_required resets and the old observation is retained.
6. Submit an illustrative report via Swagger UI or the Access tracing form. Use collector demo-lab, reference lab-event-1, deployment demo, kind data, resource demo:research-documents, via_identity demo:role/research-reader, action s3:GetObject, evidence type policy_snapshot, outcome allowed and a current/past timezone-aware timestamp. Do not claim this fictional example is real authorization.
7. Submit the same report again and observe idempotency. Change the outcome with a new reference to represent a later separate evidence report. Rescan; reports remain.
8. Run tests: python -m pytest -q tests/test_access.py. Review how static secret-literal suppression and exact manifest selectors are tested.

Exercise: design a verified, read-only IAM collector that evaluates scoped resource permissions and feeds reports. Discuss deployment identity correlation, policy conditions, freshness, audit protection, explicit denies, and why observed success is not a universal future authorization.
