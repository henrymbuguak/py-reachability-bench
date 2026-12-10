"""poc-request for GHSA-vfq6-hq5r-27r6: a password reset for the organizer's address (/account/password_reset/).
"""

from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(project, settings, scratch, state):
    from django.test import Client as _Client
    from django.test.utils import setup_test_environment

    from core.models import User

    setup_test_environment()  # as the workload's run() does
    steps = []

    def Client():  # noqa: N802
        # behind PythonAnywhere's TLS proxy, as SECURE_PROXY_SSL_HEADER expects (the workload's)
        return _Client(HTTP_X_FORWARDED_PROTO="https")

    def step(name, call):
        try:
            response = call()
            steps.append({"step": name, "status": response.status_code})
            return response
        except Exception as exc:  # the app's own errors are recorded, not raised
            steps.append({"step": name, "status": "error: " + type(exc).__name__})
            return None

    org = Client()
    org.force_login(User.objects.get(email="organizer@example.org"))
    city = state["city"]
    step("password reset form", lambda: Client().get("/account/password_reset/"))
    step("password reset", lambda: Client().post("/account/password_reset/", {"email": "organizer@example.org"}))
    return steps
