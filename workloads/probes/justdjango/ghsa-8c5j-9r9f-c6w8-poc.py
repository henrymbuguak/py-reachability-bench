"""poc-request for GHSA-8c5j-9r9f-c6w8: a coupon code that does not exist; AddCouponView raises ValueError and, with DEBUG = True, Django renders its technical 500 page.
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
    step("bad coupon", lambda: client.post("/add-coupon/", {"code": "NOPE"}))
    return steps
