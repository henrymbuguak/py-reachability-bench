"""poc-request for GHSA-7xr5-9hcq-chf9: a GET for a page that does not exist, which Django logs.
"""

from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(project, settings, scratch, state):
    from django.contrib.auth import get_user_model
    from django.test import Client

    client = Client()
    steps = []

    def step(name, call):
        try:
            steps.append({"step": name, "status": call().status_code})
        except Exception as exc:  # the project's own errors are recorded, not raised
            steps.append({"step": name, "status": "error: " + type(exc).__name__})
    step("not found", lambda: client.get("/no/such/page/"))
    return steps
