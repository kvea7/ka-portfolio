import os
from pathlib import Path
from app.plugins.base import DiscoveryPlugin
from app.plugins.detectors import analyze, load_rules
from app.schemas import ScanResult
from app.access import MANIFEST, apply_manifest
from app.config import Settings

SKIP = {".git", ".venv", "venv", "node_modules", "__pycache__", ".tox", "build", "dist"}

class LocalRepository(DiscoveryPlugin):
    name = "local"
    description = "Read-only Python AST scan of configured mounted repositories"

    def targets(self, settings: Settings) -> list[str]:
        return ["."]

    def discover(self, target: str, settings: Settings) -> ScanResult:
        if target not in self.targets(settings):
            raise ValueError("Target not authorized")
        root = settings.scan_root
        if not root.is_dir():
            raise ValueError("Scan root is missing")
        result = ScanResult()
        rules = load_rules(settings.trusted_detectors)
        def finish():
            manifest = root / MANIFEST
            if manifest.exists() or manifest.is_symlink():
                try:
                    if manifest.is_symlink() or not manifest.is_file() or not manifest.resolve().is_relative_to(root):
                        raise ValueError("Invalid manifest")
                    with manifest.open("rb") as stream:
                        data = stream.read(settings.max_bytes + 1)
                    if len(data) > settings.max_bytes:
                        raise ValueError("Oversized manifest")
                    apply_manifest(result, data)
                except (OSError, ValueError):
                    result.warnings.append("Access manifest unreadable or oversized")
            return result
        def on_error(_):
            result.warnings.append("A directory could not be read")
        for directory, dirs, files in os.walk(root, followlinks=False, onerror=on_error):
            dirs[:] = sorted(d for d in dirs if d not in SKIP and not d.startswith(".") and not (Path(directory)/d).is_symlink())
            for filename in sorted(files):
                if not filename.endswith(".py") or filename.startswith("."):
                    continue
                if result.files_scanned >= settings.max_files:
                    result.warnings.append("File limit reached; inventory is incomplete")
                    return finish()
                file = Path(directory)/filename
                if file.is_symlink() or not file.resolve().is_relative_to(root) or not file.is_file():
                    continue
                relative = file.relative_to(root).as_posix()
                result.files_scanned += 1
                try:
                    with file.open("rb") as stream:
                        data = stream.read(settings.max_bytes + 1)
                    if len(data) > settings.max_bytes:
                        result.warnings.append(f"Skipped oversized file: {relative}")
                        continue
                    result.candidates.extend(analyze(data, source_type="local", source_id=str(root),
                        source_uri=f"local:{relative}", path=relative, rules=rules))
                except (OSError, SyntaxError, UnicodeError, ValueError, RecursionError):
                    result.warnings.append(f"Skipped unreadable or invalid Python: {relative}")
        return finish()
