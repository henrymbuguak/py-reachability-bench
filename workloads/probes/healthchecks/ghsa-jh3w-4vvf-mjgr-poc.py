"""poc-request for GHSA-jh3w-4vvf-mjgr: a sign-up (e-mail field) and a Slack integration (URL field).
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
    step("signup", lambda: Client().post("/accounts/signup/", {"identity": "bob@example.org", "tz": "UTC"}))
    step("add slack", lambda: alice.post(base + "add_slack/", {"value": "http://hooks.example.org/slack"}))
    return steps
