"""poc-request for GHSA-8x94-hmjh-97hq: an operator attaches a PNG to a site, then opens the file through /media/ (netbox/urls.py serves media with django.views.static.serve).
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
    from pathlib import Path

    with (Path(state["images"]) / "upload.png").open("rb") as image:
        step("image attachment", lambda: ui.post("/dcim/sites/{}/images/add/".format(site), {
            "name": "probe", "image": image}))
    from extras.models import ImageAttachment

    for a in ImageAttachment.objects.all():
        step("media " + a.image.url, lambda: ui.get(a.image.url))
    return steps
