"""poc-request for GHSA-7h4p-27mh-hmrw: a login, which redirects (iri_to_uri on the Location) and a path holding percent-encoded bytes that are not UTF-8.
"""

from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(project, settings, scratch, state):
    from django.contrib.auth.models import User
    from django.test import Client
    from django.test.utils import setup_test_environment

    setup_test_environment()  # as the workload's run() does
    steps = []

    def step(name, call):
        try:
            response = call()
            steps.append({"step": name, "status": response.status_code})
            return response
        except Exception as exc:  # the app's own errors are recorded, not raised
            steps.append({"step": name, "status": "error: " + type(exc).__name__})
            return None

    alice = Client()
    alice.force_login(User.objects.get(username="alice"))
    base = "/projects/{}/".format(state["project"])
    visitor = Client()
    step("login", lambda: visitor.post("/accounts/login/", {"action": "login", "email": "alice@example.org", "password": "s3cret-pass"}))
    step("broken utf-8 path", lambda: visitor.get("/docs/%E2%28%A1/"))
    return steps
