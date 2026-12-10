"""negative-request for GHSA-248v-346w-9cwc: a user adds an https webhook and sends its test notification (the connection fails: no network). The probe records the CA bundle requests hands urllib3 for it, and whether certifi's bundle holds the advisory's certificate.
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
    import certifi
    import requests.adapters

    used = []
    original = requests.adapters.HTTPAdapter.cert_verify

    def cert_verify(self, conn, url, verify, cert):
        used.append((url, verify, getattr(conn, "ca_certs", None)))
        result = original(self, conn, url, verify, cert)
        used.append((url, verify, getattr(conn, "ca_certs", None)))
        return result

    requests.adapters.HTTPAdapter.cert_verify = cert_verify
    webhook("https://hooks.example.org/down")
    bundle = certifi.where()
    steps.append({"step": "verify bundles used", "status": "ok", "certifi_where": bundle,
                  "ca_certs": sorted({str(u[2]) for u in used}),
                  "certifi_used": any(u[2] == bundle for u in used)})
    with open(bundle) as f:
        text = f.read()
    steps.append({"step": "certifi bundle contents", "status": "ok",
                  "has": {name: name in text for name in (
                      "GLOBALTRUST", "TrustCor", "emSign ECC Root CA - G3", "E-Tugra")}})
    return steps
