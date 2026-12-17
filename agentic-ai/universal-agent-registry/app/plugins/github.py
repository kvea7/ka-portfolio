import base64
import os
import re
from urllib.parse import quote
import httpx
from app.plugins.base import DiscoveryPlugin
from app.plugins.detectors import analyze, load_rules
from app.plugins.local import SKIP
from app.schemas import ScanResult
from app.access import MANIFEST, apply_manifest
from app.config import Settings

class GitHubRepository(DiscoveryPlugin):
    name = "github"
    description = "GitHub.com read-only scan of allowlisted repositories (default branch)"

    def targets(self, settings: Settings) -> list[str]:
        return [r for r in settings.github_repos if re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", r) and all(p not in {".", ".."} for p in r.split("/"))]

    def discover(self, target: str, settings: Settings) -> ScanResult:
        if target not in self.targets(settings):
            raise ValueError("Target not authorized")
        result = ScanResult()
        rules = load_rules(settings.trusted_detectors)
        headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
        if token := os.getenv("GITHUB_TOKEN"):
            headers["Authorization"] = f"Bearer {token}"
        with httpx.Client(base_url="https://api.github.com", headers=headers, timeout=15, follow_redirects=False) as client:
            def get(path, **params):
                response = client.get(path, params=params)
                response.raise_for_status()
                return response.json()
            repo = get(f"/repos/{target}")
            branch = quote(repo["default_branch"], safe="")
            commit = get(f"/repos/{target}/commits/{branch}")
            revision = commit["sha"]
            tree = get(f"/repos/{target}/git/trees/{commit['commit']['tree']['sha']}", recursive="1")
            if tree.get("truncated"):
                result.warnings.append("GitHub tree truncated; inventory is incomplete")
            manifest_items = [item for item in tree["tree"] if item["path"] == MANIFEST]
            for item in sorted(tree["tree"], key=lambda x: x["path"]):
                path = item["path"]
                if item["type"] != "blob" or item.get("mode") not in {"100644", "100755"} or not path.endswith(".py") or any(p in SKIP or p.startswith(".") for p in path.split("/")):
                    continue
                if result.files_scanned >= settings.max_files:
                    result.warnings.append("File limit reached; inventory is incomplete")
                    break
                result.files_scanned += 1
                if item.get("size", 0) > settings.max_bytes:
                    result.warnings.append(f"Skipped oversized file: {path}")
                    continue
                try:
                    blob = get(f"/repos/{target}/git/blobs/{item['sha']}")
                    if blob["encoding"] != "base64":
                        raise ValueError("Unsupported encoding")
                    data = base64.b64decode(blob["content"])
                    if len(data) > settings.max_bytes:
                        raise ValueError("Oversized file")
                    result.candidates.extend(analyze(data, source_type="github",
                        source_id=str(repo["id"]), source_uri=f"https://github.com/{target}/blob/{revision}/{quote(path)}",
                        path=path, revision=revision, rules=rules))
                except (httpx.HTTPError, ValueError, SyntaxError, UnicodeError, KeyError, RecursionError):
                    result.warnings.append(f"Skipped inaccessible or invalid file: {path}")
                    if len(result.warnings) >= 25:
                        result.warnings.append("Stopped after repeated warnings")
                        break
            if manifest_items:
                try:
                    item = manifest_items[0]
                    if item.get("type") != "blob" or item.get("mode") not in {"100644", "100755"} or item.get("size", 0) > settings.max_bytes:
                        raise ValueError("Invalid manifest")
                    blob = get(f"/repos/{target}/git/blobs/{item['sha']}")
                    if blob["encoding"] != "base64":
                        raise ValueError("Unsupported manifest format")
                    data = base64.b64decode(blob["content"])
                    if len(data) > settings.max_bytes:
                        raise ValueError("Oversized manifest")
                    apply_manifest(result, data)
                except (httpx.HTTPError, ValueError, KeyError):
                    result.warnings.append("Access manifest inaccessible or oversized")
        return result
