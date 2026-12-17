# Lab 03 — Identity, deduplication and provenance

**Goal:** understand why identity differs from content revision. Duration: 35 minutes.

1. Run one scan through the Dashboard, approve researcher and set owner.
2. Scan again. Inventory count remains five. Agent detail shows at least two observations; unchanged approval remains.
3. In a disposable source directory, add a blank line above researcher. Scan again using the same mount; fingerprint remains stable (do not change configured root).
4. Change one constructor argument, such as goal. Scan again. The content hash changes but the fingerprint remains stable, ownership survives and review_required is restored.
5. Inspect /api/v1/agents/{fingerprint}/observations. Compare evidence line and content_hash.

Expected: same candidate identity across whitespace shifts and constructor edits; new observations; review reset on constructor change.
Exercise: rename researcher to lead. Predict that this creates a new identity and does not delete the prior record. Explain cross-repo correlation limitations.
Run: python -m pytest -q tests/test_api.py tests/test_detection.py
Reading: https://docs.python.org/3/library/hashlib.html and https://docs.sqlalchemy.org/en/20/dialects/postgresql.html#insert-on-conflict-upsert.
