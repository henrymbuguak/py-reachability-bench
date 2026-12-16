"""Workload for healthchecks/healthchecks at a0cd2c63 (Django 3.2).

Shaped like the project's own Docker deployment (docker/Dockerfile, docker/uwsgi.ini,
docker-compose.yml, .env): PostgreSQL, DEBUG off, static files collected and compressed before
start, and the two daemons that run beside the web app, sendalerts and sendreports. A new user signs up and logs in by the emailed link,
a returning user logs in with a password, and both use the dashboard, the integrations, the
ping endpoints, badges and the REST API; at the end uWSGI, as uwsgi.ini runs it, takes a few
real requests. Notifications that would leave the machine (webhooks) fail offline, as the app
expects them to sometimes; e-mail goes to Django's in-memory outbox.

Payloads follow the project's own tests (hc/*/tests). SMS, phone and chat integrations that
need an OAuth round trip to a third party are left out; their forms are still opened, with
placeholder keys so they are enabled as on a hosted instance.
"""

from __future__ import annotations

import json
import os
import re
import sys


def startup(project, settings, scratch):
    # docker/.env selects PostgreSQL (hc/settings.py reads DB and DB_*); the database is the
    # run's postgres service, the password a placeholder
    os.environ.update(DB="postgres", DB_HOST="postgres", DB_PORT="5432", DB_NAME="hc",
                      DB_USER="postgres", DB_PASSWORD="placeholder")
    (scratch / "eval_settings.py").write_text(
        "from {} import *  # noqa\n"
        "DEBUG = False\n"
        "STATIC_ROOT = {!r}\n"
        "ALLOWED_HOSTS = ['testserver']\n"
        "EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'\n"
        "REGISTRATION_OPEN = True\n"
        "BLOCKING_EMAILS = True\n"  # hc.lib.emails: send in this thread, not a new one
        # Integrations a hosted instance turns on, with placeholder keys (none is called:
        # the network is off). Shell, Signal and Apprise stay off, as they are by default.
        "DISCORD_CLIENT_ID = DISCORD_CLIENT_SECRET = 'placeholder'\n"
        "LINENOTIFY_CLIENT_ID = LINENOTIFY_CLIENT_SECRET = 'placeholder'\n"
        "MATRIX_HOMESERVER = 'https://matrix.example.org'\n"
        "MATRIX_USER_ID = '@hc:example.org'\n"
        "MATRIX_ACCESS_TOKEN = 'placeholder'\n"
        "PD_VENDOR_KEY = 'placeholder'\n"
        "PUSHOVER_API_TOKEN = 'placeholder'\n"
        "PUSHOVER_SUBSCRIPTION_URL = 'https://pushover.example.org/subscribe'\n"
        "PUSHBULLET_CLIENT_ID = PUSHBULLET_CLIENT_SECRET = 'placeholder'\n"
        "SLACK_CLIENT_ID = SLACK_CLIENT_SECRET = 'placeholder'\n"
        "TELEGRAM_TOKEN = 'placeholder'\n"
        "TWILIO_ACCOUNT = TWILIO_AUTH = 'placeholder'\n"
        "TWILIO_FROM = '+15550000000'\n"
        "TWILIO_USE_WHATSAPP = True\n"
        "TRELLO_APP_KEY = 'placeholder'\n".format(
            settings, str(scratch / "static")),
        encoding="utf-8",
    )
    sys.path.insert(0, str(scratch))
    os.environ["DJANGO_SETTINGS_MODULE"] = "eval_settings"
    import django

    django.setup()
    from django.core.management import call_command

    call_command("migrate", verbosity=0)  # uwsgi.ini: hook-pre-app
    call_command("collectstatic", interactive=False, verbosity=0)  # Dockerfile
    call_command("compress", verbosity=0)
    # The Dockerfile runs collectstatic and compress in their own build steps, so the server
    # starts with a fresh template cache. Here they share the process, and offline compression
    # edits the cached templates it walks (it copies an {% if %} node shallowly, then assigns
    # into its conditions list); which templates depends on the walk order, so pages such as
    # the admin's failed some runs and not others. Empty the cache, as a new process would.
    # This reset is the harness's, not the app's: the Loader.reset calls it records in
    # startup_functions are never cited by a label.
    from django.template import engines

    for engine in engines.all():
        for loader in engine.engine.template_loaders:
            loader.reset()
    import hc.wsgi  # noqa: F401 - uwsgi.ini: module = hc.wsgi:application


