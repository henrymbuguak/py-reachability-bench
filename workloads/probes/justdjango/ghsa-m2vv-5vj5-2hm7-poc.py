"""poc-request for GHSA-m2vv-5vj5-2hm7: an admin uploads a GIF image (the workload's own file). 

Production endpoints that take an image: /admin/core/item/add/.
"""

from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(project, settings, scratch, state):
    from django.contrib.auth import get_user_model
    from django.test import Client

    client = Client()
    client.force_login(get_user_model().objects.get(username='admin'))
    steps = []
    for i, url in enumerate(['/admin/core/item/add/']):
        with (Path(state["images"]) / "upload.gif").open("rb") as image:
            data = {"title": "Probe", "price": "1", "category": "S", "label": "P", "slug": "probe-%d" % i, "description": "x"}
            data['image'] = image
            response = client.post(url, data)
        steps.append({"step": 'upload a GIF image' + " " + url, "status": response.status_code})
    return steps
