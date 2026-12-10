"""Workload for DjangoGirls/djangogirls at a20a4499 (Django 2.0, Python 3.5).

Shaped like the production site (README "Hosting on PythonAnywhere", djangogirls/settings.py):
DEBUG off (DJANGO_DEBUG=FALSE in projects.yaml), mail through django-sendgrid-v5 with a
placeholder key, so the real mail path runs and fails offline as any outage would. Data is the
repository's own sample_db.json (README), with the Amsterdam event made live and open.
reCAPTCHA uses django-recaptcha's test switch for the application form only (see setup).

Visitors read the site, an attendee applies and answers the RSVP, someone asks to organize an
event through the multi-step wizard (its geocoding call fails offline), a visitor writes
through the contact form (its reCAPTCHA check fails offline), and an organizer reviews applications, changes states, downloads the
CSV and e-mails applicants. The admin (django-suit) covers the models; the organizer adds coaches
and sponsors with a picture in every image format and attaches them to the event page, whose
thumbnails easy_thumbnails makes.

The project runs on PostgreSQL in production; SQLite stands in here. Scheduled management
commands are left out: they read IMAP mailboxes or call third-party APIs.
"""

import datetime as dt
import os
import sys

from bench_images import FORMATS, make_images  # observe.py puts this folder on sys.path


def startup(project, settings, scratch):
    (scratch / "eval_settings.py").write_text(
        "from {} import *  # noqa\n"
        "DATABASES = {{'default': {{'ENGINE': 'django.db.backends.sqlite3', 'NAME': {!r}}}}}\n"
        "MEDIA_ROOT = {!r}\n"
        "EMAIL_BACKEND = 'sendgrid_backend.SendgridBackend'\n"
        "SENDGRID_API_KEY = 'placeholder'\n".format(
            settings, str(scratch / "db.sqlite3"), str(scratch / "media")),
        encoding="utf-8",
    )
    sys.path.insert(0, str(scratch))
    os.environ["DJANGO_SETTINGS_MODULE"] = "eval_settings"
    # django-recaptcha's own test switch: the response "PASSED" is accepted without calling
    # Google; any other response still goes through the real verify call (and fails offline).
    os.environ["RECAPTCHA_TESTING"] = "True"
    import django

    django.setup()
    from django.core.management import call_command

    call_command("migrate", verbosity=0)
    import djangogirls.wsgi  # noqa: F401 - the WSGI entry point PythonAnywhere loads


def setup(project, settings, scratch):
    """Before observation, after start-up: test data."""
    from django.core.management import call_command

    call_command("loaddata", str(project / "sample_db.json"), verbosity=0)  # README
    from django.utils import timezone

    from applications.models import Form
    from core.models import Event, User

    now = timezone.now()
    event = Event.objects.get(page_url="amsterdam")
    event.date = (now + dt.timedelta(days=60)).date()
    event.is_page_live = True
    event.save()
    Form.objects.filter(event=event).update(open_from=now - dt.timedelta(days=1),
                                            open_until=now + dt.timedelta(days=30))
    organizer = User.objects.create_superuser("organizer@example.org", "s3cret-pass")
    event.team.add(organizer)
    return {"city": event.page_url, "images": str(make_images(scratch))}


