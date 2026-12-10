"""negative-request for GHSA-44wm-f244-xhp3: a JPEG with an ICC profile is sent through every endpoint that takes a picture, and the pages that thumbnail pictures are opened.

Endpoints: admin forms with an ImageField: /admin/coach/coach/add/ (photo), /admin/sponsor/sponsor/add/ (logo), /admin/core/event/<id>/change/ (photo), /admin/core/eventpagecontent/<id>/change/ (background), /admin/story/story/add/ (image), /admin/pictures/stockpicture/add/ (photo); then the pages that thumbnail pictures (admin coach and sponsor lists, the event page).
"""

from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(project, settings, scratch, state):
    from django.test import Client as _Client
    from django.test.utils import setup_test_environment

    from core.models import User

    setup_test_environment()  # as the workload's run() does
    steps = []

    def Client():  # noqa: N802
        # behind PythonAnywhere's TLS proxy, as SECURE_PROXY_SSL_HEADER expects (the workload's)
        return _Client(HTTP_X_FORWARDED_PROTO="https")

    def step(name, call):
        try:
            response = call()
            steps.append({"step": name, "status": response.status_code})
            return response
        except Exception as exc:  # the app's own errors are recorded, not raised
            steps.append({"step": name, "status": "error: " + type(exc).__name__})
            return None

    org = Client()
    org.force_login(User.objects.get(email="organizer@example.org"))
    city = state["city"]
    from coach.models import Coach
    from core.models import Event, EventPageContent
    from sponsor.models import Sponsor

    visitor = Client()
    picture = HERE / "icc.jpeg"
    event = Event.objects.get(page_url=city)
    block = EventPageContent.objects.filter(event=event).first()
    # every admin form with an ImageField (coach, sponsor, event, page block, story, stock picture)
    for url, field in (("/admin/coach/coach/add/", "photo"),
                       ("/admin/sponsor/sponsor/add/", "logo"),
                       ("/admin/core/event/{}/change/".format(event.pk), "photo"),
                       ("/admin/core/eventpagecontent/{}/change/".format(block.pk), "background"),
                       ("/admin/story/story/add/", "image"),
                       ("/admin/pictures/stockpicture/add/", "photo")):
        _resubmit(step, org, url, field, picture)
    coaches = [c.pk for c in Coach.objects.filter(name="Probe")]
    sponsors = [s.pk for s in Sponsor.objects.filter(name="Probe")]
    if coaches:
        _attach(step, org, city, "coach", "coach", coaches)
    if sponsors:
        _attach(step, org, city, "partners", "sponsor", sponsors)
    _show(step, org, visitor, city)
    return steps


def _attach(step, org, city, block, related, pks):
    """Attach coaches or sponsors to one of the event's page blocks through the admin inline,
    as the workload does (core/admin.py EventPageContentAdmin)."""
    import re

    from core.models import EventPageContent

    content = EventPageContent.objects.get(event__page_url=city, name=block)
    url = "/admin/core/eventpagecontent/{}/change/".format(content.pk)
    page = step("admin page block " + block, lambda: org.get(url))
    if page is None:
        return
    prefixes = re.findall(r'name="([^"]+)-TOTAL_FORMS"', page.content.decode("utf-8"))
    data = {"event": content.event_id, "name": content.name, "content": content.content,
            "position": content.position, "is_public": "on" if content.is_public else ""}
    for prefix in prefixes:
        data.update({prefix + "-TOTAL_FORMS": "0", prefix + "-INITIAL_FORMS": "0",
                     prefix + "-MIN_NUM_FORMS": "0", prefix + "-MAX_NUM_FORMS": "1000"})
    for prefix in [p for p in prefixes if p.lower().endswith(related + "s")]:
        data[prefix + "-TOTAL_FORMS"] = str(len(pks))
        for i, pk in enumerate(pks):
            data["{}-{}-{}".format(prefix, i, related)] = str(pk)
    step("admin attach {}s to {}".format(related, block), lambda: org.post(url, data))


def _show(step, org, visitor, city):
    """The pages that thumbnail pictures: the admin's coach and sponsor lists and the event
    page's coach and partner blocks (easy_thumbnails, THUMBNAIL_PRESERVE_EXTENSIONS)."""
    step("admin coach list", lambda: org.get("/admin/coach/coach/"))
    step("admin sponsor list", lambda: org.get("/admin/sponsor/sponsor/"))
    step("event page", lambda: visitor.get("/{}/".format(city)))


def _form_data(html):
    """The admin change form's current values: what a browser would send back unchanged."""
    from html.parser import HTMLParser

    class Form(HTMLParser):
        def __init__(self):
            HTMLParser.__init__(self)
            self.data, self.select, self.multi, self.text = [], None, False, None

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
        if k == "csrfmiddlewaretoken" or k.startswith("_"):
            continue
        out.setdefault(k, []).append(v)
    return {k: (v if len(v) > 1 else v[0]) for k, v in out.items()}


def _resubmit(step, client, url, field, path):
    """GET an admin form, send it back with `field` set to the file at `path`."""
    page = step("admin form " + url, lambda: client.get(url))
    data = _form_data(page.content.decode("utf-8")) if page is not None else {}
    if not data.get("name"):
        data["name"] = "Probe"
    with open(str(path), "rb") as handle:
        data[field] = handle
        step("admin upload " + url, lambda: client.post(url, data))
