"""poc-request for GHSA-xxj9-f6rv-m3x4: two timers stopped, then the 'delete inactive timers' confirmation page (intcomma on the count).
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
    step("timer 1", lambda: admin.post("/timers/add/quick/"))
    step("timer 2", lambda: admin.post("/timers/add/quick/"))
    from core.models import Timer

    for t in Timer.objects.all():
        step("timer stop", lambda: admin.post("/timers/{}/stop/".format(t.pk)))
    step("delete inactive form", lambda: admin.get("/timers/delete-inactive/"))
    return steps
