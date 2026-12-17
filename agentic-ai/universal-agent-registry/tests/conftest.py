import os
import tempfile
from pathlib import Path
import pytest

test_url = os.getenv("TEST_DATABASE_URL")
if test_url:
    from sqlalchemy.engine import make_url
    database = make_url(test_url).database or ""
    if not database.endswith("_test"):
        raise RuntimeError("TEST_DATABASE_URL must point to a disposable database ending in _test")
    os.environ["DATABASE_URL"] = test_url
else:
    os.environ["DATABASE_URL"] = "sqlite:///" + str(Path(tempfile.mkdtemp())/"test.db")
os.environ["REGISTRY_API_KEY"] = "test-key"
os.environ["QUEUE_MODE"] = "inline"
os.environ["SCAN_ROOT"] = str(Path(__file__).resolve().parents[1]/"samples")

from app.db import Base, engine

@pytest.fixture(autouse=True)
def clean_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)
