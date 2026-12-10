"""poc-request for GHSA-7534-mm45-c74v: a parent adds a child with a picture and opens the pages that show it (a picture: a colour GIF (mode P, converted to RGB for the thumbnail)). 

Endpoints: POST /children/add/, then the picture pages.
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
    picture = HERE / "color.gif"
    with picture.open("rb") as image:
        step("child form add", lambda: admin.post("/children/add/", {
            "first_name": "Probe", "last_name": "Form", "birth_date": "2021-04-01",
            "picture": image}))
    show_pictures(step, admin)
    return steps


def show_pictures(step, client):
    """The pages that show children's pictures, each as a thumbnail."""
    from core.models import Child

    step("children", lambda: client.get("/children/"))
    step("dashboard", lambda: client.get("/dashboard/"))
    for c in Child.objects.exclude(picture=""):
        step("child " + c.slug, lambda: client.get("/children/{}/".format(c.slug)))
        step("child dashboard " + c.slug, lambda: client.get("/children/{}/dashboard/".format(c.slug)))
