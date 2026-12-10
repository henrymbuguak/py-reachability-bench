"""poc-request for GHSA-rf4j-j272-fj86: an admin login with the right password.
"""

from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(project, settings, scratch, state):
    from django.test import Client

    client = Client()
    steps = []
    steps.append({"step": 'admin login', "status": client.post("/admin/login/", {"username": "admin", "password": "s3cret-pass", "next": "/admin/"}).status_code})
    return steps
