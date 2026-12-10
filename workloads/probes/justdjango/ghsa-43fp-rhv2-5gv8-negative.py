"""negative-request for GHSA-43fp-rhv2-5gv8: a logged-in shopper checks out and pays (the real https Stripe call, which fails at connect: the run has no network); the probe records which CA bundle requests is told to verify with, and whether certifi's bundle holds the certificate.
"""

from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(project, settings, scratch, state):
    from django.contrib.auth import get_user_model
    from django.test import Client

    client = Client()
    steps = []

    def step(name, call):
        try:
            steps.append({"step": name, "status": call().status_code})
        except Exception as exc:  # the project's own errors are recorded, not raised
            steps.append({"step": name, "status": "error: " + type(exc).__name__})
    import certifi
    import requests.adapters

    used = []
    original = requests.adapters.HTTPAdapter.cert_verify

    def cert_verify(self, conn, url, verify, cert):
        used.append(verify)
        return original(self, conn, url, verify, cert)

    requests.adapters.HTTPAdapter.cert_verify = cert_verify
    client.force_login(get_user_model().objects.get(username="admin"))
    step("add to cart", lambda: client.get("/add-to-cart/red-shirt/"))
    step("checkout", lambda: client.post("/checkout/", {
        "shipping_address": "1 Road", "shipping_address2": "", "shipping_country": "KE",
        "shipping_zip": "00100", "same_billing_address": "on", "set_default_shipping": "on",
        "payment_option": "S"}))
    step("payment", lambda: client.post("/payment/stripe/", {"stripeToken": "tok_visa"}))
    bundle = certifi.where()
    steps.append({"step": "verify bundles used", "status": "ok",
                  "verify": [str(v) for v in used], "certifi_where": bundle,
                  "certifi_used": any(str(v) == bundle or v is True for v in used)})
    with open(bundle) as f:
        text = f.read()
    steps.append({"step": "certifi bundle contents", "status": "ok",
                  "has": {name: name in text for name in (
                      "GLOBALTRUST", "TrustCor", "emSign ECC Root CA - G3", "E-Tugra")}})
    return steps
