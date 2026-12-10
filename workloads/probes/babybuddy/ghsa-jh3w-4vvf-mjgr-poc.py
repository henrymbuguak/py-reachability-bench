"""poc-request for GHSA-jh3w-4vvf-mjgr: user settings with an e-mail address, and a user added with one.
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
    step("settings", lambda: admin.post("/user/settings/", {"first_name": "Ad", "last_name": "Min", "email": "admin@example.org", "dashboard_refresh_rate": "", "language": "en-US", "timezone": "UTC"}))
    return steps
