# Lab 08 — Dashboard, automated tests and deployment pipeline

**Goal:** validate the full stack and practice continuous integration. Duration: 45 minutes.

1. Open dashboard, start local scan, inspect framework distribution.
2. Search/filter records, open evidence drawer, update review, export page JSON. Verify results via API.
3. Run:
```bash
python -m pytest -q
cd frontend
npm ci
npm run build
```
4. Push a disposable copy to your own GitHub repository with Actions enabled. CI runs backend with real PostgreSQL and Redis services, build and Docker Compose smoke check.
5. Deliberately introduce a failing test in a branch, inspect CI failure, fix it, and open a pull request. Never commit .env or tokens.
6. Bonus: write browser E2E tests for scan and review, configure dependency checks, add immutable audit logging, and plan OIDC/RBAC.

Expected: local suite passes apart from live Redis test if unavailable, frontend bundles, service-container and Compose checks execute in CI. Check current CI results rather than assuming success.
Reading: https://docs.github.com/en/actions and https://react.dev/learn.
