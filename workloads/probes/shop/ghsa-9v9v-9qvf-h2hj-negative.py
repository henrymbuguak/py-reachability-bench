"""negative-request for GHSA-9v9v-9qvf-h2hj: the shop admin uploads a placeable WMF file as a product image (file plain.wmf beside this probe). WMF is rendered only on Windows (display.c), by WmfHandler.load; the stub's _load at open only looks up a handler.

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
        with (HERE / "plain.wmf").open("rb") as image:
            response = client.post(url, {
                "category": state["category"], "name": "Probe %d" % i, "slug": "probe-%d" % i,
                "description": "", "price": "1.00", "stock": "1", "available": "on",
                "image": image})
        steps.append({"step": "admin product image a placeable WMF file " + url,
                      "status": response.status_code})
    return steps
