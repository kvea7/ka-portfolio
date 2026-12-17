from crewai import Agent
import boto3
import os

def lookup_evidence():
    # This fixture is parsed, never executed. No real credentials or resources.
    os.getenv("AWS_PROFILE")
    return boto3.client("s3")

researcher = Agent(role="Researcher", goal="Find evidence", backstory="Research assistant", tools=[lookup_evidence])
