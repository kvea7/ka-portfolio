"""Evidence-first access mapping. Never resolve credentials or probe resources."""
from datetime import datetime, timezone
import ast
import json
import re
from hashlib import sha256
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator
from urllib.parse import urlsplit

# Only bounded metadata identifiers, never arbitrary payloads, credentials, or URLs
# with query strings/user info. This is a guardrail, not a general secret detector.
Label = Annotated[str, StringConstraints(min_length=1, max_length=240, pattern=r"^[A-Za-z0-9_.:/@*+# -]+$")]
Kind = Literal["identity", "data", "application", "tool"]
Basis = Literal["inferred", "declared"]
MANIFEST = "agent-access.json"

class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")

class LinkSpec(Strict):
    kind: Kind
    resource: Label
    action: Label = "unknown"
    via_identity: Label | None = None
    via_tool: Label | None = None

    @field_validator("resource", "action", "via_identity", "via_tool")
    @classmethod
    def no_credentials(cls, v):
        if v is not None and ("://" in v and "@" in v or re.search(r"(?i)(ghp_|github_pat_|sk-)[A-Za-z0-9_\-]{15,}|(?:AKIA|ASIA)[A-Z0-9]{16}", v)):
            raise ValueError("Supply metadata identifiers, not credentials")
        return v

class AccessLink(LinkSpec):
    basis: Basis
    evidence_ref: str
    evidence_line: int = Field(default=0, ge=0)
    signal: Literal["tool_binding", "service_client", "http_call", "credential_reference", "manifest"]

class ManifestAgent(Strict):
    path: Label
    symbol: Label
    framework: Label
    links: list[LinkSpec] = Field(max_length=100)

class AccessManifest(Strict):
    version: Literal[1]
    agents: list[ManifestAgent] = Field(max_length=500)

    @model_validator(mode="after")
    def unique(self):
        keys = {(a.path, a.symbol, a.framework) for a in self.agents}
        if len(keys) != len(self.agents):
            raise ValueError("Duplicate agent selectors")
        return self

class AccessReport(LinkSpec):
    kind: Kind
    evidence_type: Literal["policy_snapshot", "runtime_event"]
    outcome: Literal["allowed", "denied", "unknown", "succeeded"]
    collector: Label
    reference: Label
    observed_at: datetime
    deployment: Label

    @field_validator("collector", "reference", "deployment")
    @classmethod
    def validate_report_label(cls, v):
        return LinkSpec.no_credentials(v)

    @model_validator(mode="after")
    def valid_report(self):
        if self.observed_at.tzinfo is None or self.observed_at.utcoffset() is None:
            raise ValueError("Timestamp must include timezone")
        if self.observed_at > datetime.now(timezone.utc):
            raise ValueError("Timestamp must not be in the future")
        if self.evidence_type == "policy_snapshot" and self.outcome == "succeeded":
            raise ValueError("Policy snapshots use allowed, denied or unknown")
        if self.evidence_type == "runtime_event" and self.outcome == "allowed":
            raise ValueError("Runtime evidence uses succeeded, denied or unknown")
        if self.kind in {"data", "application"} and not self.via_identity:
            raise ValueError("Data/application reports must identify the principal")
        return self

def canonical_links(links):
    return sorted({json.dumps(l.model_dump(mode="json"), sort_keys=True, separators=(",", ":")) for l in links})

def access_hash(links):
    # Evidence line moves are not permission changes. Include basis, resource,
    # action, tool/identity, signal; do not hash line locations.
    values = {json.dumps(l.model_dump(mode="json", exclude={"evidence_line", "evidence_ref"}), sort_keys=True) for l in links}
    return sha256(json.dumps(sorted(values)).encode()).hexdigest()

def apply_manifest(result, data: bytes):
    """Bind declarations to exact discovered source path/symbol/framework, never guess."""
    try:
        manifest = AccessManifest.model_validate_json(data)
    except ValueError:
        result.warnings.append("Invalid access manifest; declarations not loaded")
        return
    grouped = {}
    for c in result.candidates:
        grouped.setdefault((c.path, c.symbol, c.framework), []).append(c)
    for item in manifest.agents:
        matches = grouped.get((item.path, item.symbol, item.framework), [])
        if len(matches) != 1:
            result.warnings.append("Access manifest contains an unmatched or ambiguous agent selector")
            continue
        candidate = matches[0]
        candidate.access_links.extend(AccessLink(**link.model_dump(), basis="declared", evidence_ref=MANIFEST,
                                                 signal="manifest") for link in item.links)

