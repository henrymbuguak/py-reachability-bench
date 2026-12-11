"""poc-request for GHSA-j225-cvw7-qrx7: the operator saves an RSA public key as their user key (the first key, so NetBox activates it with a new master key), then asks the API for a session key with the private key (POST /api/secrets/get-session-key/).
"""

from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(project, settings, scratch, state):
    import json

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

    # the workload's API token (setup) and a logged-in operator in the web UI
    api = Client(HTTP_AUTHORIZATION="Token 0123456789abcdef0123456789abcdef01234567", HTTP_ACCEPT="application/json")
    ui = Client()
    ui.force_login(User.objects.get(username="admin"))

    def create(endpoint, data):
        response = step("api create " + endpoint, lambda: api.post(
            "/api/{}/".format(endpoint), json.dumps(data), content_type="application/json"))
        return response.json()["id"] if response is not None and response.status_code == 201 else None

    from Crypto.PublicKey import RSA

    key = RSA.generate(2048)
    public = key.publickey().export_key().decode()
    private = key.export_key().decode()
    step("user key form", lambda: ui.get("/user/user-key/edit/"))
    step("user key save", lambda: ui.post("/user/user-key/edit/", {"public_key": public}))
    step("session key", lambda: Client(HTTP_AUTHORIZATION="Token 0123456789abcdef0123456789abcdef01234567",
                                       HTTP_ACCEPT="application/json").post(
        "/api/secrets/get-session-key/", {"private_key": private}))
    return steps
