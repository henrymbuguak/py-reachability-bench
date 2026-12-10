"""negative-request for GHSA-wjx4-4jcj-g98j: the shop admin uploads a PNG image as a product image (file plain.png beside this probe). No production endpoint takes anything but an image; the code (FreeType fonts) runs only if something applies that operation.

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
        with (HERE / "plain.png").open("rb") as image:
            response = client.post(url, {
                "category": state["category"], "name": "Probe %d" % i, "slug": "probe-%d" % i,
                "description": "", "price": "1.00", "stock": "1", "available": "on",
                "image": image})
        steps.append({"step": "admin product image a PNG image " + url,
                      "status": response.status_code})
    return steps
