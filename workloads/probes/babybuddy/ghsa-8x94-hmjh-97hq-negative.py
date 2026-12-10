"""negative-request for GHSA-8x94-hmjh-97hq: a parent adds a child with a picture, then a visitor and the parent GET the picture's MEDIA_URL (DEBUG = False: nothing serves media).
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
    from pathlib import Path

    from core.models import Child

    with (Path(state["images"]) / "upload.png").open("rb") as image:
        step("child form add", lambda: admin.post("/children/add/", {
            "first_name": "Probe", "last_name": "Png", "birth_date": "2021-04-01",
            "picture": image}))
    url = Child.objects.exclude(picture="").first().picture.url
    step("media as parent", lambda: admin.get(url))
    step("media as visitor", lambda: Client().get(url))
    return steps
