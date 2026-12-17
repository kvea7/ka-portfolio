# Lab 05 — Plugin SDK and custom framework rule

**Goal:** extend the registry independently of core code. Duration: 40 minutes.

Use native development mode in a disposable copy. The Acme package is a fictional framework detector, not an actual execution framework.

1. Install the main project and example:
```bash
python -m pip install -e ".[dev]"
python -m pip install -e examples/custom-detector
export TRUSTED_DETECTORS=acme
```
2. Create samples/agents/acme_demo.py containing:
```python
from acme_agents import AgentBuilder as Builder
custom = Builder()
```
3. Verify the detector directly:
```bash
python - <<'PY'
from app.config import Settings
from app.plugins.local import LocalRepository
r=LocalRepository().discover(".", Settings())
print([(a.name,a.framework) for a in r.candidates])
PY
```
4. Restart API and scan. Expect Acme Agents in the registry. Disable TRUSTED_DETECTORS and restart; a direct scan no longer finds Acme (registry retains history).
5. Remove acme_demo.py and uninstall registry-example-detector after the lab.

Expected: custom record appears only when the rule is explicitly trusted.
Exercise: read app/plugins/base.py, then sketch a connector package with a static authorized-source list and ScanResult. For convenience, start with an offline JSON manifest fixture, then move to a real read-only provider API in a separate implementation.
Reading: https://packaging.python.org/en/latest/specifications/entry-points/.
