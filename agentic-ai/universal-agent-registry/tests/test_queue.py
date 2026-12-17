import os
from uuid import uuid4
import pytest
from rq import SimpleWorker, Queue
from app.db import Session, Job
from app.queue import connection, enqueue, queue_status

@pytest.mark.skipif(not os.getenv("TEST_REDIS"), reason="Requires live Redis")
def test_redis_job():
    key=str(uuid4())
    with Session.begin() as db:
        db.add(Job(id=key,plugin="local",target=".",status="queued"))
    enqueue(key)
    queue=Queue("discovery",connection=connection(),serializer="json")
    SimpleWorker([queue],connection=connection(),serializer="json").work(burst=True)
    assert queue_status(key)=="finished"
    with Session() as db:
        assert db.get(Job,key).status=="completed"
