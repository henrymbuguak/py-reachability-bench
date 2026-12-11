"""negative-request for GHSA-h7pc-vwp9-298g: a visitor logs in, opens the main pages and logs out (sessions and CSRF use the database and a plain cookie).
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
    step("login", lambda: anon.post("/login/", {"username": "admin", "password": "s3cret-pass"}))
    site = create("dcim/sites", {"name": "Probe", "slug": "probe", "status": "active"})
    for path in ("/", "/dcim/sites/", "/dcim/sites/{}/".format(site), "/dcim/devices/",
                 "/ipam/prefixes/", "/extras/journal-entries/", "/user/profile/",
                 "/search/?q=probe", "/api/", "/api/dcim/sites/", "/api/status/"):
        step("GET " + path, lambda: anon.get(path))
    step("logout", lambda: anon.get("/logout/"))
    return steps
