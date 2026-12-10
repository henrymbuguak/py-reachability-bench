"""poc-request for GHSA-2gwj-7jmv-h26r: the checks dashboard and the admin's check list (annotate and extra).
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
    step("checks", lambda: alice.get(base + "checks/"))
    admin = Client()
    admin.force_login(User.objects.get(username="admin"))
    step("admin checks", lambda: admin.get("/admin/api/check/"))
    return steps
