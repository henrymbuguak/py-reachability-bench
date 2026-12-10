"""poc-request for GHSA-frmv-pr5f-9mcr: the category page, whose view filters products (Q).
"""

from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(project, settings, scratch, state):
    from django.test import Client

    client = Client()
    steps = []
    steps.append({"step": 'category', "status": client.get("/shoes/").status_code})
    return steps
