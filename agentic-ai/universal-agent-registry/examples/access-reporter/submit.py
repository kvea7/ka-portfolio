"""Submit normalized, authorized policy or runtime evidence from a JSONL export.
No provider polling, no permission evaluation, no resource probing.
"""
import argparse
import json
import os
from pathlib import Path
from urllib.parse import urlsplit
import httpx
from app.access import AccessReport

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path, help="JSONL lines: agent_id + report")
    args=parser.parse_args()
    url=os.environ.get("REGISTRY_URL", "http://127.0.0.1:8000").rstrip("/")
    parsed=urlsplit(url)
    if parsed.username or parsed.password or parsed.query or parsed.fragment or (
        parsed.scheme!="https" and not (parsed.scheme=="http" and parsed.hostname in {"127.0.0.1","localhost","::1"})):
        raise SystemExit("Use a trusted HTTPS registry or local HTTP registry")
    key=os.environ.get("REGISTRY_API_KEY")
    if not key:
        raise SystemExit("REGISTRY_API_KEY must be set")
    if args.file.stat().st_size>1_000_000:
        raise SystemExit("Input exceeds 1 MB; split the export")
    import re
    failures=0
    sent=0
    with httpx.Client(base_url=url,headers={"X-API-Key":key},timeout=10,follow_redirects=False) as client:
        with args.file.open(encoding="utf-8") as stream:
            for number,line in enumerate(stream,1):
                if not line.strip(): continue
                try:
                    item=json.loads(line)
                    if set(item)!={"agent_id","report"} or not re.fullmatch(r"[a-f0-9]{64}",item["agent_id"]):
                        raise ValueError("Invalid agent ID or fields")
                    report=AccessReport.model_validate(item["report"])
                    response=client.post(f"/api/v1/agents/{item['agent_id']}/access-reports",json=report.model_dump(mode="json"))
                    response.raise_for_status()
                    sent+=1
                except (ValueError,TypeError,KeyError,httpx.HTTPError):
                    failures+=1
                    print(f"Line {number}: not accepted; inspect your sanitized export and registry settings")
    print(f"Accepted: {sent}; failed: {failures}. Re-run safely with unchanged collector references.")
    return 1 if failures else 0

if __name__=="__main__":
    raise SystemExit(main())
