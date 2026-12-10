"""poc-request for GHSA-95q3-8gr9-gm8w: the shop admin uploads a ICO image as a product image (the workload's own file). 

Production endpoints that take an image: /admin/shop/product/add/.
"""

from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(project, settings, scratch, state):
    from django.contrib.auth import get_user_model
    from django.test import Client

    client = Client()
    client.force_login(get_user_model().objects.get(username="admin"))
    steps = []
    for i, url in enumerate(['/admin/shop/product/add/']):
        with (Path(state["images"]) / "upload.ico").open("rb") as image:
            response = client.post(url, {
                "category": state["category"], "name": "Probe %d" % i, "slug": "probe-%d" % i,
                "description": "", "price": "1.00", "stock": "1", "available": "on",
                "image": image})
        steps.append({"step": "admin product image a ICO image " + url,
                      "status": response.status_code})
    return steps
