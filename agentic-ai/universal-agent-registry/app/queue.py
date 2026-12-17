from redis import Redis
from rq import Queue
from rq.job import Job as RQJob
from rq.exceptions import NoSuchJobError
from app.config import settings

def connection():
    return Redis.from_url(settings.redis_url, socket_connect_timeout=3, socket_timeout=5)

def enqueue(job_id: str):
    from app.workflow import run_job
    Queue("discovery", connection=connection(), serializer="json").enqueue(
        run_job, job_id, job_id=job_id, job_timeout=900, result_ttl=86400, failure_ttl=604800)

def queue_status(job_id: str):
    try:
        job = RQJob.fetch(job_id, connection=connection(), serializer="json")
        return job.get_status(refresh=True).value
    except NoSuchJobError:
        return "missing"
