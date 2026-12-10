"""negative-request for GHSA-vcph-37mh-fqrh: the production server (uWSGI, as docker/uwsgi.ini runs it) takes a few requests; the probe then lists any mod_proxy_uwsgi module or Apache httpd in the image.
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
    import os

    from bench_server import serve

    os.environ["UWSGI_STATIC_MAP"] = "/static=" + str(scratch / "static")
    steps += serve(project, scratch, ["/", "/accounts/login/", "/api/v1/status/"])
    found = []
    for top in ("/usr", "/etc", "/opt"):
        for root, dirs, files in os.walk(top):
            found += [os.path.join(root, f) for f in files
                      if "mod_proxy_uwsgi" in f or f in ("httpd", "apache2", "apxs")]
    steps.append({"step": "mod_proxy_uwsgi or Apache in the image", "status": "ok",
                  "found": found})
    return steps
