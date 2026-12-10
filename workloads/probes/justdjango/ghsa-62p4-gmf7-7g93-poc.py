"""poc-request for GHSA-62p4-gmf7-7g93: an admin uploads an ICO whose frame is a 32-bit BMP (file bmpframe.ico beside this probe). IcoImageFile._open loads the frame and builds its alpha mask with frombuffer('L').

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
        with (HERE / "bmpframe.ico").open("rb") as image:
            data = {"title": "Probe", "price": "1", "category": "S", "label": "P", "slug": "probe-%d" % i, "description": "x"}
            data['image'] = image
            response = client.post(url, data)
        steps.append({"step": 'upload an ICO whose frame is a 32-bit BMP' + " " + url, "status": response.status_code})
    return steps
