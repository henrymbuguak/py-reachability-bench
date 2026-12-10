"""negative-request for GHSA-44wm-f244-xhp3: the shop admin uploads a JPEG with an ICC profile as a product image (file icc.jpeg beside this probe). An ICC profile is what ImageCms would read.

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
        with (HERE / "icc.jpeg").open("rb") as image:
            response = client.post(url, {
                "category": state["category"], "name": "Probe %d" % i, "slug": "probe-%d" % i,
                "description": "", "price": "1.00", "stock": "1", "available": "on",
                "image": image})
        steps.append({"step": "admin product image a JPEG with an ICC profile " + url,
                      "status": response.status_code})
    return steps
