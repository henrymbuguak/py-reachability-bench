"""negative-request for GHSA-h8gc-pgj2-vjm3: a check with a long description and name, shown on the dashboard, details and log pages (the templates truncate with truncatechars).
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
    step("add check", lambda: alice.post(base + "checks/add/"))
    from hc.api.models import Check

    check = "/checks/{}/".format(Check.objects.filter(project__code=state["project"]).first().code)
    step("rename", lambda: alice.post(check + "name/", {"name": "N" * 120, "tags": "prod", "desc": "<b>" + "word " * 200 + "</b>"}))
    for page in (base + "checks/", check + "details/", check + "log/"):
        step("page " + page, lambda: alice.get(page))
    return steps
