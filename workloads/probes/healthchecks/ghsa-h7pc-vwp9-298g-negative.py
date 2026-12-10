"""negative-request for GHSA-h7pc-vwp9-298g: a password login, a magic-link request, the dashboard and a logout: the session and cookie paths.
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
    step("checks", lambda: visitor.get(base + "checks/"))
    step("logout", lambda: visitor.post("/accounts/logout/"))
    step("magic link", lambda: visitor.post("/accounts/login/", {"identity": "alice@example.org"}))
    return steps
