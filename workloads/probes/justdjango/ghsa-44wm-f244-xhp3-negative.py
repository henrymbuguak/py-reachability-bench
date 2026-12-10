"""negative-request for GHSA-44wm-f244-xhp3: an admin uploads a JPEG with an ICC profile (file icc.jpeg beside this probe). An ICC profile is what ImageCms would read.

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
        with (HERE / "icc.jpeg").open("rb") as image:
            data = {"title": "Probe", "price": "1", "category": "S", "label": "P", "slug": "probe-%d" % i, "description": "x"}
            data['image'] = image
            response = client.post(url, data)
        steps.append({"step": 'upload a JPEG with an ICC profile' + " " + url, "status": response.status_code})
    return steps
