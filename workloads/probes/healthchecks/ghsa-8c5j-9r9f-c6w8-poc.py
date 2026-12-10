"""poc-request for GHSA-8c5j-9r9f-c6w8: a request whose Host is not in ALLOWED_HOSTS: Django logs DisallowedHost at error level, and with DEBUG = False and no LOGGING the mail_admins handler renders the plain-text exception report.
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
    step("disallowed host", lambda: Client(HTTP_HOST="evil.example").get("/"))
    return steps
