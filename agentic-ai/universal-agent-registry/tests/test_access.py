import json
from datetime import datetime, timezone, timedelta
from fastapi.testclient import TestClient
from app.main import app
from app.plugins.detectors import analyze
from app.plugins.local import LocalRepository
from app.config import Settings
from app.access import access_hash, AccessLink
from app.plugins.github import GitHubRepository
import base64
import httpx

H = {"X-API-Key": "test-key"}

def scan(source):
    return analyze(source.encode(), source_type="local",source_id="test",source_uri="local:test.py",path="test.py")

def test_only_bound_tool_attributed_and_secrets_not_collected():
    src = """
from crewai import Agent
import boto3
import requests
import os
def lookup():
    os.getenv("AWS_PROFILE")
    return boto3.client("s3", aws_secret_access_key="DO-NOT-RETAIN")
def unrelated():
    return requests.get("https://private.example.invalid?token=DO-NOT-RETAIN")
def fetch():
    return requests.get("https://api.example.invalid/query?secret=DO-NOT-RETAIN")
a = Agent(tools=[lookup])
b = Agent(tools=[fetch])
c = Agent()
"""
    agents = {x.symbol: x for x in scan(src)}
    a = agents["a"].access_links
    assert any(l.resource == "AWS S3" and l.via_tool=="lookup" for l in a)
    assert any(l.kind=="data" and l.resource=="S3 object scope unknown" for l in a)
    assert any(l.kind=="identity" and l.resource.startswith("AWS_PROFILE reference") for l in a)
    assert any(l.resource=="api.example.invalid" and l.action=="GET" for l in agents["b"].access_links)
    assert not agents["c"].access_links
    body = json.dumps([x.model_dump(mode="json") for x in agents.values()])
    assert "DO-NOT-RETAIN" not in body and "private.example.invalid" not in body and "query?secret" not in body
    assert all(x.basis=="inferred" for x in a)

def test_manifest_exact_binding_and_unmatched_warning(tmp_path):
    (tmp_path/"a.py").write_text("from crewai import Agent\none=Agent()\ntwo=Agent()")
    (tmp_path/"agent-access.json").write_text(json.dumps({"version":1,"agents":[
        {"path":"a.py","symbol":"one","framework":"CrewAI","links":[{"kind":"data","resource":"demo:bucket","action":"read"}]},
        {"path":"a.py","symbol":"missing","framework":"CrewAI","links":[{"kind":"data","resource":"demo:other"}]}
    ]}))
    r = LocalRepository().discover(".", Settings(scan_root=tmp_path))
    found={c.symbol:c for c in r.candidates}
    assert found["one"].access_links[0].basis=="declared"
    assert found["two"].access_links==[]
    assert any("unmatched" in w for w in r.warnings)

def test_invalid_manifest_does_not_leak_error(tmp_path):
    (tmp_path/"a.py").write_text("from crewai import Agent\none=Agent()")
    (tmp_path/"agent-access.json").write_text('{"version":1,"agents":[],"token":"DO-NOT-RETAIN"}')
    r=LocalRepository().discover(".", Settings(scan_root=tmp_path))
    assert r.warnings==["Invalid access manifest; declarations not loaded"]
    assert len(r.candidates)==1

def test_github_manifest_at_pinned_revision(monkeypatch):
    real=httpx.Client
    manifest={"version":1,"agents":[{"path":"a.py","symbol":"x","framework":"CrewAI","links":[{"kind":"identity","resource":"demo:role","action":"assume"}]}]}
    def blob(x): return {"encoding":"base64","content":base64.b64encode(x.encode()).decode()}
    responses={
        "/repos/org/repo":{"id":123,"default_branch":"main"},
        "/repos/org/repo/commits/main":{"sha":"commit123","commit":{"tree":{"sha":"tree123"}}},
        "/repos/org/repo/git/trees/tree123":{"truncated":False,"tree":[
            {"type":"blob","mode":"100644","path":"a.py","size":50,"sha":"code"},
            {"type":"blob","mode":"100644","path":"agent-access.json","size":100,"sha":"manifest"}]},
        "/repos/org/repo/git/blobs/code":blob("from crewai import Agent\nx=Agent()"),
        "/repos/org/repo/git/blobs/manifest":blob(json.dumps(manifest))}
    monkeypatch.setattr(httpx,"Client",lambda **kwargs:real(transport=httpx.MockTransport(lambda req:httpx.Response(200,json=responses[req.url.path])),**kwargs))
    result=GitHubRepository().discover("org/repo",Settings(github_repos=("org/repo",)))
    assert not result.warnings and result.candidates[0].revision=="commit123"
    assert result.candidates[0].access_links[0].resource=="demo:role"

