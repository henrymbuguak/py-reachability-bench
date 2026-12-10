"""poc-request for GHSA-6r8x-57c9-28j4: the organizer adds a coach whose photo is a PNG wider than tall and larger than the 160x160 coach thumbnail, attaches the coach to the event page, and opens the pages that thumbnail it.

Endpoint: /admin/coach/coach/add/, then the admin coach and sponsor lists and the event page.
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

    visitor = Client()
    picture = HERE / "wide-large.png"
    with open(str(picture), "rb") as image:
        step("admin add coach", lambda: org.post("/admin/coach/coach/add/", {
            "name": "Probe coach", "twitter_handle": "", "url": "", "photo": image}))
    coach = Coach.objects.filter(name="Probe coach").first()
    if coach is not None:
        _attach(step, org, city, "coach", "coach", [coach.pk])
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
