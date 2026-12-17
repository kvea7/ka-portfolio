import os
from dataclasses import dataclass, field
from pathlib import Path

def csv_env(name: str) -> tuple[str, ...]:
    return tuple(x.strip() for x in os.getenv(name, "").split(",") if x.strip())

@dataclass(frozen=True)
class Settings:
    database_url: str = field(default_factory=lambda: os.getenv("DATABASE_URL", "sqlite:///./registry.db"))
    redis_url: str = field(default_factory=lambda: os.getenv("REDIS_URL", "redis://localhost:6379/0"))
    api_key: str = field(default_factory=lambda: os.getenv("REGISTRY_API_KEY", ""))
    scan_root: Path = field(default_factory=lambda: Path(os.getenv("SCAN_ROOT", "samples")).resolve())
    github_repos: tuple[str, ...] = field(default_factory=lambda: csv_env("GITHUB_REPOS"))
    trusted_plugins: tuple[str, ...] = field(default_factory=lambda: csv_env("TRUSTED_PLUGINS"))
    trusted_detectors: tuple[str, ...] = field(default_factory=lambda: csv_env("TRUSTED_DETECTORS"))
    queue_mode: str = field(default_factory=lambda: os.getenv("QUEUE_MODE", "redis"))
    max_files: int = 500
    max_bytes: int = 256_000

settings = Settings()
