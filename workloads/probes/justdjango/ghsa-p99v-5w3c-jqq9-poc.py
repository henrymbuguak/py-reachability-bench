"""poc-request for GHSA-p99v-5w3c-jqq9: a refund request whose e-mail domain is an IP literal.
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
    step("refund ip-literal email", lambda: client.post("/request-refund/", {"ref_code": "abc", "message": "Too small", "email": "ann@[127.0.0.1]"}))
    return steps
