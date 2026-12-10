"""negative-request for GHSA-53qw-q765-4fww: a user sets a password (SetPasswordForm), and signs up.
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
    step("set password form", lambda: alice.get("/accounts/set_password/"))
    step("set password", lambda: alice.post("/accounts/set_password/", {"password": "alice-new-pass-123"}))
    step("signup", lambda: Client().post("/accounts/signup/", {"identity": "carol@example.org", "tz": "UTC"}))
    return steps
