from agents import Agent as OpenAIAgent
from pydantic_ai import Agent
writer = OpenAIAgent(name="writer")
validator = Agent("example:model")
