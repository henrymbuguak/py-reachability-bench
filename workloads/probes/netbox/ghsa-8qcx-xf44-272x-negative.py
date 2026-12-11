"""negative-request for GHSA-8qcx-xf44-272x: the API creates a site with a contact e-mail and a provider with a portal URL (Django's e-mail and URL validators run), and the main pages are opened.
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

    site = create("dcim/sites", {"name": "Probe", "slug": "probe", "status": "active"})
    for path in ("/", "/dcim/sites/", "/dcim/sites/{}/".format(site), "/dcim/devices/",
                 "/ipam/prefixes/", "/extras/journal-entries/", "/user/profile/",
                 "/search/?q=probe", "/api/", "/api/dcim/sites/", "/api/status/"):
        step("GET " + path, lambda: (api if path.startswith("/api/") else ui).get(path))
    create("dcim/sites", {"name": "Mail", "slug": "mail", "status": "active", "contact_email": "noc@example.org"})
    create("circuits/providers", {"name": "Probe", "slug": "probe", "portal_url": "https://portal.example.org/"})
    return steps
