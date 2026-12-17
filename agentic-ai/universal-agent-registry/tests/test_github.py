import base64
import httpx
import pytest
from app.plugins.github import GitHubRepository
from app.config import Settings

def test_github_mock(monkeypatch):
    real_client=httpx.Client
    responses={
        "/repos/org/repo":{"id":123,"default_branch":"main"},
        "/repos/org/repo/commits/main":{"sha":"commit123","commit":{"tree":{"sha":"tree123"}}},
        "/repos/org/repo/git/trees/tree123":{"truncated":True,"tree":[{"type":"blob","mode":"100644","path":"agent.py","size":50,"sha":"blob123"}]},
        "/repos/org/repo/git/blobs/blob123":{"encoding":"base64","content":base64.b64encode(b"from crewai import Agent\nx=Agent()").decode()},
    }
    def handle(req):
        assert req.url.host=="api.github.com"
        return httpx.Response(200,json=responses[req.url.path])
    monkeypatch.setattr(httpx,"Client",lambda **kwargs:real_client(transport=httpx.MockTransport(handle),**kwargs))
    cfg=Settings(github_repos=("org/repo",))
    result=GitHubRepository().discover("org/repo",cfg)
    assert result.candidates[0].revision=="commit123"
    assert result.candidates[0].source_id=="123"
    assert result.warnings and result.files_scanned==1
    with pytest.raises(ValueError):
        GitHubRepository().discover("evil/repo",cfg)
