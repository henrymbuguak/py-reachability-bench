"""poc-request for GHSA-jrh2-hc4r-7jwx: the Dockerfile's build step: manage.py collectstatic into an empty STATIC_ROOT (--clear), as a fresh image build does; every static file is stored through the storage backend.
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

    alice = Client()
    alice.force_login(User.objects.get(username="alice"))
    base = "/projects/{}/".format(state["project"])
    from django.core.management import call_command

    call_command("collectstatic", interactive=False, clear=True, verbosity=0)
    steps.append({"step": "manage.py collectstatic --clear", "status": "ok"})
    return steps
