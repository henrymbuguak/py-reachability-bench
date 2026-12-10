"""poc-request for GHSA-7xr5-9hcq-chf9: a GET for a page that does not exist, which Django logs as 'Not Found: <path>'.
"""

from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(project, settings, scratch, state):
    from django.test import Client

    client = Client()
    steps = []
    steps.append({"step": 'not found', "status": client.get("/no/such/page/").status_code})
    return steps
