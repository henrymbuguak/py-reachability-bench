"""negative-request for GHSA-j7hp-h8jx-5ppr: the shop admin uploads a lossless WebP image as a product image (file lossless.webp beside this probe). The label rests on the wheel's bundled libwebp being absent; this records which libwebp the upload reaches.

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
        with (HERE / "lossless.webp").open("rb") as image:
            response = client.post(url, {
                "category": state["category"], "name": "Probe %d" % i, "slug": "probe-%d" % i,
                "description": "", "price": "1.00", "stock": "1", "available": "on",
                "image": image})
        steps.append({"step": "admin product image a lossless WebP image " + url,
                      "status": response.status_code})
    return steps
