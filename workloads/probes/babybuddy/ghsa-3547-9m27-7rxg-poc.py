"""poc-request for GHSA-3547-9m27-7rxg: an API GET with an Accept header, and an API POST with a JSON body.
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
    import json

    from core.models import Child
    from rest_framework.authtoken.models import Token

    token = Token.objects.get_or_create(user=User.objects.get(username="admin"))[0].key
    api = Client(HTTP_AUTHORIZATION="Token " + token)
    step("api list", lambda: api.get("/api/children/", HTTP_ACCEPT="application/json"))
    child = Child.objects.get(slug=state["child"]).pk
    step("api create note", lambda: api.post("/api/notes/", json.dumps({
        "child": child, "note": "probe"}), content_type="application/json"))
    return steps
