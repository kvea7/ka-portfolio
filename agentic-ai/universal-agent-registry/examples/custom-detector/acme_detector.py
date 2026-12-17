from app.plugins.detectors import FrameworkRule

def rule():
    # Fictional internal framework, supplied only as a learning example.
    return FrameworkRule("acme_agents", "Acme Agents", frozenset({"AgentBuilder"}))
