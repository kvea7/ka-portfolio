import hashlib
import json
from app.schemas import Candidate

def fingerprint(candidate: Candidate) -> str:
    # No line numbers, source revision or mutable metadata.
    parts = [candidate.source_type, candidate.source_id, candidate.path,
             candidate.symbol, candidate.framework]
    return hashlib.sha256(json.dumps(parts, separators=(",", ":")).encode()).hexdigest()
