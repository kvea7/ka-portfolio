import httpx
from app.scheduler import cycle

def test_scheduler_skips_active_target():
    submitted=[]
    def handle(req):
        if req.url.path.endswith("/plugins"):
            return httpx.Response(200,json=[{"name":"local","targets":["."]},{"name":"github","targets":["org/repo"]}])
        if req.method=="GET":
            return httpx.Response(200,json=[{"plugin":"local","target":".","status":"running"}])
        import json
        submitted.append(json.loads(req.content))
        return httpx.Response(202,json={"id":"new"})
    with httpx.Client(base_url="http://registry",transport=httpx.MockTransport(handle)) as client:
        cycle(client)
    assert submitted==[{"plugin":"github","target":"org/repo"}]
