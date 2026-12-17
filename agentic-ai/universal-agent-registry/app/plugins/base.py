from abc import ABC, abstractmethod
from app.config import Settings
from app.schemas import ScanResult

class DiscoveryPlugin(ABC):
    """Trusted, read-only connector. Never execute discovered source."""
    name: str
    description: str

    @abstractmethod
    def discover(self, target: str, settings: Settings) -> ScanResult:
        ...

    @abstractmethod
    def targets(self, settings: Settings) -> list[str]:
        """Return explicitly authorized scan targets."""
        ...
