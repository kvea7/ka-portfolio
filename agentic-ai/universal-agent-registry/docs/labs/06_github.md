# Lab 06 — GitHub repository discovery

**Goal:** authorize and scan source through a provider API. Duration: 35 minutes.

1. Run python -m pytest -q tests/test_github.py. It uses a mocked commit, tree and blob, including a truncated tree warning.
2. In an authorized test repository put one static agent fixture (e.g. samples/agents/crewai_agent.py).
3. Follow the GitHub steps in docs/INSTALLATION.md, adding your own owner/repo to GITHUB_REPOS; keep tokens out of git.
4. Scan via the github connector. Verify evidence path, pinned commit URL and revision.
5. Commit a constructor argument change and scan again. Identity should stay unchanged.
6. Try an unlisted repository in the API; expect 400. Revoke test token when done if created specifically for the lab.

Expected: mock test passes. Live scan requires accessible repository, credentials where necessary, network access and rate-limit budget. Local and GitHub records do not merge across source types.
Exercise: design a GitLab adapter using the same Candidate schema. Explain why truncated results cannot be used to retire missing agents.
Reading: https://docs.github.com/en/rest/git/trees and https://docs.github.com/en/rest/git/blobs.
