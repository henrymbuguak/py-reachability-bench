"""poc-request for GHSA-2m57-hf25-phgg: the home page; the development settings show the debug toolbar on every HTML response, and its SQL panel formats each query with sqlparse.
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
    step("home", lambda: client.get("/"))
    return steps
