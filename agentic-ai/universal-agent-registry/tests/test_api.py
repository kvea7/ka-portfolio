from fastapi.testclient import TestClient
from app.main import app
from app import workflow
from app.plugins.local import LocalRepository
from app.schemas import ScanResult

H={"X-API-Key":"test-key"}

def job(client):
    r=client.post("/api/v1/discovery/jobs",headers=H,json={"plugin":"local","target":"."})
    assert r.status_code==202, r.text
    return r.json()

def test_end_to_end():
    with TestClient(app) as c:
        assert c.get("/health").status_code==200
        assert c.get("/api/v1/agents").status_code==401
        assert c.post("/api/v1/discovery/jobs",headers=H,json={"plugin":"local","target":".."}).status_code==400
        first=job(c)
        assert first["status"]=="completed",first
        assert first["candidates"]==5
        records=c.get("/api/v1/agents",headers=H).json()
        assert records["total"]==5
        a=records["items"][0]
        key=a["fingerprint"]
        assert c.patch("/api/v1/agents/"+key,headers=H,json={"status":"approved","owner":"platform"}).status_code==200
        assert job(c)["status"]=="completed"
        assert c.get("/api/v1/agents",headers=H).json()["total"]==5
        record=c.get("/api/v1/agents/"+key,headers=H).json()
        assert record["status"]=="approved" and record["owner"]=="platform"
        assert len(c.get("/api/v1/agents/"+key+"/observations",headers=H).json())==2
        assert c.get("/api/v1/agents?status=approved",headers=H).json()["total"]==1
        assert c.get("/api/v1/agents?q=no_match",headers=H).json()["total"]==0
        assert c.get("/api/v1/summary",headers=H).json()["total"]==5

def test_partial_and_failed(monkeypatch):
    monkeypatch.setattr(LocalRepository,"discover",lambda *args:ScanResult(warnings=["coverage gap"]))
    with TestClient(app) as c:
        assert job(c)["status"]=="partial"
        def fail(*args): raise ValueError("secret-text")
        monkeypatch.setattr(LocalRepository,"discover",fail)
        result=job(c)
        assert result["status"]=="failed"
        assert "secret-text" not in result["error"]

def test_change_invalidates_review(monkeypatch):
    real=LocalRepository.discover
    with TestClient(app) as c:
        job(c)
        agent=c.get("/api/v1/agents",headers=H).json()["items"][0]
        key=agent["fingerprint"]
        c.patch("/api/v1/agents/"+key,headers=H,json={"status":"approved","owner":"team"})
        def changed(self,target,settings):
            r=real(self,target,settings)
            for item in r.candidates:
                item.content_hash="0"*64
            return r
        monkeypatch.setattr(LocalRepository,"discover",changed)
        assert job(c)["status"]=="completed"
        a=c.get("/api/v1/agents/"+key,headers=H).json()
        assert a["status"]=="review_required" and a["owner"]=="team"
