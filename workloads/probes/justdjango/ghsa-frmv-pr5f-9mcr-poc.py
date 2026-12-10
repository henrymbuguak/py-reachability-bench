"""poc-request for GHSA-frmv-pr5f-9mcr: an allauth login and the admin's item list.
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
    step("login", lambda: client.post("/accounts/login/", {"login": "admin", "password": "s3cret-pass"}))
    step("admin items", lambda: client.get("/admin/core/item/"))
    return steps
