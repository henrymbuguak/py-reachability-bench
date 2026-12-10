"""negative-request for GHSA-8843-m7mw-mxqm: an admin uploads an LZW-compressed TIFF image (file lzw.tiff beside this probe). The decoder runs only if something calls load() on that format.

Production endpoints that take an image: /admin/core/item/add/, /admin/core/item/1/change/.
"""

from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(project, settings, scratch, state):
    from django.contrib.auth import get_user_model
    from django.test import Client

    client = Client()
    client.force_login(get_user_model().objects.get(username='admin'))
    steps = []
    for i, url in enumerate(['/admin/core/item/add/', '/admin/core/item/1/change/']):
        with (HERE / "lzw.tiff").open("rb") as image:
            data = {"title": "Probe", "price": "1", "category": "S", "label": "P", "slug": "probe-%d" % i, "description": "x"}
            data['image'] = image
            response = client.post(url, data)
        steps.append({"step": 'upload an LZW-compressed TIFF image' + " " + url, "status": response.status_code})
    return steps
