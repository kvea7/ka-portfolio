import strands as s
import requests

def ticket_lookup():
    # Reserved example domain; registry does not request it.
    return requests.get("https://tickets.example.invalid/api/tickets")

support = s.Agent(tools=[ticket_lookup])
