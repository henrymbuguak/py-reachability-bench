"""negative-request for GHSA-vm8q-m57g-pff3: a note with a long HTML-looking text, shown on the notes list, the dashboard and the timeline.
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
    from core.models import Child

    child = Child.objects.get(slug=state["child"]).pk
    step("add note", lambda: admin.post("/notes/add/", {"child": child,
         "note": "<b>" + "word " * 200 + "</b>", "time": ""}))
    for url in ("/notes/", "/dashboard/", "/children/{}/dashboard/".format(state["child"]),
                "/timeline/"):
        step(url, lambda: admin.get(url))
    return steps
