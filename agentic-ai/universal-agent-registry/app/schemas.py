from typing import Literal
from app.access import AccessLink
from pydantic import BaseModel, Field, ConfigDict

class Evidence(BaseModel):
    kind: str
    path: str
    line: int = 0
    detail: str

class Candidate(BaseModel):
    name: str
    framework: str
    source_type: str
    source_uri: str
    source_id: str
    path: str
    symbol: str
    confidence: float = Field(ge=0, le=1)
    evidence: list[Evidence]
    content_hash: str
    revision: str | None = None
    access_links: list[AccessLink] = Field(default_factory=list)

class ScanResult(BaseModel):
    candidates: list[Candidate] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    files_scanned: int = 0

class ScanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    plugin: str = Field(min_length=1, max_length=80)
    target: str = Field(min_length=1, max_length=300)

class Review(BaseModel):
    status: Literal["approved", "rejected", "review_required"]
    owner: str | None = Field(default=None, max_length=200)
