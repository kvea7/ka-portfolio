# Lab 04 — LangGraph orchestration

**Goal:** learn typed workflow state and node boundaries. Duration: 35 minutes.

1. Read app/workflow.py: discover -> normalize_and_fingerprint -> persist.
2. Print the graph:
```bash
python - <<'PY'
from app.workflow import graph
print(graph.get_graph().draw_mermaid())
PY
```
3. Follow run_job: queued -> running; observe job record status using the API.
4. Read test_partial_and_failed in tests/test_api.py. Run it:
```bash
python -m pytest -q tests/test_api.py -k partial
```
5. Prototype a new pure node checking candidate metadata (no LLM). Route low-confidence results to review_required, rather than rejecting them. Write tests before adding to the graph.

Expected: Mermaid workflow prints three nodes; partial/failed tests pass; errors don't leak exception content.
Exercise: sketch a conditional future enrichment node with explicit confidence threshold and budget. Explain why database transactions are isolated to the persistence node.
Reading: https://docs.langchain.com/oss/python/langgraph/graph-api.
