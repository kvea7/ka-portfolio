"""Optional periodic discovery client. One replica; API remains the authorization boundary."""
import os
import time
import httpx
from app.config import settings

def cycle(client: httpx.Client):
    plugins = client.get("/api/v1/plugins")
    plugins.raise_for_status()
    jobs = client.get("/api/v1/discovery/jobs", params={"limit":100})
    jobs.raise_for_status()
    active = {(j["plugin"],j["target"]) for j in jobs.json() if j["status"] in {"queued","running"}}
    for plugin in plugins.json():
        for target in plugin["targets"]:
            if (plugin["name"],target) in active:
                continue
            response=client.post("/api/v1/discovery/jobs",json={"plugin":plugin["name"],"target":target})
            response.raise_for_status()
            print("Submitted discovery job",response.json()["id"],flush=True)

def main():
    if not settings.api_key:
        raise RuntimeError("REGISTRY_API_KEY must be configured")
    interval=int(os.getenv("SCAN_INTERVAL_SECONDS","3600"))
    if interval < 60:
        raise ValueError("Scan interval must be at least 60 seconds")
    with httpx.Client(base_url=os.getenv("REGISTRY_URL","http://127.0.0.1:8000"),
                      headers={"X-API-Key":settings.api_key},timeout=60) as client:
        while True:
            try:
                cycle(client)
            except (httpx.HTTPError, ValueError) as exc:
                print("Discovery scheduling error:",type(exc).__name__,flush=True)
            time.sleep(interval)

if __name__=="__main__":
    main()
