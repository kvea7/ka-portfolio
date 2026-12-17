# Lab 07 — Redis, worker, PostgreSQL and recurring discovery

**Goal:** follow queue lifecycle and persistence in a multi-container deployment. Duration: 40 minutes.

1. Start Docker Compose. Inspect `docker compose ps` and `docker compose logs worker`.
2. Stop the worker via `docker compose stop worker`. Submit one local scan. It should remain queued while API and Redis are healthy.
3. Restart via `docker compose start worker`. Poll until completed.
4. Inspect DB from psql:
```bash
docker compose exec db psql -U registry -d registry -c "SELECT status, count(*) FROM jobs GROUP BY status;"
docker compose exec db psql -U registry -d registry -c "SELECT framework, count(*) FROM agents GROUP BY framework;"
docker compose exec redis redis-cli LLEN rq:queue:discovery
```
5. Set SCAN_INTERVAL_SECONDS=60 in .env, enable the scheduled profile, watch job rows increase for a few minutes. Stop scheduler and restore interval.
6. Review .github/workflows/ci.yml and understand how CI launches Postgres/Redis and tests the queue.

Expected: jobs persist, worker drains queue, repeated scan observations accumulate, candidate count stable. Do not test against production or remove volumes with valuable inventory.
Exercise: design a transactional outbox, stale-job timeout and distributed lock for several scheduler replicas.
Reading: https://python-rq.org/docs/ and https://redis.io/docs/latest/.
