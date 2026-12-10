"""poc-request for GHSA-xw6w-gcfp-cf8m: the admin opens the API token list and deletes a token.
"""

from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(project, settings, scratch, state):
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

    admin = Client()
    admin.force_login(User.objects.get(username="admin"))
    from rest_framework.authtoken.models import Token

    token = Token.objects.get_or_create(user=User.objects.get(username="admin"))[0]
    step("admin tokens", lambda: admin.get("/admin/authtoken/tokenproxy/"))
    url = "/admin/authtoken/tokenproxy/{}/delete/".format(token.user_id)
    step("admin token delete form", lambda: admin.get(url))
    step("admin token delete", lambda: admin.post(url, {"post": "yes"}))
    return steps
