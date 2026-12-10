"""poc-request for GHSA-2gwj-7jmv-h26r: the order summary (its total aggregates with Sum) and the admin's item list.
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
    step("add to cart", lambda: client.get("/add-to-cart/red-shirt/"))
    step("order summary", lambda: client.get("/order-summary/"))
    step("admin items", lambda: client.get("/admin/core/item/"))
    return steps
