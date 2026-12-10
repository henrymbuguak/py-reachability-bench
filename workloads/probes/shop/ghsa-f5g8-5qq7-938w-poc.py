"""poc-request for GHSA-f5g8-5qq7-938w (Pillow PcxImageFile._open): the shop admin uploads one
PCX product image, which Django's ImageField opens and verifies.

The image is the workload's own PCX (setup's make_images); the admin logs in first.
"""

from pathlib import Path


def run(project, settings, scratch, state):
    from django.test import Client

    client = Client()
    client.force_login(_admin())
    with (Path(state["images"]) / "upload.pcx").open("rb") as image:
        response = client.post(
            "/admin/shop/product/add/",
            {"category": state["category"], "name": "Probe pcx", "slug": "probe-pcx",
             "description": "", "price": "1.00", "stock": "1", "available": "on",
             "image": image},
        )
    return [{"step": "admin upload pcx", "status": response.status_code}]


def _admin():
    from django.contrib.auth import get_user_model

    return get_user_model().objects.get(username="admin")
