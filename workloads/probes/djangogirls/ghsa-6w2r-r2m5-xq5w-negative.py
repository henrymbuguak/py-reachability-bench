"""negative-request for GHSA-6w2r-r2m5-xq5w: the public pages, the organizer's application list and the admin lists (FilteredRelation is never used).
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
    for path in ("/", "/events/", "/events/map/", "/events/calendar.ics", "/story/",
                 "/{}/".format(city), "/organize/", "/newsletter/"):
        step("GET " + path, lambda: Client().get(path))
    for page in ("", "core/event/", "core/user/", "applications/application/",
                 "organize/eventapplication/", "story/story/", "sponsor/sponsor/"):
        step("admin " + (page or "index"), lambda: org.get("/admin/" + page))
    step("applications", lambda: org.get("/{}/applications/".format(city)))
    return steps