def run(project, settings, scratch, state):
    from django.test import Client as _Client
    from django.test.utils import setup_test_environment

    setup_test_environment()
    steps = []

    def Client():  # noqa: N802
        # Behind PythonAnywhere's TLS proxy, as settings.SECURE_PROXY_SSL_HEADER expects;
        # otherwise every request is redirected to https.
        return _Client(HTTP_X_FORWARDED_PROTO="https")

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

    city = state["city"]
    visitor = Client()
    for path in ("/", "/events/", "/events/map/", "/events/calendar.ics", "/resources/",
                 "/newsletter/", "/faq/", "/foundation/", "/foundation/governing-document/",
                 "/contribute/", "/donate/", "/2015/", "/2016-2017/", "/terms-conditions/",
                 "/privacy-cookies/", "/coc/", "/coc/es/", "/coc/fr/", "/story/",
                 "/organize/", "/organize/prerequisites/", "/organize/commitment/",
                 "/organize/remote_or_in_person/", "/organize/suspend/",
                 "/pages/in-your-city/", "/pages/coc/", "/{}/".format(city), "/berlin1/",
                 "/no/such/page/", "/contact/"):
        step("GET " + path, lambda: visitor.get(path))

    # --- an attendee applies, then answers the RSVP ----------------------------------------
    from applications.models import Application, Question

    answers = {"newsletter_optin": "yes", "g-recaptcha-response": "PASSED"}
    for q in Question.objects.filter(form__event__page_url=city):
        name = "question_{}".format(q.pk)
        if q.question_type == "email":
            answers[name] = "ann@example.org"
        elif q.question_type == "choices":
            choices = q.choices.split(";")
            answers[name] = choices if q.is_multiple_choice else choices[0]
        else:
            answers[name] = "Ann <b>Lee</b>, ünïcode & more"
    step("apply form", lambda: visitor.get("/{}/apply/".format(city)))
    step("apply", lambda: visitor.post("/{}/apply/".format(city), answers))
    step("apply again (duplicate e-mail)", lambda: visitor.post(
        "/{}/apply/".format(city), answers))
    # newsletter "yes" subscribes through Mailchimp, which fails offline; "no" does not
    other = {k: ("bo@example.org" if v == "ann@example.org" else v) for k, v in answers.items()}
    other["newsletter_optin"] = "no"
    step("apply, no newsletter", lambda: Client().post("/{}/apply/".format(city), other))
    step("apply incomplete", lambda: visitor.post("/{}/apply/".format(city),
                                                  {"newsletter_optin": "no"}))
    step("apply closed event", lambda: visitor.get("/berlin1/apply/"))
    application = Application.objects.filter(email="ann@example.org").first()

    # --- organizing a new event: the wizard, both paths -----------------------------------
    date = (dt.date.today() + dt.timedelta(days=150)).strftime("%Y-%m-%d")
    management = "organize_form_wizard-current_step"
    for remote in ("False", "True"):
        wizard = Client()
        flow = [
            ("previous_event", {"previous_event-has_organized_before": "False"}),
            ("application", {"application-about_you": "I teach Python",
                             "application-why": "To grow the community",
                             "application-involvement": ["coach", "attendee"],
                             "application-experience": "PyCon"}),
            ("organizers", {"organizers-TOTAL_FORMS": "2", "organizers-INITIAL_FORMS": "0",
                            "organizers-MIN_NUM_FORMS": "1", "organizers-MAX_NUM_FORMS": "10",
                            "organizers-0-email": "lead@example.org",
                            "organizers-0-first_name": "Lea", "organizers-0-last_name": "D",
                            "organizers-1-email": "co@example.org",
                            "organizers-1-first_name": "Co", "organizers-1-last_name": "O"}),
            ("workshop_type", {"workshop_type-remote": remote}),
        ]
        if remote == "True":
            flow.append(("workshop_remote", {
                "workshop_remote-date": date, "workshop_remote-city": "Nairobi",
                "workshop_remote-country": "KE", "workshop_remote-sponsorship": "Local firms",
                "workshop_remote-coaches": "Ten", "workshop_remote-tools": "Zoom",
                "workshop_remote-diversity": "Yes", "workshop_remote-additional": "-"}))
        else:
            flow.append(("workshop", {
                "workshop-date": date, "workshop-city": "Mombasa", "workshop-country": "KE",
                "workshop-venue": "Library", "workshop-sponsorship": "Local firms",
                "workshop-coaches": "Ten", "workshop-safety": "Plan", "workshop-diversity": "Yes",
                "workshop-additional": "-"}))
        step("organize wizard start", lambda: wizard.get("/organize/form/"))
        for name, data in flow:
            data = dict(data, **{management: name})
            step("organize {} {}".format(name, "remote" if remote == "True" else "in person"),
                 lambda: wizard.post("/organize/form/{}/".format(name), data, follow=True))
    step("organize thank you", lambda: visitor.get("/organize/form/thank_you/"))

    step("contact", lambda: visitor.post("/contact/", {
        "contact_type": "organizers", "event": "", "name": "Ann", "email": "ann@example.org",
        "message": "Hello", "g-recaptcha-response": "offline"}))

    # --- an organizer reviews applications ------------------------------------------------
    org = Client()
    step("login form", lambda: org.get("/admin/login/"))
    step("bad login", lambda: org.post("/admin/login/", {
        "username": "organizer@example.org", "password": "x"}))
    step("login", lambda: org.post("/admin/login/", {
        "username": "organizer@example.org", "password": "s3cret-pass", "next": "/admin/"}))
    base = "/{}/applications/".format(city)
    step("applications", lambda: org.get(base))
    step("applications filtered", lambda: org.get(
        base + "?state=submitted&state=accepted&order=-average_score"))
    if application is not None:
        step("application detail", lambda: org.get(base + str(application.number)))
        step("score and comment", lambda: org.post(base + str(application.number), {
            "score": "4", "comment": "Strong motivation"}))
        step("change state", lambda: org.post(base + "change_state/", {
            "state": "accepted", "application": [application.id]}))
        step("change rsvp", lambda: org.post(base + "change_rsvp/", {
            "rsvp_status": "waiting", "application": [application.id]}))
        application.refresh_from_db()
        yes = application.get_rsvp_yes_code()
        application.save()
        step("rsvp yes", lambda: visitor.get("/{}/rsvp/{}".format(city, yes)))
        step("rsvp again", lambda: visitor.get("/{}/rsvp/{}".format(city, yes)))
        step("rsvp bad code", lambda: visitor.get("/{}/rsvp/nope".format(city)))
    step("applications csv", lambda: org.get(base + "download/?state=accepted"))
    step("communication", lambda: org.get("/{}/communication/".format(city)))
    step("compose form", lambda: org.get("/{}/communication/compose/".format(city)))
    step("compose and send", lambda: org.post("/{}/communication/compose/".format(city), {
        "subject": "See you soon", "text": "Bring a laptop. {{ rsvp_yes_link }}",
        "recipients_group": "state_accepted", "submit": "1"}, follow=True))
    step("compose draft", lambda: org.post("/{}/communication/compose/".format(city), {
        "subject": "Draft", "text": "Hi", "recipients_group": "rsvp_yes"}))

    for page in ("", "core/event/", "core/event/add/", "core/user/", "applications/form/",
                 "applications/application/", "applications/email/", "organize/eventapplication/",
                 "story/story/", "patreonmanager/patron/", "sponsor/sponsor/", "flatpages/flatpage/",
                 "core/event/2/change/", "applications/form/1/change/"):
        step("admin " + (page or "index"), lambda: org.get("/admin/" + page))
    step("admin search", lambda: org.get("/admin/core/event/?q=amsterdam"))

    # --- the organizer adds coaches and sponsors with pictures, in every image format -------
    # Coach.photo and Sponsor.logo are ImageFields; the coach list (photo_display_for_admin)
    # and the event page's coach and partner blocks (includes/_coach.html, _sponsor.html)
    # thumbnail them with easy_thumbnails, keeping the source format
    # (THUMBNAIL_PRESERVE_EXTENSIONS = True).
    from coach.models import Coach
    from sponsor.models import Sponsor

    images = state["images"]
    for fmt in FORMATS:
        path = os.path.join(images, "upload." + fmt)
        with open(path, "rb") as image:
            step("admin add coach " + fmt, lambda: org.post("/admin/coach/coach/add/", {
                "name": "Coach " + fmt, "twitter_handle": "", "url": "", "photo": image}))
        with open(path, "rb") as image:
            step("admin add sponsor " + fmt, lambda: org.post("/admin/sponsor/sponsor/add/", {
                "name": "Sponsor " + fmt, "url": "", "description": "", "logo": image}))
    coaches = [c.pk for c in Coach.objects.filter(name__startswith="Coach ")]
    sponsors = [s.pk for s in Sponsor.objects.filter(name__startswith="Sponsor ")]
    _attach(step, org, city, "coach", "coach", coaches)
    _attach(step, org, city, "partners", "sponsor", sponsors)
    step("admin coach list (thumbnails)", lambda: org.get("/admin/coach/coach/"))
    step("admin sponsor list", lambda: org.get("/admin/sponsor/sponsor/"))
    step("event page with coaches and sponsors", lambda: visitor.get("/{}/".format(city)))

    step("password reset", lambda: visitor.post("/account/password_reset/", {
        "email": "organizer@example.org"}))
    step("logout", lambda: org.get("/admin/logout/"))
    return steps


def _attach(step, org, city, block, related, pks):
    """Attach coaches or sponsors to one of the event's page blocks through the admin's inline
    (core/admin.py EventPageContentAdmin: SponsorInline, CoachInline), as an organizer does.
    The inline formsets' prefixes are read from the change form."""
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
    mine = [p for p in prefixes if p.lower().endswith(related + "s")]
    for prefix in mine:
        data[prefix + "-TOTAL_FORMS"] = str(len(pks))
        for i, pk in enumerate(pks):
            data["{}-{}-{}".format(prefix, i, related)] = str(pk)
    step("admin attach {}s to {}".format(related, block), lambda: org.post(url, data))
