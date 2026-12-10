"""negative-request for GHSA-jm77-qphf-c4w8: the WebAuthn (two-factor) views, the only code that uses cryptography (through fido2); with RP_ID unset they return before any (the probe enters sudo mode first, as a user does, so add_credential reaches its RP_ID check).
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
    visitor = Client()
    step("login", lambda: visitor.post("/accounts/login/", {"action": "login", "email": "alice@example.org", "password": "s3cret-pass"}))
    step("webauthn login", lambda: visitor.get("/accounts/login/two_factor/"))
    # add_credential is behind sudo mode: ask for the code, read it from the mail, enter it
    import re

    from django.core import mail

    step("sudo code request", lambda: alice.get("/accounts/two_factor/add/"))
    code = re.search(r"\b\d{6}\b", mail.outbox[-1].body).group(0) if mail.outbox else ""
    step("sudo code", lambda: alice.post("/accounts/two_factor/add/", {"sudo_code": code}))
    step("add credential form", lambda: alice.get("/accounts/two_factor/add/"))
    step("add credential", lambda: alice.post("/accounts/two_factor/add/", {"name": "key", "client_data_json": "e30=", "attestation_object": "oA=="}))
    step("profile", lambda: alice.get("/accounts/profile/"))
    return steps
