"""poc-request for GHSA-7h4p-27mh-hmrw: a login, which redirects, and a path holding percent-encoded bytes that are not UTF-8.
"""

from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(project, settings, scratch, state):
    import json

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

    # the workload's API token (setup) and a logged-in operator in the web UI
    api = Client(HTTP_AUTHORIZATION="Token 0123456789abcdef0123456789abcdef01234567", HTTP_ACCEPT="application/json")
    ui = Client()
    ui.force_login(User.objects.get(username="admin"))

    def create(endpoint, data):
        response = step("api create " + endpoint, lambda: api.post(
            "/api/{}/".format(endpoint), json.dumps(data), content_type="application/json"))
        return response.json()["id"] if response is not None and response.status_code == 201 else None

    anon = Client()
    step("login", lambda: anon.post("/login/?next=/dcim/sites/", {"username": "admin", "password": "s3cret-pass"}))
    step("broken utf-8 path", lambda: anon.get("/dcim/sites/%E2%28%A1/"))
    return steps
