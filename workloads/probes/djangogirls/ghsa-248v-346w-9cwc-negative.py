"""negative-request for GHSA-248v-346w-9cwc: an applicant ticks the newsletter box (the real https Mailchimp request, which fails at connect: no network). The probe records the CA bundle requests hands urllib3 for it, and whether certifi's bundle holds the advisory's certificate.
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
    import certifi
    import requests.adapters

    used = []
    original = requests.adapters.HTTPAdapter.cert_verify

    def cert_verify(self, conn, url, verify, cert):
        result = original(self, conn, url, verify, cert)
        used.append(getattr(conn, "ca_certs", None))
        return result

    requests.adapters.HTTPAdapter.cert_verify = cert_verify
    step("apply with newsletter", lambda: apply(Client(), "probe@example.org", True))
    bundle = certifi.where()
    steps.append({"step": "verify bundles used", "status": "ok", "certifi_where": bundle,
                  "ca_certs": sorted({str(u) for u in used}),
                  "certifi_used": any(u == bundle for u in used)})
    with open(bundle) as f:
        text = f.read()
    steps.append({"step": "certifi bundle contents", "status": "ok",
                  "has": {name: name in text for name in (
                      "GLOBALTRUST", "TrustCor", "emSign ECC Root CA - G3", "E-Tugra")}})
    return steps
