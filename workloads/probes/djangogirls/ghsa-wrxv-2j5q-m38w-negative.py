"""negative-request for GHSA-wrxv-2j5q-m38w: the public pages, an application, the organizer's views and the admin. lxml is imported only by pyquery (the fetch_stories command) and patreonmanager's download helper; neither runs on a request.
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
    from applications.models import Question

    def apply(client, email, newsletter):
        answers = {"newsletter_optin": "yes" if newsletter else "no",
                   "g-recaptcha-response": "PASSED"}
        for q in Question.objects.filter(form__event__page_url=city):
            name = "question_{}".format(q.pk)
            if q.question_type == "email":
                answers[name] = email
            elif q.question_type == "choices":
                choices = q.choices.split(";")
                answers[name] = choices if q.is_multiple_choice else choices[0]
            else:
                answers[name] = "Probe applicant"
        return client.post("/{}/apply/".format(city), answers)
    for path in ("/", "/events/", "/events/map/", "/events/calendar.ics", "/story/",
                 "/{}/".format(city), "/organize/", "/newsletter/"):
        step("GET " + path, lambda: Client().get(path))
    for page in ("", "core/event/", "core/user/", "applications/application/",
                 "organize/eventapplication/", "story/story/", "sponsor/sponsor/"):
        step("admin " + (page or "index"), lambda: org.get("/admin/" + page))
    step("applications", lambda: org.get("/{}/applications/".format(city)))
    step("apply", lambda: apply(Client(), "lxml@example.org", False))
    return steps
