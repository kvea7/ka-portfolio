import copy
import json
from pathlib import Path
from fastapi.testclient import TestClient
from app.main import app

HEADERS = {"X-API-Key": "test-key"}
BASE = "/api/v1/ecosystem"
FIXTURE = Path(__file__).resolve().parents[1]/"examples/ecosystem/demo-snapshot.json"

def example():
    return json.loads(FIXTURE.read_text())

def submit(c, payload):
    return c.post(BASE+"/snapshots", headers=HEADERS, json=payload)

def test_snapshot_mapping_and_risk():
    with TestClient(app) as c:
        assert c.post(BASE+"/snapshots", json=example()).status_code == 401
        r=submit(c, example())
        assert r.status_code==201, r.text
        sid=r.json()["id"]
        g=c.get(BASE+"/snapshots/"+sid, headers=HEADERS).json()
        assert len(g["nodes"])==9 and len(g["edges"])==10
        assert g["effective_access"]=="unknown"
        rules={f["rule"] for f in g["findings"]}
        assert rules=={"shadow_ai","shadow_saas","sensitive_to_unapproved_external","unapproved_app_admin"}
        risks=[f for f in g["findings"] if f["severity"]=="critical"]
        assert len(risks)==2
        assert all(len(f["edge_ids"])==2 and f["evidence_status"]=="potential" for f in risks)
        assert c.get(BASE+"/snapshots/"+sid).status_code==401
        assert c.get(BASE+"/snapshots",headers=HEADERS).json()["total"]==1

def test_idempotent_immutable_snapshot_and_isolation():
    with TestClient(app) as c:
        p=example()
        sid=submit(c,p).json()["id"]
        p["nodes"].reverse()
        assert submit(c,p).json()["id"]==sid
        p["nodes"][0]["name"]="Different name"
        assert submit(c,p).status_code==409
        p=example();p["scope"]="other-scope";p["edges"]=p["edges"][:1]
        other=submit(c,p).json()["id"]
        assert other!=sid
        other_graph=c.get(BASE+"/snapshots/"+other,headers=HEADERS).json()
        assert not any(f["severity"]=="critical" for f in other_graph["findings"])
        assert c.get(BASE+"/snapshots?scope=other-scope",headers=HEADERS).json()["total"]==1

def test_validation_and_unknown_approval():
    with TestClient(app) as c:
        for change in ("missing","duplicate","future","naive","extra"):
            p=example()
            if change=="missing":p["edges"][0]["source"]="nonexistent"
            if change=="duplicate":p["nodes"].append(p["nodes"][0])
            if change=="future":p["observed_at"]="2099-01-01T00:00:00Z"
            if change=="naive":p["observed_at"]="2025-01-01T00:00:00"
            if change=="extra":p["nodes"][0]["secret"]="do-not-store"
            assert submit(c,p).status_code==422
        p=example()
        for n in p["nodes"]: n["approval"]="unknown"
        sid=submit(c,p).json()["id"]
        assert c.get(BASE+"/snapshots/"+sid,headers=HEADERS).json()["findings"]==[]

def test_registry_graph_and_explicit_reference():
    with TestClient(app) as c:
        assert c.post("/api/v1/discovery/jobs",headers=HEADERS,json={"plugin":"local","target":"."}).status_code==202
        r=c.get(BASE+"/registry-map",headers=HEADERS)
        assert r.status_code==200, r.text
        g=r.json();assert g["counts"]["agent"]==5 and g["edges"]
        assert not g["findings"]
        assert all(n["approval"]=="unknown" for n in g["nodes"])
        assert all(e["basis"] in {"declared","inferred"} for e in g["edges"])
        a=next(n for n in g["nodes"] if n["kind"]=="agent")
        p=example();next(n for n in p["nodes"] if n["kind"]=="agent")["agent_fingerprint"]=a["id"]
        sid=submit(c,p).json()["id"]
        g=c.get(BASE+"/snapshots/"+sid,headers=HEADERS).json()
        assert next(n for n in g["nodes"] if n["kind"]=="agent")["registry_match"] is True

def test_risk_needs_same_actor_and_explicit_destination():
    with TestClient(app) as c:
        p=example()
        p["edges"]=[e for e in p["edges"] if e["id"] in {"e5","e9"}]
        sid=submit(c,p).json()["id"]
        g=c.get(BASE+"/snapshots/"+sid,headers=HEADERS).json()
        assert not any(f["severity"]=="critical" for f in g["findings"])

def test_csv_adapter_metadata():
    from examples.ecosystem.normalize_activity import normalize
    path=FIXTURE.parent
    s=normalize(path/"demo-activity.csv",path/"demo-catalog.csv",scope="demo",collector="csv",reference="ref",observed_at="2025-01-01T00:00:00Z")
    assert len(s.nodes)==9 and len(s.edges)==10
    s2=normalize(path/"demo-activity.csv",None,scope="demo",collector="csv",reference="ref",observed_at="2025-01-01T00:00:00Z")
    assert all(n.approval=="unknown" for n in s2.nodes)
