"""negative-request for GHSA-3xv8-3j54-hgrp: an admin uploads a PCX image (the workload's own file). The decoder runs only if something calls load() on that format.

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
        with (Path(state["images"]) / "upload.pcx").open("rb") as image:
            data = {"title": "Probe", "price": "1", "category": "S", "label": "P", "slug": "probe-%d" % i, "description": "x"}
            data['image'] = image
            response = client.post(url, data)
        steps.append({"step": 'upload a PCX image' + " " + url, "status": response.status_code})
    return steps
