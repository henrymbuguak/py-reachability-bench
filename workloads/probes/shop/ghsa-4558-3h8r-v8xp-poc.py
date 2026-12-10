"""poc-request for GHSA-4558-3h8r-v8xp: the shop admin uploads an ICO whose frame is a 32-bit BMP as a product image (file bmpframe.ico beside this probe). The BMP frame is read by the raw decoder (the label is unknown; this records the path).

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
        with (HERE / "bmpframe.ico").open("rb") as image:
            response = client.post(url, {
                "category": state["category"], "name": "Probe %d" % i, "slug": "probe-%d" % i,
                "description": "", "price": "1.00", "stock": "1", "available": "on",
                "image": image})
        steps.append({"step": "admin product image an ICO whose frame is a 32-bit BMP " + url,
                      "status": response.status_code})
    return steps
