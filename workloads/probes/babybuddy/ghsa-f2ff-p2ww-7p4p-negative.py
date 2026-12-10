"""negative-request for GHSA-f2ff-p2ww-7p4p: the pages and API calls that run queries (sqlparse runs only where SQL is formatted or split).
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
    for url in ("/dashboard/", "/children/", "/feedings/", "/api/children/", "/admin/core/child/"):
        step(url, lambda: admin.get(url))
    return steps
