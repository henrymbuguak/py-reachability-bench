"""Workload for babybuddy/babybuddy at d9485f02 (Django 3.2, Django REST framework, plotly).

Shaped like the project's own deployment (Procfile, docker-compose.example.sqlite.yml): DEBUG
off, `manage.py migrate` (Baby Buddy's override, which creates the admin user) and
`createcachetable`, whitenoise
serving the static files the repository ships. Caregivers log in and record everything the app
tracks, upload a child's picture in every image format, read the dashboards and the plotly
reports, use the REST API with a token, and change their settings and language; the admin
manages users.

Setup makes a few weeks of history through the ORM only, so it imports nothing production
would not (observe.py counts modules setup loads).

The clock is fixed: `django.utils.timezone.now`, which every date in the app comes from, starts
at noon UTC on the pinned commit's day and moves one second per call. With the real clock, the
lines the timeline, dashboard cards and sleep reports ran changed with the time of day of the
run (whether a seeded sleep crossed midnight), so line coverage could not be reproduced. Loaded
modules and executed functions did not change.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import sys
from pathlib import Path

from bench_images import FORMATS, make_images  # observe.py puts this folder on sys.path

WHEN = "%Y-%m-%d %H:%M"
START = dt.datetime(2021, 5, 31, 12, 0, tzinfo=dt.timezone.utc)  # the pinned commit's day


def _fix_clock():
    """Replace timezone.now with a clock that starts at START and ticks one second per call."""
    from django.utils import timezone

    ticks = [0]

    def now():
        ticks[0] += 1
        return START + dt.timedelta(seconds=ticks[0])

    timezone.now = now


def startup(project, settings, scratch):
    (scratch / "eval_settings.py").write_text(
        "from {} import *  # noqa\n"
        "DEBUG = False\n"
        "DATABASES = {{'default': {{'ENGINE': 'django.db.backends.sqlite3', 'NAME': {!r}}}}}\n"
        "MEDIA_ROOT = {!r}\n"
        "ALLOWED_HOSTS = ['testserver']\n"
        "EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'\n".format(
            settings, str(scratch / "db.sqlite3"), str(scratch / "media")),
        encoding="utf-8",
    )
    sys.path.insert(0, str(scratch))
    os.environ["DJANGO_SETTINGS_MODULE"] = "eval_settings"
    import django

    django.setup()
    _fix_clock()
    from django.core.management import call_command

    # docker-compose.example.sqlite.yml: migrate (creates admin/admin), createcachetable
    call_command("migrate", verbosity=0)
    call_command("createcachetable", verbosity=0)
    import babybuddy.wsgi  # noqa: F401 - Procfile: gunicorn babybuddy.wsgi:application


def setup(project, settings, scratch):
    """Before observation, after start-up: test data."""
    images = make_images(scratch)
    from django.utils import timezone

    from core import models

    child = models.Child.objects.create(first_name="Ada", last_name="Lee",
                                        birth_date=dt.date(2021, 3, 1))
    now = timezone.now()
    for day in range(21):
        t = now - dt.timedelta(days=day, hours=2)
        models.DiaperChange.objects.create(child=child, time=t, wet=True, solid=day % 2 == 0,
                                           color="brown" if day % 2 == 0 else "",
                                           amount=1.5)
        models.Feeding.objects.create(child=child, start=t - dt.timedelta(minutes=40),
                                      end=t - dt.timedelta(minutes=20), type="formula",
                                      method="bottle", amount=3.0)
        models.Sleep.objects.create(child=child, start=t - dt.timedelta(hours=8),
                                    end=t - dt.timedelta(hours=6))
        models.TummyTime.objects.create(child=child, start=t - dt.timedelta(minutes=10),
                                        end=t - dt.timedelta(minutes=5))
        models.Weight.objects.create(child=child, weight=4 + day / 10,
                                     date=(t - dt.timedelta(days=day)).date())
        models.Temperature.objects.create(child=child, temperature=36.6, time=t)
    return {"images": str(images), "child": child.slug}


def run(project, settings, scratch, state):
    from django.test import Client
    from django.test.utils import setup_test_environment
    from django.utils import timezone

    setup_test_environment()
    steps = []

    def step(name, call):
        try:
            response = call()
            steps.append({"step": name, "status": response.status_code})
            return response
        except Exception as exc:  # the app's own errors are data; carry on
            import traceback

            frames = traceback.extract_tb(exc.__traceback__)[-4:]
            steps.append({"step": name, "status": "error: " + type(exc).__name__,
                          "detail": str(exc)[:200],
                          "where": ["{}:{} {}".format(f.filename, f.lineno, f.name)
                                    for f in frames]})
            return None

    now = timezone.localtime()
    at = lambda minutes: (now - dt.timedelta(minutes=minutes)).strftime(WHEN)  # noqa: E731
    slug = state["child"]

    anon = Client()
    step("root", lambda: anon.get("/"))
    step("login form", lambda: anon.get("/login/"))
    step("static css", lambda: anon.get("/static/babybuddy/css/app.css"))
    step("bad login", lambda: anon.post("/login/", {"username": "admin", "password": "x"}))
    step("password reset form", lambda: anon.get("/password_reset/"))
    step("password reset", lambda: anon.post("/password_reset/", {"email": "a@example.org"}))

    admin = Client()
    step("login", lambda: admin.post("/login/", {"username": "admin", "password": "admin"}))
    step("root router", lambda: admin.get("/"))
    step("welcome", lambda: admin.get("/welcome/"))
    step("dashboard", lambda: admin.get("/dashboard/"))
    step("child dashboard", lambda: admin.get("/children/{}/dashboard/".format(slug)))

    # --- a second child, with a picture in every format ------------------------------------
    step("add child form", lambda: admin.get("/children/add/"))
    for fmt in FORMATS:
        path = Path(state["images"]) / ("upload." + fmt)
        with path.open("rb") as image:
            step("add child picture " + fmt, lambda: admin.post("/children/add/", {
                "first_name": "Kid", "last_name": fmt.upper(), "birth_date": "2021-04-01",
                "picture": image}))
    step("children", lambda: admin.get("/children/"))
    step("child", lambda: admin.get("/children/{}/".format(slug)))
    step("child edit", lambda: admin.post("/children/{}/edit/".format(slug), {
        "first_name": "Ada", "last_name": "Lee", "birth_date": "2021-03-01"}))
    step("child delete form", lambda: admin.get("/children/kid-png/delete/"))
    step("child delete wrong name", lambda: admin.post("/children/kid-png/delete/",
                                                       {"confirm_name": "nope"}))
    step("child delete", lambda: admin.post("/children/kid-png/delete/",
                                            {"confirm_name": "Kid PNG"}))

    from core.models import Child

    child_id = Child.objects.get(slug=slug).id

    # --- everything a caregiver records, then edits and deletes ----------------------------
    entries = [
        ("changes", {"time": at(5), "wet": "on", "solid": "on", "color": "green",
                     "amount": "2", "notes": "after lunch"}),
        ("feedings", {"start": at(60), "end": at(45), "type": "breast milk",
                      "method": "left breast", "notes": ""}),
        ("feedings", {"start": at(40), "end": at(30), "type": "solid food",
                      "method": "parent fed", "amount": "1"}),
        ("notes", {"note": "First smile **today**", "time": at(1)}),
        ("sleep", {"start": at(200), "end": at(90), "notes": "nap"}),
        ("temperature", {"temperature": "37.9", "time": at(2), "notes": "fever?"}),
        ("tummy-time", {"start": at(20), "end": at(15), "milestone": "Rolled over"}),
        ("weight", {"weight": "5.2", "date": now.strftime("%Y-%m-%d"), "notes": ""}),
    ]
    for kind, data in entries:
        data = dict(data, child=child_id)
        step("{} list".format(kind), lambda: admin.get("/{}/".format(kind)))
        step("{} add form".format(kind), lambda: admin.get("/{}/add/".format(kind)))
        step("{} add".format(kind), lambda: admin.post("/{}/add/".format(kind), data))
        step("{} add invalid".format(kind), lambda: admin.post("/{}/add/".format(kind),
                                                               {"child": child_id}))
        step("{} list filtered".format(kind), lambda: admin.get(
            "/{}/?child={}&page=2".format(kind, slug)))
    from core import models

    for kind, model in (("changes", models.DiaperChange), ("feedings", models.Feeding),
                        ("notes", models.Note), ("sleep", models.Sleep),
                        ("temperature", models.Temperature), ("tummy-time", models.TummyTime),
                        ("weight", models.Weight)):
        pk = model.objects.order_by("-pk").first().pk
        step("{} edit form".format(kind), lambda: admin.get("/{}/{}/".format(kind, pk)))
        step("{} delete".format(kind), lambda: admin.post("/{}/{}/delete/".format(kind, pk)))

    # --- timers: start one, stop it into a feeding, quick timers, clean-up -----------------
    step("timer add", lambda: admin.post("/timers/add/", {
        "child": child_id, "name": "Feed", "start": at(25)}))
    step("timer quick", lambda: admin.post("/timers/add/quick/"))
    step("timers", lambda: admin.get("/timers/"))
    timer = models.Timer.objects.filter(name="Feed").first()
    if timer is not None:
        t = "/timers/{}/".format(timer.pk)
        step("timer detail", lambda: admin.get(t))
        step("timer edit", lambda: admin.post(t + "edit/", {
            "child": child_id, "name": "Feed left", "start": at(30)}))
        step("feeding from timer form", lambda: admin.get(
            "/feedings/add/?timer={}".format(timer.pk)))
        step("feeding from timer", lambda: admin.post(
            "/feedings/add/?timer={}".format(timer.pk), {
                "child": child_id, "start": at(30), "end": at(0), "type": "formula",
                "method": "bottle", "amount": "4"}))
        step("timer restart", lambda: admin.post(t + "restart/"))
        step("timer stop", lambda: admin.post(t + "stop/"))
        step("timer delete", lambda: admin.post(t + "delete/"))
    step("timers delete inactive", lambda: admin.post("/timers/delete-inactive/"))

    # --- reports (plotly) ------------------------------------------------------------------
    for report in ("changes/amounts", "changes/lifetimes", "changes/types", "feeding/amounts",
                   "feeding/duration", "sleep/pattern", "sleep/totals", "weight/weight"):
        step("report " + report, lambda: admin.get(
            "/children/{}/reports/{}/".format(slug, report)))

    # --- REST API, token and session -------------------------------------------------------
    from django.contrib.auth.models import User
    from rest_framework.authtoken.models import Token

    token = Token.objects.get_or_create(user=User.objects.get(username="admin"))[0].key
    api = Client(HTTP_AUTHORIZATION="Token " + token)
    for endpoint in ("children", "changes", "feedings", "notes", "sleep", "temperature",
                     "timers", "tummy-times", "weight"):
        step("api " + endpoint, lambda: api.get("/api/{}/?limit=5".format(endpoint)))
    step("api filter", lambda: api.get("/api/feedings/?child={}&type=formula".format(child_id)))
    step("api create note", lambda: api.post("/api/notes/", json.dumps({
        "child": child_id, "note": "from the API"}), content_type="application/json"))
    step("api create sleep", lambda: api.post("/api/sleep/", json.dumps({
        "child": child_id, "start": (now - dt.timedelta(hours=3)).isoformat(),
        "end": (now - dt.timedelta(hours=2)).isoformat()}), content_type="application/json"))
    step("api create bad", lambda: api.post("/api/weight/", json.dumps({"child": 999}),
                                            content_type="application/json"))
    step("api patch", lambda: api.patch("/api/children/{}/".format(slug), json.dumps({
        "first_name": "Adah"}), content_type="application/json"))
    step("api no token", lambda: Client().get("/api/children/"))
    step("api schema", lambda: admin.get("/api/schema"))
    step("api login form", lambda: anon.get("/api/auth/login/"))

    # --- user settings, language, password, users ------------------------------------------
    step("settings form", lambda: admin.get("/user/settings/"))
    step("settings", lambda: admin.post("/user/settings/", {
        "first_name": "Ad", "last_name": "Min", "email": "admin@example.org",
        "dashboard_refresh_rate": "", "dashboard_hide_empty": "on", "language": "de",
        "timezone": "Europe/Berlin"}))
    step("dashboard de", lambda: admin.get("/dashboard/"))
    from django.urls import reverse

    slug = Child.objects.get(id=child_id).slug  # the API renamed the child
    step("set language", lambda: admin.post(reverse("set_language"), {"language": "fr",
                                                                      "next": "/"}))
    step("dashboard fr", lambda: admin.get("/children/{}/dashboard/".format(slug)))
    step("reset api key", lambda: admin.get("/user/reset-api-key/"))
    step("users", lambda: admin.get("/users/"))
    step("user add", lambda: admin.post("/users/add/", {
        "username": "nanny", "first_name": "Na", "last_name": "Ny",
        "email": "nanny@example.org", "is_staff": "", "password1": "Tr0ub4dor&3x",
        "password2": "Tr0ub4dor&3x"}))
    nanny = User.objects.filter(username="nanny").first()
    if nanny is not None:
        step("user edit", lambda: admin.post("/users/{}/edit/".format(nanny.pk), {
            "username": "nanny", "first_name": "Nan", "last_name": "Ny",
            "email": "nanny@example.org", "is_staff": "on", "is_active": "on"}))
        carer = Client()
        step("nanny login", lambda: carer.post("/login/", {
            "username": "nanny", "password": "Tr0ub4dor&3x"}))
        step("nanny password", lambda: carer.post("/user/password/", {
            "old_password": "Tr0ub4dor&3x", "new_password1": "C0rrect-h0rse",
            "new_password2": "C0rrect-h0rse"}))
        step("nanny dashboard", lambda: carer.get("/dashboard/"))
        step("user delete", lambda: admin.post("/users/{}/delete/".format(nanny.pk)))

    # --- the admin -------------------------------------------------------------------------
    for page in ("", "auth/user/", "core/child/", "core/feeding/", "core/timer/",
                 "core/diaperchange/?q=brown", "core/weight/1/change/"):
        step("admin " + (page or "index"), lambda: admin.get("/admin/" + page))
    step("admin import form", lambda: admin.get("/admin/core/feeding/import/"))
    step("admin export", lambda: admin.post("/admin/core/feeding/export/", {"file_format": "0"}))
    step("logout", lambda: admin.get("/logout/"))

    # --- the production server (Procfile: gunicorn) takes a few real requests -------------
    from bench_server import serve

    steps += serve(project, scratch, ["/", "/login/", "/static/babybuddy/css/app.css",
                                      "/api/children/", "/no/such/page/"])
    return steps
