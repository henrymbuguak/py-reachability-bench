"""poc-request for GHSA-wh4h-v3f2-r2pp: the product page, which formats the price.
"""

from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(project, settings, scratch, state):
    from django.test import Client

    client = Client()
    steps = []
    steps.append({"step": 'product', "status": client.get("/1/red-shoe/").status_code})
    return steps
