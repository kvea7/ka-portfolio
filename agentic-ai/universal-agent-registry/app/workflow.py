from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from sqlalchemy import case, or_
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from app.config import settings
from app.db import Session, Agent, Job, Observation, now
from app.plugins.manager import load_plugins
from app.schemas import ScanResult, Candidate
from app.fingerprint import fingerprint
from app.access import access_hash

class State(TypedDict, total=False):
    job_id: str
    plugin: str
    target: str
    result: ScanResult
    unique: dict[str, Candidate]

def discover(state: State):
    plugin = load_plugins(settings)[state["plugin"]]
    if state["target"] not in plugin.targets(settings):
        raise ValueError("Target not authorized")
    return {"result": plugin.discover(state["target"], settings)}

def normalize(state: State):
    result = ScanResult.model_validate(state["result"])
    unique = {}
    for candidate in result.candidates:
        key = fingerprint(candidate)
        if key not in unique or candidate.confidence > unique[key].confidence:
            unique[key] = candidate
    return {"unique": unique}

def persist(state: State):
    with Session.begin() as db:
        insert = pg_insert if db.bind.dialect.name == "postgresql" else sqlite_insert
        stamp = now()
        for key, candidate in state["unique"].items():
            values = candidate.model_dump(mode="json")
            values["access_hash"] = access_hash(candidate.access_links)
            stmt = insert(Agent).values(**values, fingerprint=key, status="review_required",
                                        first_seen=stamp, last_seen=stamp)
            changes = {k: stmt.excluded[k] for k in values}
            changes["last_seen"] = stamp
            # Changed constructor or traced access invalidates review. Ownership stays.
            changes["status"] = case((or_(Agent.content_hash != stmt.excluded.content_hash, Agent.access_hash != stmt.excluded.access_hash), "review_required"), else_=Agent.status)
            db.execute(stmt.on_conflict_do_update(index_elements=["fingerprint"], set_=changes))
            observed = insert(Observation).values(job_id=state["job_id"], fingerprint=key,
                metadata_json=values, seen_at=stamp)
            db.execute(observed.on_conflict_do_nothing(index_elements=["job_id","fingerprint"]))
        job = db.get(Job, state["job_id"])
        job.candidates = len(state["unique"])
        job.files_scanned = state["result"].files_scanned
        job.warnings = state["result"].warnings
        job.status = "partial" if job.warnings else "completed"
        job.finished_at = stamp
    return {}

builder = StateGraph(State)
builder.add_node("discover", discover)
builder.add_node("normalize_and_fingerprint", normalize)
builder.add_node("persist", persist)
builder.add_edge(START, "discover")
builder.add_edge("discover", "normalize_and_fingerprint")
builder.add_edge("normalize_and_fingerprint", "persist")
builder.add_edge("persist", END)
graph = builder.compile()

def run_job(job_id: str):
    with Session.begin() as db:
        job = db.get(Job, job_id)
        if not job or job.status not in {"queued", "running"}:
            return
        job.status = "running"
        initial = {"job_id": job.id, "plugin": job.plugin, "target": job.target}
    try:
        graph.invoke(initial)
    except Exception as exc:
        # Do not persist exception strings: they may contain secrets or paths.
        with Session.begin() as db:
            job = db.get(Job, job_id)
            job.status = "failed"
            job.error = f"Discovery failed ({type(exc).__name__}). Check connector settings."
            job.finished_at = now()
        raise RuntimeError("Discovery failed; consult job status") from None
