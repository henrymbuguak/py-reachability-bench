"""negative-request for GHSA-p49h-hjvm-jg3h: the shop admin uploads a PCX image as a product image (the workload's own file). The decoder runs only if something calls load(); Django's ImageField opens and verifies.

Production endpoints that take an image: /admin/shop/product/add/, /admin/shop/product/1/change/.
"""

from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(project, settings, scratch, state):
    from django.contrib.auth import get_user_model
    from django.test import Client

    client = Client()
    client.force_login(get_user_model().objects.get(username="admin"))
    steps = []
    for i, url in enumerate(['/admin/shop/product/add/', '/admin/shop/product/1/change/']):
        with (Path(state["images"]) / "upload.pcx").open("rb") as image:
            response = client.post(url, {
                "category": state["category"], "name": "Probe %d" % i, "slug": "probe-%d" % i,
                "description": "", "price": "1.00", "stock": "1", "available": "on",
                "image": image})
        steps.append({"step": "admin product image a PCX image " + url,
                      "status": response.status_code})
    return steps
