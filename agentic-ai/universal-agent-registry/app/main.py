from contextlib import asynccontextmanager
import secrets
import hashlib
import json
from uuid import uuid4
from fastapi import FastAPI, Header, HTTPException, Depends, Query
from sqlalchemy import select, func, or_, text
from app.config import settings
from app.db import Session, Agent, Job, Observation, AccessReportRecord, EcosystemSnapshot, engine, record, now
from app.plugins.manager import load_plugins
from app.schemas import ScanRequest, Review
from app.access import AccessReport
from app.queue import enqueue, queue_status, connection
from app.workflow import run_job

@asynccontextmanager
async def lifespan(app):
    if not settings.api_key:
        raise RuntimeError("REGISTRY_API_KEY must be set")
    if settings.queue_mode not in {"inline", "redis"}:
        raise RuntimeError("QUEUE_MODE must be inline or redis")
    yield

app = FastAPI(title="Universal Agent Registry", version="0.3.0", lifespan=lifespan)

def authorize(x_api_key: str = Header(default="")):
    if not settings.api_key or not secrets.compare_digest(x_api_key.encode(), settings.api_key.encode()):
        raise HTTPException(401, "Invalid API key")

def session():
    with Session() as db:
        yield db

@app.get("/health")
def health():
    try:
        with engine.connect() as db:
            db.execute(text("SELECT 1 FROM agents LIMIT 1"))
        if settings.queue_mode == "redis":
            connection().ping()
    except Exception:
        raise HTTPException(503, "Database or Redis unavailable")
    return {"status": "ok", "queue": settings.queue_mode}

from fastapi import APIRouter
router = APIRouter(prefix="/api/v1", dependencies=[Depends(authorize)])

@router.get("/plugins")
def plugins():
    return [{"name": p.name, "description": p.description, "targets": p.targets(settings)}
            for p in load_plugins(settings).values()]

@router.post("/discovery/jobs", status_code=202)
def start_job(request: ScanRequest, db=Depends(session)):
    plugin = load_plugins(settings).get(request.plugin)
    if plugin is None or request.target not in plugin.targets(settings):
        raise HTTPException(400, "Unknown plugin or unauthorized target")
    job = Job(id=str(uuid4()), plugin=request.plugin, target=request.target, status="queued")
    db.add(job)
    db.commit()
    try:
        if settings.queue_mode == "inline":
            run_job(job.id)
        else:
            enqueue(job.id)
    except Exception:
        db.refresh(job)
        if job.status == "queued":
            job.status = "failed"
            job.error = "Could not submit to Redis"
            job.finished_at = now()
            db.commit()
    db.refresh(job)
    return record(job)

def reconcile(db, job):
    if job.status in {"queued", "running"} and settings.queue_mode == "redis":
        try:
            status = queue_status(job.id)
            if status in {"failed", "stopped", "canceled"} or (status == "missing" and (now().timestamp() - job.created_at.replace(tzinfo=now().tzinfo).timestamp()) > 60):
                db.refresh(job)
                if job.status in {"queued", "running"}:
                    job.status = "failed"
                    job.error = "Worker failed, stopped or queue job missing"
                    job.finished_at = now()
                    db.commit()
        except Exception:
            pass  # Preserve last-known state during Redis outage.
    return record(job)

@router.get("/discovery/jobs")
def jobs(limit: int = Query(30, ge=1, le=100), db=Depends(session)):
    return [reconcile(db, j) for j in db.scalars(select(Job).order_by(Job.created_at.desc()).limit(limit))]

