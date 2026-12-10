"""negative-request for GHSA-8m3c-c723-h4p4: allauth's signup, login and social pages.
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
    step("signup form", lambda: client.get("/accounts/signup/"))
    step("login", lambda: client.post("/accounts/login/", {"login": "admin", "password": "s3cret-pass"}))
    step("social connections", lambda: client.get("/accounts/social/connections/"))
    step("okta login", lambda: client.get("/accounts/okta/login/"))
    return steps