def dotted(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        base = dotted(node.value)
        return base + "." + node.attr if base else ""
    return ""

def resolved(node, aliases):
    raw = dotted(node)
    first, _, tail = raw.partition(".")
    return aliases.get(first, "") + ("." + tail if tail else "") if first in aliases else ""

SERVICES = {
    "s3": ("AWS S3", "S3 object scope unknown"),
    "dynamodb": ("AWS DynamoDB", "DynamoDB table scope unknown"),
    "secretsmanager": ("AWS Secrets Manager", "Secret resource scope unknown"),
    "bedrock-runtime": ("AWS Bedrock Runtime", None),
    "lambda": ("AWS Lambda", None),
    "sqs": ("AWS SQS", "Queue scope unknown"),
    "sts": ("AWS STS", None),
}
CREDENTIAL_NAMES = {
    "AWS_PROFILE", "AWS_ROLE_ARN", "AWS_ACCESS_KEY_ID", "AWS_SESSION_TOKEN",
    "AZURE_CLIENT_ID", "AZURE_TENANT_ID", "AZURE_CLIENT_SECRET",
    "GOOGLE_APPLICATION_CREDENTIALS", "OPENAI_API_KEY", "GITHUB_TOKEN",
}
HTTP_METHODS = {"get", "post", "put", "patch", "delete", "head"}

def infer_links(agent_call, tree, aliases, path, is_module_level):
    """Recognize explicitly attached tools and a few direct call patterns.
    No call execution, secret values, global dependency attribution, or access claims.
    """
    links = []
    known_defs = {}
    for n in tree.body:
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            known_defs.setdefault(n.name, []).append(n)
    def add(kind, resource, action, line, signal, via_tool=None):
        try:
            links.append(AccessLink(kind=kind, resource=resource, action=action,
                basis="inferred", evidence_ref=path, evidence_line=line,
                signal=signal, via_tool=via_tool))
        except ValueError:
            pass
    for kw in agent_call.keywords:
        if kw.arg != "tools" or not isinstance(kw.value, (ast.List, ast.Tuple)):
            continue
        for item in kw.value.elts[:50]:
            tool = dotted(item)
            if not tool:
                continue
            add("tool", tool, "invoke", item.lineno, "tool_binding")
            # Conservative module-scope association; do not ascribe global imports
            # or other tools' calls to this agent.
            if not is_module_level or not isinstance(item, ast.Name) or len(known_defs.get(tool, [])) != 1:
                continue
            function = known_defs[tool][0]
            visited = []
            stack = list(function.body)
            while stack:
                node = stack.pop()
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Lambda)):
                    continue
                visited.append(node)
                stack.extend(ast.iter_child_nodes(node))
            for call in (n for n in visited if isinstance(n, ast.Call)):
                fq = resolved(call.func, aliases)
                lit = call.args[0].value if call.args and isinstance(call.args[0], ast.Constant) and isinstance(call.args[0].value, str) else None
                if fq in {"boto3.client", "boto3.resource"} and lit in SERVICES:
                    app, data = SERVICES[lit]
                    add("application", app, "client_configured", call.lineno, "service_client", tool)
                    if data:
                        add("data", data, "unknown", call.lineno, "service_client", tool)
                elif fq in {"os.getenv", "os.environ.get"} and lit in CREDENTIAL_NAMES:
                    add("identity", f"{lit} reference - principal unknown", "unknown", call.lineno, "credential_reference", tool)
                elif fq.partition(".")[0] in {"requests", "httpx"} and fq.split(".")[-1] in HTTP_METHODS and lit:
                    try:
                        url = urlsplit(lit)
                        if url.scheme in {"http", "https"} and url.hostname and not url.username and not url.password:
                            # DELIBERATELY no path, query, body, headers or credentials.
                            add("application", url.hostname, fq.split(".")[-1].upper(), call.lineno, "http_call", tool)
                    except ValueError:
                        pass
    # Prevent giant trace documents; represent only first 100 deterministic signals.
    return [AccessLink.model_validate_json(x) for x in canonical_links(links)[:100]]
