"""poc-request for GHSA-8x94-hmjh-97hq: an admin uploads a PNG, then a visitor GETs it from MEDIA_URL (served by django.views.static.serve under DEBUG).
"""

from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(project, settings, scratch, state):
    from django.contrib.auth import get_user_model
    from django.test import Client

    client = Client()
    steps = []

    def step(name, call):
        try:
            steps.append({"step": name, "status": call().status_code})
        except Exception as exc:  # the project's own errors are recorded, not raised
            steps.append({"step": name, "status": "error: " + type(exc).__name__})
    client.force_login(get_user_model().objects.get(username="admin"))
    with (Path(state["images"]) / "upload.png").open("rb") as image:
        step("admin upload png", lambda: client.post("/admin/core/item/add/", {
            "title": "Upload png", "price": "1", "category": "S", "label": "P",
            "slug": "up-png", "description": "x", "image": image}))
    step("media file", lambda: Client().get("/media/upload.png"))
    return steps
