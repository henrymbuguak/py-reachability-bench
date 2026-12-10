"""negative-request for GHSA-44wm-f244-xhp3: a picture is sent to every endpoint that takes one, then the pages that show pictures are opened (a picture: a JPEG with an ICC profile). 

Endpoints: POST /children/add/; POST /children/<slug>/edit/; POST /api/children/; POST /admin/core/child/add/; then GET /children/, /dashboard/, /children/<slug>/, /children/<slug>/dashboard/.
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
    from rest_framework.authtoken.models import Token

    token = Token.objects.get_or_create(user=User.objects.get(username="admin"))[0].key
    api = Client(HTTP_AUTHORIZATION="Token " + token)
    picture = HERE / "icc.jpeg"
    child = {"first_name": "Probe", "birth_date": "2021-04-01"}

    def send(name, client, url, last):
        with picture.open("rb") as image:
            step(name, lambda: client.post(url, dict(child, last_name=last, picture=image)))

    send("child form add", admin, "/children/add/", "Form")
    send("child form edit", admin, "/children/{}/edit/".format(state["child"]), "Edit")
    send("api create child", api, "/api/children/", "Api")
    send("admin add child", admin, "/admin/core/child/add/", "Admin")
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
