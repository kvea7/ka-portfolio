"""Scoped, evidence-first AI/SaaS inventory. No live authorization or data probing."""
from datetime import datetime, timezone
from hashlib import sha256
import json
from typing import Literal
from pydantic import Field, model_validator, field_validator
from app.access import Strict, Label, LinkSpec

NodeKind = Literal["agent", "ai_app", "saas_app", "application", "integration", "user", "identity", "data", "tool"]
Relation = Literal["uses", "runs_as", "reads", "writes", "sends_to", "integrates_with", "invokes", "administers"]
Basis = Literal["observed", "declared", "reported_policy", "inferred"]

class Node(Strict):
    id: Label
    name: Label
    kind: NodeKind
    approval: Literal["approved", "unapproved", "unknown"] = "unknown"
    sensitivity: Literal["public", "internal", "sensitive", "restricted", "unknown"] = "unknown"
    boundary: Literal["internal", "external", "unknown"] = "unknown"
    agent_fingerprint: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")

    @model_validator(mode="after")
    def valid(self):
        if self.agent_fingerprint and self.kind != "agent":
            raise ValueError("Only an agent may link to a registry fingerprint")
        if self.sensitivity != "unknown" and self.kind != "data":
            raise ValueError("Sensitivity applies only to data")
        for label in (self.id, self.name):
            LinkSpec.no_credentials(label)
        return self

class Edge(Strict):
    id: Label
    source: Label
    target: Label
    relation: Relation
    basis: Basis
    reference: Label

    @field_validator("id", "source", "target", "reference")
    @classmethod
    def safe_label(cls, value):
        return LinkSpec.no_credentials(value)

class Snapshot(Strict):
    scope: Label
    collector: Label
    reference: Label
    observed_at: datetime
    nodes: list[Node] = Field(min_length=1, max_length=500)
    edges: list[Edge] = Field(max_length=1500)

    @model_validator(mode="after")
    def valid(self):
        for value in (self.scope, self.collector, self.reference):
            LinkSpec.no_credentials(value)
        if self.observed_at.utcoffset() is None or self.observed_at > datetime.now(timezone.utc):
            raise ValueError("Supply a timezone-aware timestamp not in the future")
        self.observed_at = self.observed_at.astimezone(timezone.utc)
        nodes = {n.id: n for n in self.nodes}
        if len(nodes) != len(self.nodes) or len({e.id for e in self.edges}) != len(self.edges):
            raise ValueError("Duplicate node or edge ID")
        if any(e.source not in nodes or e.target not in nodes or e.source == e.target for e in self.edges):
            raise ValueError("Edges must join two distinct nodes in this snapshot")
        return self

def digest(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()

def snapshot_id(snapshot):
    return digest([snapshot.scope, snapshot.collector, snapshot.reference])

def canonical(snapshot):
    value = snapshot.model_dump(mode="json")
    value["nodes"].sort(key=lambda n: n["id"])
    value["edges"].sort(key=lambda e: e["id"])
    return value

APPS = {"agent", "ai_app", "saas_app", "application", "integration"}
ACTORS = APPS | {"user", "identity", "tool"}
SHADOW = {"agent", "ai_app", "saas_app", "integration"}

def analyze(nodes, edges):
    """Deterministic candidate findings; every result cites exact graph edges.
    Only one snapshot is evaluated, no joining on names or across scopes/time."""
    by_id = {n["id"]: n for n in nodes}
    outgoing = {}
    incoming = {}
    for e in edges:
        outgoing.setdefault(e["source"], []).append(e)
        incoming.setdefault(e["target"], []).append(e)
    findings = []
    seen = set()
    truncated = False

    def add(rule, severity, subject, ids, ev, message):
        nonlocal truncated
        key = (rule, subject, tuple(sorted(ids)), tuple(sorted(e["id"] for e in ev)))
        if key in seen:
            return
        if len(findings) >= 1000:
            truncated = True
            return
        seen.add(key)
        findings.append({"id": digest(key), "rule": rule, "severity": severity,
            "subject": subject, "node_ids": sorted(set(ids)),
            "edge_ids": sorted({e["id"] for e in ev}), "message": message,
            "evidence_status": "reported_observed" if all(e["basis"] == "observed" for e in ev) else "potential",
            "effective_access": "unknown"})

    for n in nodes:
        nid = n["id"]
        if n["kind"] in SHADOW and n["approval"] == "unapproved":
            for e in incoming.get(nid, []):
                if e["relation"] in {"uses","integrates_with","invokes","sends_to"} and by_id[e["source"]]["kind"] in ACTORS:
                    add("shadow_ai" if n["kind"] in {"agent","ai_app"} else "shadow_saas",
                        "high", nid, [nid,e["source"]], [e],
                        "Reported unapproved service is connected to an actor; validate sanction and use.")
        if n["kind"] not in ACTORS:
            continue
        read = [e for e in outgoing.get(nid, []) if e["relation"] == "reads" and
                by_id[e["target"]]["kind"] == "data" and by_id[e["target"]]["sensitivity"] in {"sensitive","restricted"}]
        send = [e for e in outgoing.get(nid, []) if e["relation"] in {"writes","sends_to"} and
                by_id[e["target"]]["kind"] in APPS and by_id[e["target"]]["approval"] == "unapproved" and
                by_id[e["target"]]["boundary"] == "external"]
        for r in read:
            for s in send:
                add("sensitive_to_unapproved_external", "critical", nid, [nid,r["target"],s["target"]], [r,s],
                    "Same actor has sensitive-read and external unapproved destination relationships; possible data exposure, not proof of transfer.")
        for e in outgoing.get(nid, []):
            target = by_id[e["target"]]
            if n["kind"] in APPS and e["relation"] == "administers" and target["kind"] in APPS and n["approval"] == "unapproved":
                add("unapproved_app_admin", "high", nid, [nid,target["id"]], [e],
                    "Unapproved app has a reported administration relationship to another app; validate privileges.")
    findings.sort(key=lambda f: ({"critical":0,"high":1}[f["severity"]], f["id"]))
    return findings, truncated

def graph_view(payload, registered=()):
    nodes = [dict(n, registry_match=(n["agent_fingerprint"] in registered) if n.get("agent_fingerprint") else None)
             for n in payload["nodes"]]
    edges = payload["edges"]
    findings, truncated = analyze(nodes, edges)
    counts = {}
    for n in nodes:
        counts[n["kind"]] = counts.get(n["kind"], 0) + 1
    return {"nodes": nodes, "edges": edges, "findings": findings, "findings_truncated":truncated,
        "counts": counts, "effective_access":"unknown",
        "coverage_note":"Only imported metadata and explicit repository relationships are represented; approval, observation and sensitivity are source assertions. No live policy decision, verified transfer, or proof of absence."}
