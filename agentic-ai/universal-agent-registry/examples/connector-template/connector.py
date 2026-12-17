"""Future provider adapter scaffold — intentionally not registered or functional.

Copy to a separately installed, reviewed package. Fill in provider API calls using
the current official SDK and explicit read-only permissions. Do not advertise
the connector as installed until all contract tests pass.
"""
from app.config import Settings
from app.plugins.base import DiscoveryPlugin
from app.schemas import ScanResult

class FutureProviderConnector(DiscoveryPlugin):
    name = "future-provider"
    description = "Scaffold only — no live provider implementation"

    def targets(self, settings: Settings) -> list[str]:
        # Replace with explicit account/project/cluster allowlist.
        return []

    def discover(self, target: str, settings: Settings) -> ScanResult:
        # 1. Confirm target authorization and scoped identity.
        # 2. Enumerate pages using provider SDK; enforce timeout and bounds.
        # 3. Normalize provider metadata into Candidate records with evidence.
        # 4. Set ScanResult.warnings for partial coverage or unsupported items.
        # 5. Raise for source-wide failure. Never execute an agent.
        raise NotImplementedError("Provider enumeration is not implemented")
