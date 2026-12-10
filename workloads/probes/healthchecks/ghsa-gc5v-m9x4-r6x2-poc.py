"""poc-request for GHSA-gc5v-m9x4-r6x2: a user adds an https webhook and sends its test notification; requests resolves the CA bundle path (extract_zipped_paths) in cert_verify, which it calls for https only. The connection then fails: no network.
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
    def webhook(url):
        step("add webhook", lambda: alice.post(base + "add_webhook/", {
            "name": "Probe", "method_down": "POST", "url_down": url,
            "body_down": '{"check": "$NAME"}', "headers_down": "X-Token: $CODE",
            "method_up": "POST", "url_up": url}))
        from hc.api.models import Channel

        channel = Channel.objects.filter(project__code=state["project"], kind="webhook").last()
        step("test notification", lambda: alice.post(
            "/integrations/{}/test/".format(channel.code)))
    webhook("https://hooks.example.org/down")
    return steps
