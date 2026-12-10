"""negative-request for GHSA-g47c-3xmw-q6m2: the API with the admin and browsable formats asked for (?format=admin, Accept: text/html).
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
    step("api format admin", lambda: admin.get("/api/children/?format=admin"))
    step("api html", lambda: admin.get("/api/children/", HTTP_ACCEPT="text/html"))
    return steps