def setup(project, settings, scratch):
    """Before observation, after start-up: test data."""
    from django.contrib.auth.models import User
    from hc.accounts.models import Profile, Project

    alice = User.objects.create_user("alice", "alice@example.org", "s3cret-pass")
    Profile.objects.create(user=alice)
    project = Project.objects.create(owner=alice, name="Alice's", api_key="A" * 32,
                                     api_key_readonly="R" * 32, badge_key="alice")
    admin = User.objects.create_superuser("admin", "admin@example.org", "s3cret-pass")
    Profile.objects.create(user=admin)
    return {"project": str(project.code)}


def run(project, settings, scratch, state):
    from django.core import mail
    from django.core.management import call_command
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

    def mailed(pattern):
        """The newest link matching pattern in the outbox, or a dead path if none came."""
        for message in reversed(mail.outbox):
            found = re.search(pattern, message.body)
            if found:
                return found.group(0)
        steps.append({"step": "no mail matching " + pattern, "status": "error",
                      "outbox": [m.subject for m in mail.outbox]})
        return "/no-mail/"

    def command(name, *args, **options):
        try:
            call_command(name, *args, **options)
            steps.append({"step": "manage.py " + name, "status": "ok"})
        except Exception as exc:
            steps.append({"step": "manage.py " + name, "status": "error: " +
                          type(exc).__name__, "detail": str(exc)[:200]})

    # --- a visitor, then a new user signing up and logging in by the e-mailed link ----------
    visitor = Client()
    step("home", lambda: visitor.get("/"))
    step("docs", lambda: visitor.get("/docs/"))
    for doc in ("api", "configuring_notifications", "bash", "python", "cron"):
        step("docs " + doc, lambda: visitor.get("/docs/{}/".format(doc)))
    step("docs cron", lambda: visitor.get("/docs/cron/"))
    step("not found", lambda: visitor.get("/no/such/page/"))
    step("signup", lambda: visitor.post("/accounts/signup/",
                                        {"identity": "bob@example.org", "tz": "Europe/Riga"}))
    link = mailed(r"/accounts/check_token/[\w-]+/[\w-]+/")
    step("login link (mail scanner GET)", lambda: Client().get(link))
    step("login link", lambda: visitor.post(link))
    step("new user's checks", lambda: visitor.get("/", follow=True))
    step("logout", lambda: visitor.post("/accounts/logout/"))
    step("magic link request", lambda: visitor.post(
        "/accounts/login/", {"identity": "bob@example.org"}))
    step("login link sent", lambda: visitor.get("/accounts/login_link_sent/"))
    step("bad link", lambda: visitor.post("/accounts/check_token/bob/nope/"))

    # --- a returning user ------------------------------------------------------------------
    alice = Client()
    code = state["project"]
    base = "/projects/{}/".format(code)
    step("login form", lambda: alice.get("/accounts/login/"))
    step("bad password", lambda: alice.post(
        "/accounts/login/", {"action": "login", "email": "alice@example.org", "password": "x"}))
    step("login", lambda: alice.post(
        "/accounts/login/",
        {"action": "login", "email": "alice@example.org", "password": "s3cret-pass"}))
    step("checks", lambda: alice.get(base + "checks/"))
    step("add check", lambda: alice.post(base + "checks/add/"))
    step("add check 2", lambda: alice.post(base + "checks/add/"))
    from hc.api.models import Check

    first, second = [str(c.code) for c in Check.objects.filter(project__code=code)
                     .order_by("created")]
    check = "/checks/{}/".format(first)
    step("details", lambda: alice.get(check + "details/"))
    step("rename", lambda: alice.post(check + "name/", {
        "name": "Nightly backup", "tags": "prod  db", "desc": "Runs at 3"}))
    step("timeout simple", lambda: alice.post(check + "timeout/", {
        "kind": "simple", "timeout": 3600, "grace": 60}))
    step("cron preview", lambda: alice.post("/checks/cron_preview/", {
        "schedule": "0 3 * * *", "tz": "Europe/Riga"}))
    step("cron preview bad", lambda: alice.post("/checks/cron_preview/", {
        "schedule": "* * * * * *", "tz": "UTC"}))
    step("timeout cron", lambda: alice.post("/checks/{}/timeout/".format(second), {
        "kind": "cron", "schedule": "5 * * * *", "tz": "UTC", "grace": 60}))
    step("filtering rules", lambda: alice.post(check + "filtering_rules/", {
        "subject": "SUCCESS", "subject_fail": "ERROR", "methods": "POST",
        "manual_resume": "1", "filter_by_subject": "yes"}))

    # --- pings, as cron jobs send them ----------------------------------------------------
    ping = Client()
    step("ping", lambda: ping.get("/ping/{}".format(first)))
    step("ping start", lambda: ping.get("/ping/{}/start".format(first)))
    step("ping POST body", lambda: ping.post("/ping/{}".format(first), "backup ok SUCCESS",
                                             content_type="text/plain"))
    step("ping exit 0", lambda: ping.get("/ping/{}/0".format(first)))
    step("ping HEAD", lambda: ping.head("/ping/{}/".format(second)))
    step("ping unknown", lambda: ping.get("/ping/00000000-0000-0000-0000-000000000000"))
    step("log", lambda: alice.get(check + "log/"))
    step("ping details", lambda: alice.get(check + "last_ping/"))
    step("ping n", lambda: alice.get(check + "pings/1/"))
    step("status single", lambda: alice.get(check + "status/"))
    step("status", lambda: alice.get(base + "checks/status/"))
    step("pause", lambda: alice.post(check + "pause/"))
    step("resume", lambda: alice.post(check + "resume/"))

    # --- integrations ----------------------------------------------------------------------
    step("integrations", lambda: alice.get(base + "integrations/"))
    for kind in ("email", "webhook", "shell", "slack", "pd", "pdc", "pushover", "pushbullet",
                 "discord", "sms", "call", "whatsapp", "signal", "trello",
                 "matrix", "mattermost", "msteams", "opsgenie", "pagertree", "victorops",
                 "zulip", "spike", "linenotify", "prometheus", "apprise"):
        step("add_{} form".format(kind), lambda: alice.get(base + "add_{}/".format(kind)))
    step("telegram help", lambda: alice.get("/integrations/telegram/"))
    step("add email", lambda: alice.post(base + "add_email/", {
        "value": "ops@example.org", "down": "true", "up": "true"}))
    step("add email bad", lambda: alice.post(base + "add_email/", {
        "value": "not an email", "down": "true", "up": "true"}))
    step("verify email", lambda: alice.get(mailed(r"/integrations/[\w-]+/verify/[\w-]+/")))
    step("add webhook", lambda: alice.post(base + "add_webhook/", {
        "name": "Call home", "method_down": "POST", "url_down": "http://hooks.example.org/down",
        "body_down": '{"check": "$NAME"}', "headers_down": "X-Token: $CODE",
        "method_up": "GET", "url_up": "http://hooks.example.org/up"}))
    step("add slack", lambda: alice.post(base + "add_slack/", {
        "value": "http://hooks.example.org/slack"}))
    step("add mattermost", lambda: alice.post(base + "add_mattermost/", {
        "value": "http://hooks.example.org/mm"}))
    step("add prometheus page", lambda: alice.get(base + "add_prometheus/"))
    step("add sms", lambda: alice.post(base + "add_sms/", {
        "label": "Ops phone", "phone": "+15551234567", "down": "true", "up": "true"}))
    step("telegram bot webhook", lambda: Client().post(
        "/integrations/telegram/bot/", json.dumps({"message": {
            "chat": {"id": 123, "type": "private", "title": "x"}, "text": "/start"}}),
        content_type="application/json"))
    from hc.api.models import Channel

    for channel in Channel.objects.filter(project__code=code):
        url = "/integrations/{}/".format(channel.code)
        step("channel checks " + channel.kind, lambda: alice.get(url + "checks/"))
        step("test notification " + channel.kind, lambda: alice.post(url + "test/"))
    step("channel name", lambda: alice.post(
        "/integrations/{}/name/".format(
            Channel.objects.filter(project__code=code, kind="email").first().code),
        {"name": "Ops inbox"}))

    # --- badges and the REST API -----------------------------------------------------------
    badges = step("badges page", lambda: alice.get(base + "badges/"))
    if badges is not None:
        for url in sorted(set(re.findall(r"/badge/[^\"'<\s]+", badges.content.decode())))[:6]:
            step("badge " + url.rsplit(".", 1)[-1], lambda: Client().get(url))
    api = Client(HTTP_X_API_KEY="A" * 32)
    readonly = Client(HTTP_X_API_KEY="R" * 32)
    step("api list", lambda: api.get("/api/v1/checks/"))
    step("api list readonly", lambda: readonly.get("/api/v1/checks/?tag=prod"))
    created = step("api create", lambda: api.post("/api/v1/checks/", json.dumps({
        "name": "From API", "tags": "api", "timeout": 3600, "grace": 60,
        "channels": "*", "unique": ["name"]}), content_type="application/json"))
    step("api create cron", lambda: api.post("/api/v1/checks/", json.dumps({
        "name": "Cron API", "schedule": "*/5 * * * *", "tz": "Europe/Riga"}),
        content_type="application/json"))
    step("api bad key", lambda: Client(HTTP_X_API_KEY="x" * 32).get("/api/v1/checks/"))
    step("api bad json", lambda: api.post("/api/v1/checks/", "{nope",
                                          content_type="application/json"))
    if created is not None and created.status_code in (200, 201):
        single = "/api/v1/checks/{}".format(created.json()["ping_url"].rsplit("/", 1)[-1])
        step("api single", lambda: api.get(single))
        step("api update", lambda: api.post(single, json.dumps({"name": "Renamed"}),
                                            content_type="application/json"))
        step("api pause", lambda: api.post(single + "/pause", "",
                                           content_type="application/json"))
        step("api pings", lambda: api.get(single + "/pings/"))
        step("api flips", lambda: api.get(single + "/flips/?seconds=3600"))
        step("api delete", lambda: api.delete(single))
    step("api channels", lambda: api.get("/api/v1/channels/"))
    step("api status", lambda: api.get("/api/v1/status/"))
    step("prometheus metrics", lambda: Client().get(
        base + "checks/metrics/{}".format("R" * 32)))

    # --- pings by e-mail: the smtpd daemon on loopback (README "Receiving Emails") --------
    import smtplib
    import socket
    import threading
    import time

    threading.Thread(target=call_command, args=("smtpd",),
                     kwargs={"host": "127.0.0.1", "port": 2525}, daemon=True).start()
    for _ in range(100):
        try:
            socket.create_connection(("127.0.0.1", 2525), timeout=1).close()
            break
        except OSError:
            time.sleep(0.1)
    mails = [
        (first, "Subject: Backup SUCCESS\r\n\r\nall good\r\n"),
        (first, "Subject: =?utf-8?b?QmFja3VwIEVSUk9S?=\r\n\r\nencoded subject, fails\r\n"),
        (first, "Subject: unrelated\r\nContent-Type: multipart/mixed; boundary=x\r\n\r\n"
                "--x\r\nContent-Type: text/plain\r\n\r\nbody\r\n--x--\r\n"),
        (second, "Subject: plain\r\n\r\nno filters on this check\r\n"),
        ("not-a-uuid", "Subject: x\r\n\r\nx\r\n"),
    ]
    for to, message in mails:
        def send(to=to, message=message):
            with smtplib.SMTP("127.0.0.1", 2525, timeout=10) as smtp:
                smtp.sendmail("cron@example.org", [to + "@hc.example.org"], message)
            return type("Sent", (), {"status_code": 250})
        step("email ping " + to[:8], send)

    # --- the daemons: a failure and a missed deadline go out as alerts; then reports -------
    step("ping fail", lambda: ping.get("/ping/{}/fail".format(first)))
    Check.objects.filter(code=second).update(
        status="up", last_ping=timezone.now() - timezone.timedelta(days=2),
        alert_after=timezone.now() - timezone.timedelta(days=1))
    command("sendalerts", loop=False)
    command("sendreports")  # one pass; uwsgi.ini runs it with --loop
    step("notifications", lambda: alice.get(check + "log/"))
    # README "Database Cleanup": the maintenance commands operators schedule
    for name in ("prunepings", "prunenotifications", "pruneflips",
                 "prunetokenbucket", "pruneusers"):
        command(name)

    # --- account and project settings -----------------------------------------------------
    step("profile", lambda: alice.get("/accounts/profile/"))
    step("notifications settings", lambda: alice.post("/accounts/profile/notifications/", {
        "reports": "weekly", "nag_period": "3600", "tz": "Europe/Riga"}))
    step("project settings", lambda: alice.get(base + "settings/"))
    step("project rename", lambda: alice.post(base + "settings/", {
        "set_project_name": "1", "name": "Ops"}))
    step("invite member", lambda: alice.post(base + "settings/", {
        "invite_team_member": "1", "email": "carol@example.org", "rw": "true"}))
    step("transfer", lambda: alice.post(check + "transfer/", {"project": code}))
    step("copy check", lambda: alice.post(check + "copy/"))
    step("remove check", lambda: alice.post("/checks/{}/remove/".format(second)))
    step("add project", lambda: alice.post("/projects/add/", {"name": "Second"}))

    # --- the admin -------------------------------------------------------------------------
    admin = Client()
    step("admin login", lambda: admin.post("/accounts/login/", {
        "action": "login", "email": "admin@example.org", "password": "s3cret-pass"}))
    for page in ("", "auth/user/", "api/check/", "api/channel/", "api/ping/",
                 "api/notification/", "accounts/profile/", "accounts/project/"):
        step("admin " + (page or "index"), lambda: admin.get("/admin/" + page))
    step("logout", lambda: alice.post("/accounts/logout/"))

    # --- the production server (docker/uwsgi.ini: uWSGI) takes a few real requests ---------
    from bench_server import serve

    os.environ["UWSGI_STATIC_MAP"] = "/static=" + str(scratch / "static")  # uwsgi.ini static-map
    steps += serve(project, scratch, ["/", "/accounts/login/", "/docs/", "/static/css/base.css",
                                      "/ping/{}".format(first), "/api/v1/status/",
                                      "/no/such/page/"])
    # step names carry the checks' role, not their codes (uuid4, drawn anew each run), so runs compare
    for s in steps:
        s["step"] = s["step"].replace(first, "<first check>").replace(second, "<second check>")
        s["step"] = s["step"].replace("email ping " + first[:8], "email ping <first check>")
        s["step"] = s["step"].replace("email ping " + second[:8], "email ping <second check>")
    return steps
