"""Import a normalized authorized export; no live connector credentials are needed."""
import json
import os
import sys
from pathlib import Path
import httpx

def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python examples/ecosystem/import_snapshot.py snapshot.json")
    p = Path(sys.argv[1])
    if p.stat().st_size > 2_000_000:
        raise SystemExit("Snapshot exceeds 2 MB")
    key = os.environ["REGISTRY_API_KEY"]
    base = os.getenv("REGISTRY_URL","http://127.0.0.1:8000").rstrip("/")
    with httpx.Client(timeout=30, follow_redirects=False, trust_env=False) as client:
        resp = client.post(base+"/api/v1/ecosystem/snapshots",json=json.loads(p.read_text()),
                           headers={"X-API-Key":key})
        resp.raise_for_status()
        print(json.dumps(resp.json(),indent=2))

if __name__ == "__main__":
    main()
