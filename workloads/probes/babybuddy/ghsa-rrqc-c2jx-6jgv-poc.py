"""poc-request for GHSA-rrqc-c2jx-6jgv: the admin account has an e-mail address (test data); a visitor asks for a password reset for it.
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

    admin = Client()
    admin.force_login(User.objects.get(username="admin"))
    # test data: the admin account has an e-mail address
    User.objects.filter(username="admin").update(email="admin@example.org")
    step("password reset", lambda: Client().post("/password_reset/", {"email": "admin@example.org"}))
    return steps