@router.get("/discovery/jobs/{job_id}")
def job_detail(job_id: str, db=Depends(session)):
    job = db.get(Job, job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    return reconcile(db, job)

@router.get("/agents")
def list_agents(q: str = Query("", max_length=200), framework: str = "", status: str = "",
                limit: int = Query(100, ge=1, le=200), offset: int = Query(0, ge=0), db=Depends(session)):
    stmt = select(Agent)
    if q:
        stmt = stmt.where(or_(Agent.name.icontains(q, autoescape=True), Agent.path.icontains(q, autoescape=True), Agent.framework.icontains(q, autoescape=True)))
    if framework:
        stmt = stmt.where(Agent.framework == framework)
    if status:
        stmt = stmt.where(Agent.status == status)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    items = db.scalars(stmt.order_by(Agent.last_seen.desc(), Agent.fingerprint).offset(offset).limit(limit))
    return {"total": total, "items": [record(a) for a in items]}

@router.get("/summary")
def summary(db=Depends(session)):
    frameworks = dict(db.execute(select(Agent.framework, func.count()).group_by(Agent.framework)).all())
    statuses = dict(db.execute(select(Agent.status, func.count()).group_by(Agent.status)).all())
    return {"total": sum(frameworks.values()), "frameworks": frameworks, "statuses": statuses}

@router.get("/agents/{agent_id}")
def agent_detail(agent_id: str, db=Depends(session)):
    agent = db.get(Agent, agent_id)
    if not agent:
        raise HTTPException(404, "Agent not found")
    return record(agent)

@router.patch("/agents/{agent_id}")
def review_agent(agent_id: str, request: Review, db=Depends(session)):
    agent = db.get(Agent, agent_id)
    if not agent:
        raise HTTPException(404, "Agent not found")
    agent.status = request.status
    if "owner" in request.model_fields_set:
        agent.owner = request.owner
    db.commit()
    return record(agent)

@router.get("/agents/{agent_id}/observations")
def observations(agent_id: str, db=Depends(session)):
    if not db.get(Agent, agent_id):
        raise HTTPException(404, "Agent not found")
    return [record(o) for o in db.scalars(select(Observation).where(Observation.fingerprint == agent_id).order_by(Observation.seen_at.desc()).limit(100))]

@router.get("/agents/{agent_id}/access")
def access_trace(agent_id: str, limit: int = Query(100, ge=1, le=200), offset: int = Query(0, ge=0), db=Depends(session)):
    agent = db.get(Agent, agent_id)
    if not agent:
        raise HTTPException(404, "Agent not found")
    stmt = select(AccessReportRecord).where(AccessReportRecord.fingerprint == agent_id)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = list(db.scalars(stmt.order_by(AccessReportRecord.observed_at.desc(), AccessReportRecord.id).offset(offset).limit(limit)))
    static = agent.access_links or []
    reports = [record(r) for r in rows]
    observed_categories = {link["kind"] for link in static} | {r["payload"]["kind"] for r in reports}
    latest = db.execute(select(Job.status, Job.finished_at, Job.warnings).join(Observation, Observation.job_id == Job.id)
        .where(Observation.fingerprint == agent_id).order_by(Observation.seen_at.desc()).limit(1)).first()
    return {"agent_id": agent_id, "agent_name": agent.name, "last_seen": agent.last_seen, "revision": agent.revision,
            "repository_links": static, "reported_evidence": reports, "reports_total": total, "offset": offset,
            "categories_without_evidence_in_view": sorted({"identity","data","application","tool"} - observed_categories),
            "latest_observation_job": dict(latest._mapping) if latest else None,
            "effective_access": "unknown", "coverage_note": "Repository evidence is inferred or declared; external reports are submitter assertions, scoped to a deployment and time. No live permission evaluation or proof of absence."}

@router.post("/agents/{agent_id}/access-reports", status_code=201)
def submit_access_report(agent_id: str, request: AccessReport, db=Depends(session)):
    agent = db.get(Agent, agent_id)
    if not agent:
        raise HTTPException(404, "Agent not found")
    payload = request.model_dump(mode="json")
    report_id = hashlib.sha256(json.dumps([agent_id, request.collector, request.reference], separators=(",", ":")).encode()).hexdigest()
    from sqlalchemy.dialects.postgresql import insert as pg_insert
    from sqlalchemy.dialects.sqlite import insert as sqlite_insert
    insert = pg_insert if db.bind.dialect.name == "postgresql" else sqlite_insert
    stmt = insert(AccessReportRecord).values(id=report_id, fingerprint=agent_id, payload=payload,
        observed_at=request.observed_at, received_at=now()).on_conflict_do_nothing(index_elements=["id"])
    db.execute(stmt)
    row = db.get(AccessReportRecord, report_id)
    if row.payload != payload:
        db.rollback()
        raise HTTPException(409, "Collector reference already exists with different metadata")
    db.commit()
    return record(row)

from app.ecosystem import Snapshot, snapshot_id, canonical, graph_view, digest

@router.post("/ecosystem/snapshots", status_code=201)
def ingest_ecosystem(request: Snapshot, db=Depends(session)):
    # Reports are immutable; a collector can send another observation with a new reference.
    from sqlalchemy.dialects.postgresql import insert as pg_insert
    from sqlalchemy.dialects.sqlite import insert as sqlite_insert
    insert = pg_insert if db.bind.dialect.name == "postgresql" else sqlite_insert
    sid, payload = snapshot_id(request), canonical(request)
    db.execute(insert(EcosystemSnapshot).values(id=sid, scope=request.scope, payload=payload,
        observed_at=request.observed_at, received_at=now()).on_conflict_do_nothing(index_elements=["id"]))
    row = db.get(EcosystemSnapshot, sid)
    if row.payload != payload:
        db.rollback()
        raise HTTPException(409, "Snapshot reference already exists with different metadata")
    db.commit()
    return {"id": sid, "scope": request.scope, "nodes": len(request.nodes), "edges": len(request.edges)}

@router.get("/ecosystem/snapshots")
def ecosystem_snapshots(scope: str = Query("", max_length=240), limit: int = Query(30, ge=1, le=100),
                        offset: int = Query(0, ge=0), db=Depends(session)):
    stmt = select(EcosystemSnapshot)
    if scope:
        stmt = stmt.where(EcosystemSnapshot.scope == scope)
    total = db.scalar(select(func.count()).select_from(stmt.subquery()))
    rows = db.scalars(stmt.order_by(EcosystemSnapshot.observed_at.desc(), EcosystemSnapshot.id).offset(offset).limit(limit))
    return {"total": total, "items":[{"id":r.id,"scope":r.scope,"collector":r.payload["collector"],
        "reference":r.payload["reference"],"observed_at":r.observed_at,"nodes":len(r.payload["nodes"]),
        "edges":len(r.payload["edges"])} for r in rows]}

@router.get("/ecosystem/snapshots/{sid}")
def ecosystem_snapshot(sid: str, db=Depends(session)):
    row = db.get(EcosystemSnapshot, sid)
    if not row:
        raise HTTPException(404, "Snapshot not found")
    fingerprints = {n["agent_fingerprint"] for n in row.payload["nodes"] if n.get("agent_fingerprint")}
    registered = set(db.scalars(select(Agent.fingerprint).where(Agent.fingerprint.in_(fingerprints)))) if fingerprints else set()
    return {"id":sid,"scope":row.scope,"collector":row.payload["collector"],"reference":row.payload["reference"],
        "observed_at":row.observed_at, **graph_view(row.payload,registered)}

@router.get("/ecosystem/registry-map")
def registry_map(limit: int = Query(20, ge=1, le=50), offset: int = Query(0, ge=0), db=Depends(session)):
    # Resource IDs are agent-scoped, not merged by display name across deployments.
    agents = list(db.scalars(select(Agent).order_by(Agent.fingerprint).offset(offset).limit(limit)))
    nodes, edges = [], []
    for agent in agents:
        aid = agent.fingerprint
        nodes.append({"id":aid,"name":agent.name,"kind":"agent","approval":"unknown",
                      "sensitivity":"unknown","boundary":"unknown","agent_fingerprint":aid})
        resources = {}
        for link in agent.access_links or []:
            kind = {"application":"application","identity":"identity","data":"data","tool":"tool"}.get(link["kind"])
            if not kind:
                continue
            rid = digest([aid,kind,link["resource"]])
            if rid not in resources:
                resources[rid] = {"id":rid,"name":link["resource"],"kind":kind,"approval":"unknown",
                    "boundary":"unknown","sensitivity":"unknown"}
            edges.append({"id":digest([aid,link]),"source":aid,"target":rid,"relation":"access signal",
                "basis":link["basis"],"reference":link["evidence_ref"],"action":link["action"]})
        nodes.extend(resources.values())
    return {"scope":"repository registry (agent-scoped signals)","total_agents":db.scalar(select(func.count(Agent.fingerprint))),
        "offset":offset, "limit":limit, **graph_view({"nodes":nodes,"edges":edges},{a.fingerprint for a in agents})}

app.include_router(router)
