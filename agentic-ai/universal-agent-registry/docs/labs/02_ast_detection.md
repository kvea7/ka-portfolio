# Lab 02 — Static analysis and framework discovery

**Goal:** detect agent constructors using Python's AST and distinguish weak/strong evidence. Duration: 30 minutes.

1. Examine samples/agents. The sample source files are fixtures; do not attempt to import them.
2. Run:
```bash
python -m pytest -q tests/test_detection.py
python - <<'PY'
from app.plugins.detectors import analyze
code = b"import strands as s\nmy_agent = s.Agent()"
for item in analyze(code, source_type="local", source_id="lab", source_uri="local:agent.py", path="agent.py"):
    print(item.model_dump_json(indent=2))
PY
```
3. Replace the constructor with a simple import; observe an empty result.
4. Create a fixture containing two agent constructors, then add a test verifying two unique symbols.
5. Explain why dynamic imports, variable shadowing and custom wrappers may evade or mislead the detector.

Expected: recognized Strands candidate with constructor evidence; import only yields none; multiple distinct assignments have distinct identities.
Exercise: add a framework rule for an internal framework using Lab 05.
Reading: https://docs.python.org/3/library/ast.html.
