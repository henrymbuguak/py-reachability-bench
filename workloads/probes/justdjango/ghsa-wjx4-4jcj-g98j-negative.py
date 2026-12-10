"""negative-request for GHSA-wjx4-4jcj-g98j: an admin uploads a PNG image (file plain.png beside this probe). Uploads are the only input the app takes; the code (FreeType fonts) runs only if something applies that operation.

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
        with (HERE / "plain.png").open("rb") as image:
            data = {"title": "Probe", "price": "1", "category": "S", "label": "P", "slug": "probe-%d" % i, "description": "x"}
            data['image'] = image
            response = client.post(url, data)
        steps.append({"step": 'upload a PNG image' + " " + url, "status": response.status_code})
    return steps