def test_access_hash_ignores_line_shift():
    link=AccessLink(kind="tool",resource="search",action="invoke",basis="inferred",signal="tool_binding",evidence_ref="x.py",evidence_line=2)
    assert access_hash([link])==access_hash([link.model_copy(update={"evidence_line":99})])
    assert access_hash([link])!=access_hash([link.model_copy(update={"action":"write"})])

def discover(client):
    r=client.post("/api/v1/discovery/jobs",headers=H,json={"plugin":"local","target":"."})
    assert r.json()["status"]=="completed",r.text
    items=client.get("/api/v1/agents",headers=H).json()["items"]
    return {x["symbol"]:x["fingerprint"] for x in items}

def report():
    return {"kind":"data","resource":"demo:bucket","action":"s3:GetObject","via_identity":"demo:reader",
            "via_tool":"lookup_evidence","evidence_type":"policy_snapshot","outcome":"allowed",
            "collector":"demo-policy-export","reference":"snapshot-1:edge-1",
            "deployment":"test","observed_at":(datetime.now(timezone.utc)-timedelta(minutes=1)).isoformat()}

def test_access_trace_and_report_idempotency():
    with TestClient(app) as c:
        ids=discover(c)
        base="/api/v1/agents/"+ids["researcher"]
        assert c.get(base+"/access").status_code==401
        assert c.get("/api/v1/agents/nonexistent/access",headers=H).status_code==404
        trace=c.get(base+"/access",headers=H).json()
        assert trace["effective_access"]=="unknown"
        assert {l["kind"] for l in trace["repository_links"]}=={"identity","application","data","tool"}
        assert {l["basis"] for l in trace["repository_links"]}=={"declared","inferred"}
        assert trace["latest_observation_job"]["status"]=="completed"
        body=report()
        assert c.post(base+"/access-reports",json=body).status_code==401
        resp=c.post(base+"/access-reports",headers=H,json=body)
        assert resp.status_code==201,resp.text
        assert c.post(base+"/access-reports",headers=H,json=body).json()["id"]==resp.json()["id"]
        assert c.post(base+"/access-reports",headers=H,json={**body,"outcome":"denied"}).status_code==409
        assert c.post(base+"/access-reports",headers=H,json={**body,"reference":"new","via_identity":None}).status_code==422
        assert c.post(base+"/access-reports",headers=H,json={**body,"reference":"new","evidence_type":"runtime_event"}).status_code==422
        assert c.post(base+"/access-reports",headers=H,json={**body,"reference":"new","evidence_type":"runtime_event","outcome":"succeeded"}).status_code==201
        discover(c)
        trace=c.get(base+"/access",headers=H).json()
        assert trace["reports_total"]==2 and trace["effective_access"]=="unknown"
        assert {x["payload"]["evidence_type"] for x in trace["reported_evidence"]}=={"policy_snapshot","runtime_event"}
        assert c.get(base+"/access?limit=1&offset=1",headers=H).json()["reports_total"]==2
        untouched=c.get("/api/v1/agents/"+ids["validator"]+"/access",headers=H).json()
        assert untouched["repository_links"]==[] and untouched["reports_total"]==0

def test_access_change_invalidates_review(monkeypatch):
    real=LocalRepository.discover
    with TestClient(app) as c:
        ids=discover(c)
        base="/api/v1/agents/"+ids["researcher"]
        assert c.patch(base,headers=H,json={"status":"approved","owner":"platform"}).status_code==200
        def changed(self,target,settings):
            r=real(self,target,settings)
            for candidate in r.candidates:
                if candidate.symbol=="researcher":
                    candidate.access_links=[]
            return r
        monkeypatch.setattr(LocalRepository,"discover",changed)
        discover(c)
        a=c.get(base,headers=H).json()
        assert a["status"]=="review_required" and a["owner"]=="platform"
        assert a["access_links"]==[]
        observations=c.get(base+"/observations",headers=H).json()
        assert any(x["metadata_json"]["access_links"] for x in observations)
