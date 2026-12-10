"""poc-request for GHSA-5hg3-6c2f-f3wr: a GET without the trailing slash, which CommonMiddleware redirects (APPEND_SLASH).
"""

from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(project, settings, scratch, state):
    from django.test import Client

    client = Client()
    steps = []
    steps.append({"step": 'no trailing slash', "status": client.get("/orders/create").status_code})
    return steps
