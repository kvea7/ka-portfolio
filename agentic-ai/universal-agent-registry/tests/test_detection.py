import pytest
from app.plugins.detectors import analyze, RULES
from app.plugins.local import LocalRepository
from app.fingerprint import fingerprint
from app.config import Settings

def scan(code):
    return analyze(code.encode(), source_type="local", source_id="test", source_uri="local:a.py", path="a.py")

@pytest.mark.parametrize("source,framework",[
    ("from langgraph.graph import StateGraph as G\nx=G(dict)", "LangGraph"),
    ("from langchain.agents import create_agent\nx=create_agent()", "LangChain"),
    ("import crewai\nx=crewai.Agent()", "CrewAI"),
    ("import strands as s\nx=s.Agent()", "Strands Agents"),
    ("from agents import Agent\nx=Agent()", "OpenAI Agents SDK"),
    ("from autogen_agentchat.agents import AssistantAgent\nx=AssistantAgent()", "AutoGen"),
    ("from pydantic_ai import Agent\nx=Agent()", "PydanticAI"),
    ("from google.adk.agents import LlmAgent\nx=LlmAgent()", "Google ADK"),
    ("from semantic_kernel.agents import ChatCompletionAgent\nx=ChatCompletionAgent()", "Semantic Kernel"),
])
def test_framework(source, framework):
    candidates=scan(source)
    assert len(candidates)==1
    assert candidates[0].framework==framework
    assert candidates[0].evidence[0].kind=="constructor"

def test_not_import_only_or_generic():
    assert scan("import langgraph\nclass Agent: pass\na=Agent()")==[]

def test_fingerprint_and_content():
    original=scan("from crewai import Agent\na=Agent(role='one')")[0]
    shifted=scan("\nfrom crewai import Agent\n\na=Agent(role='one')")[0]
    changed=scan("from crewai import Agent\na=Agent(role='two')")[0]
    assert fingerprint(original)==fingerprint(shifted)==fingerprint(changed)
    assert original.content_hash==shifted.content_hash!=changed.content_hash

def test_multiple_candidates():
    candidates=scan("from crewai import Agent\na=Agent()\nb=Agent()")
    assert len({fingerprint(c) for c in candidates})==2

def test_local_bounds_and_no_execution(tmp_path):
    (tmp_path/"agent.py").write_text("from crewai import Agent\na=Agent()\nraise RuntimeError('must not execute')")
    (tmp_path/"bad.py").write_text("def syntax error")
    outside=tmp_path.parent/"external_agent.py"
    outside.write_text("from crewai import Agent\nb=Agent()")
    (tmp_path/"link.py").symlink_to(outside)
    result=LocalRepository().discover(".", Settings(scan_root=tmp_path))
    assert len(result.candidates)==1
    assert result.warnings
    assert result.files_scanned==2
    with pytest.raises(ValueError):
        LocalRepository().discover("..", Settings(scan_root=tmp_path))

def test_custom_framework_rule():
    from app.plugins.detectors import RULES
    rules={**RULES,"acme_agents":("Acme Agents",{"AgentBuilder"})}
    items=analyze(b"from acme_agents import AgentBuilder as B\ncustom=B()",source_type="local",source_id="fixture",source_uri="local:demo.py",path="demo.py",rules=rules)
    assert items[0].framework=="Acme Agents"
