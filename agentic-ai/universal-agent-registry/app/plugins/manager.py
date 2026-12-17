from importlib.metadata import entry_points
from app.config import Settings
from app.plugins.base import DiscoveryPlugin
from app.plugins.local import LocalRepository
from app.plugins.github import GitHubRepository

def load_plugins(settings: Settings) -> dict[str, DiscoveryPlugin]:
    plugins = {p.name: p for p in (LocalRepository(), GitHubRepository())}
    for entry in entry_points(group="agent_registry.discovery"):
        if entry.name not in settings.trusted_plugins:
            continue
        plugin = entry.load()()
        if not isinstance(plugin, DiscoveryPlugin) or plugin.name != entry.name or plugin.name in plugins:
            raise ValueError(f"Invalid or duplicate plugin: {entry.name}")
        plugins[plugin.name] = plugin
    return plugins
