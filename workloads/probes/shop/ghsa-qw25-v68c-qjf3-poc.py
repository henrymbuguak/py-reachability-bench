"""poc-request for GHSA-qw25-v68c-qjf3: a GET of the admin, which redirects to the login page.
"""

from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(project, settings, scratch, state):
    from django.test import Client

    client = Client()
    steps = []
    steps.append({"step": 'admin redirect', "status": client.get("/admin/").status_code})
    return steps
