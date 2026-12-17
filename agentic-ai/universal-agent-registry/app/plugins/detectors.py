"""Deterministic AST heuristics; imports by themselves are not agent evidence."""
import ast
import hashlib
from dataclasses import dataclass
from importlib.metadata import entry_points
from app.schemas import Candidate, Evidence
from app.access import infer_links

RULES = {
    "langgraph": ("LangGraph", {"StateGraph", "MessageGraph", "create_react_agent"}),
    "langchain": ("LangChain", {"create_agent", "AgentExecutor", "create_react_agent"}),
    "crewai": ("CrewAI", {"Agent", "Crew"}),
    "strands": ("Strands Agents", {"Agent"}),
    "agents": ("OpenAI Agents SDK", {"Agent"}),
    "autogen": ("AutoGen", {"AssistantAgent", "ConversableAgent"}),
    "autogen_agentchat": ("AutoGen", {"AssistantAgent"}),
    "pydantic_ai": ("PydanticAI", {"Agent"}),
    "google.adk": ("Google ADK", {"Agent", "LlmAgent", "SequentialAgent"}),
    "semantic_kernel": ("Semantic Kernel", {"ChatCompletionAgent", "OpenAIAssistantAgent"}),
}

@dataclass(frozen=True)
class FrameworkRule:
    module: str
    framework: str
    constructors: frozenset[str]

def load_rules(trusted: tuple[str, ...] = ()) -> dict:
    rules = RULES.copy()
    for entry in entry_points(group="agent_registry.detectors"):
        if entry.name not in trusted:
            continue
        rule = entry.load()()
        if not isinstance(rule, FrameworkRule) or not rule.module or not rule.constructors or rule.module in rules:
            raise ValueError(f"Invalid or duplicate detector: {entry.name}")
        rules[rule.module] = (rule.framework, rule.constructors)
    return rules

def dotted(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return dotted(node.value) + "." + node.attr
    return ""

def analyze(source: bytes, *, source_type: str, source_id: str, source_uri: str,
            path: str, revision: str | None = None, rules: dict | None = None) -> list[Candidate]:
    tree = ast.parse(source, filename=path)
    aliases = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for item in node.names:
                aliases[item.asname or item.name.split(".")[0]] = item.name if item.asname else item.name.split(".")[0]
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            for item in node.names:
                aliases[item.asname or item.name] = node.module + "." + item.name
    parents = {child: parent for parent in ast.walk(tree) for child in ast.iter_child_nodes(parent)}
    candidates = []
    counts = {}
    for call in sorted((n for n in ast.walk(tree) if isinstance(n, ast.Call)), key=lambda n: (n.lineno, n.col_offset)):
        raw = dotted(call.func)
        head, _, rest = raw.partition(".")
        if head not in aliases:
            continue
        fq = aliases[head] + ("." + rest if rest else "")
        for module, (framework, constructors) in (rules if rules is not None else RULES).items():
            if not fq.startswith(module + ".") or fq.split(".")[-1] not in constructors:
                continue
            parent = parents.get(call)
            name = fq.split(".")[-1]
            if isinstance(parent, ast.Assign) and isinstance(parent.targets[0], ast.Name):
                name = parent.targets[0].id
            elif isinstance(parent, ast.AnnAssign) and isinstance(parent.target, ast.Name):
                name = parent.target.id
            scope = []
            cursor = parent
            while cursor in parents:
                if isinstance(cursor, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    scope.append(cursor.name)
                cursor = parents[cursor]
            base = ".".join([*reversed(scope), name])
            key = (framework, base)
            counts[key] = counts.get(key, 0) + 1
            symbol = base if counts[key] == 1 else f"{base}#{counts[key]}"
            digest = hashlib.sha256(ast.dump(call, include_attributes=False).encode()).hexdigest()
            candidates.append(Candidate(name=name, framework=framework, source_type=source_type,
                source_id=source_id, source_uri=source_uri, path=path, symbol=symbol,
                confidence=0.70 if name in {"StateGraph", "MessageGraph"} or fq.endswith(("StateGraph", "MessageGraph")) else 0.85,
                content_hash=digest, revision=revision,
                access_links=infer_links(call, tree, aliases, path, is_module_level=not scope),
                evidence=[Evidence(kind="constructor", path=path, line=call.lineno, detail=fq)]))
            break
    return candidates
