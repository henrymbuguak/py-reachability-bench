"""negative-request for GHSA-gg2r-wvfm-q9rx: An RLE (version 2) MSP image is sent to every endpoint that takes a picture, and the pages and files that show pictures are opened. The probe records which Pillow decoders are made and which are fed data, by wrapping Image._getdecoder (the decoders are unchanged).

Endpoints: POST /dcim/sites/<id>/images/add/, POST /api/extras/image-attachments/, POST /dcim/device-types/<id>/edit/ (front and rear image), PATCH /api/dcim/device-types/<id>/; then the site and device type pages, GET /api/extras/image-attachments/ and each file under /media/.
"""

from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(project, settings, scratch, state):
    import json

    from django.contrib.auth.models import User
    from django.test import Client
    from django.test.utils import setup_test_environment

    setup_test_environment()  # as the workload's run() does
    steps = []

    def step(name, call):
        try:
            response = call()
            steps.append({"step": name, "status": response.status_code})
            return response
        except Exception as exc:  # the app's own errors are recorded, not raised
            steps.append({"step": name, "status": "error: " + type(exc).__name__})
            return None

    # the workload's API token (setup) and a logged-in operator in the web UI
    api = Client(HTTP_AUTHORIZATION="Token 0123456789abcdef0123456789abcdef01234567", HTTP_ACCEPT="application/json")
    ui = Client()
    ui.force_login(User.objects.get(username="admin"))

    def create(endpoint, data):
        response = step("api create " + endpoint, lambda: api.post(
            "/api/{}/".format(endpoint), json.dumps(data), content_type="application/json"))
        return response.json()["id"] if response is not None and response.status_code == 201 else None

    from PIL import Image as PILImage

    made, decoded = [], []
    original_getdecoder = PILImage._getdecoder

    class Recorded:
        """Pillow's decoder, unchanged; records that data was fed to it."""
        def __init__(self, decoder, name):
            self._decoder, self._name = decoder, name

        def __getattr__(self, attr):
            return getattr(self._decoder, attr)

        def decode(self, data):
            decoded.append(self._name)
            return self._decoder.decode(data)

    def getdecoder(mode, decoder_name, args, extra=()):
        made.append(decoder_name)
        return Recorded(original_getdecoder(mode, decoder_name, args, extra), decoder_name)

    PILImage._getdecoder = getdecoder
    site = create("dcim/sites", {"name": "Probe", "slug": "probe", "status": "active"})
    from django.test.client import BOUNDARY, MULTIPART_CONTENT, encode_multipart

    from dcim.models import DeviceType
    from extras.models import ImageAttachment

    maker = create("dcim/manufacturers", {"name": "Probe", "slug": "probe"})
    dtype = create("dcim/device-types", {"manufacturer": maker, "model": "P1", "slug": "p1"})
    picture = HERE / "rle.msp"

    def send(name, call):
        with open(str(picture), "rb") as image:
            step(name, lambda: call(image))

    # every endpoint that takes a picture: image attachments (web UI and API) and device type
    # front and rear images (web UI and API)
    send("ui image attachment", lambda image: ui.post(
        "/dcim/sites/{}/images/add/".format(site), {"name": "ui", "image": image}))
    send("api image attachment", lambda image: api.post("/api/extras/image-attachments/", {
        "content_type": "dcim.site", "object_id": site, "name": "api", "image": image,
        "image_height": 1, "image_width": 1}))
    url = "/dcim/device-types/{}/edit/".format(dtype)
    page = step("ui device type form", lambda: ui.get(url))
    data = _form_data(page.content.decode("utf-8")) if page is not None else {}
    with open(str(picture), "rb") as front, open(str(picture), "rb") as rear:
        data.update({"front_image": front, "rear_image": rear})
        step("ui device type images", lambda: ui.post(url, data))
    send("api device type image", lambda image: api.patch(
        "/api/dcim/device-types/{}/".format(dtype),
        encode_multipart(BOUNDARY, {"front_image": image}), content_type=MULTIPART_CONTENT))
    # then where pictures are shown: the site and device type pages, the API, and the files
    step("site page", lambda: ui.get("/dcim/sites/{}/".format(site)))
    step("device type page", lambda: ui.get("/dcim/device-types/{}/".format(dtype)))
    step("api image attachments", lambda: api.get("/api/extras/image-attachments/"))
    files = [a.image.url for a in ImageAttachment.objects.all()]
    for d in DeviceType.objects.all():
        files += [f.url for f in (d.front_image, d.rear_image) if f]
    for path in files:
        step("media " + path, lambda: ui.get(path))
    steps.append({"step": "pillow decoders", "status": "ok", "made": sorted(set(made)),
                  "decoded": sorted(set(decoded))})
    return steps


def _form_data(html):
    """A change form's current values: what a browser would send back unchanged."""
    from html.parser import HTMLParser

    class Form(HTMLParser):
        def __init__(self):
            HTMLParser.__init__(self)
            self.data, self.select, self.text = [], None, None

        def handle_starttag(self, tag, attrs):
            a = dict(attrs)
            name = a.get("name")
            if tag == "input" and name and a.get("type", "text") not in ("file", "submit", "button"):
                if a.get("type") in ("checkbox", "radio"):
                    if "checked" in a:
                        self.data.append((name, a.get("value") or "on"))
                else:
                    self.data.append((name, a.get("value") or ""))
            elif tag == "select" and name:
                self.select = name
            elif tag == "option" and self.select and "selected" in a:
                self.data.append((self.select, a.get("value") or ""))
            elif tag == "textarea" and name:
                self.text = [name, ""]

        def handle_endtag(self, tag):
            if tag == "select":
                self.select = None
            elif tag == "textarea" and self.text:
                self.data.append(tuple(self.text))
                self.text = None

        def handle_data(self, data):
            if self.text:
                self.text[1] += data

    parser = Form()
    parser.feed(html)
    out = {}
    for k, v in parser.data:
        if k != "csrfmiddlewaretoken":
            out.setdefault(k, []).append(v)
    return {k: (v if len(v) > 1 else v[0]) for k, v in out.items()}
