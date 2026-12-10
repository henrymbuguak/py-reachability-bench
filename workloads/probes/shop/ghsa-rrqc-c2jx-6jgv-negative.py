"""negative-request for GHSA-rrqc-c2jx-6jgv (PasswordResetForm.send_mail): asks for the password-reset pages a Django site usually routes; shop's URLconf routes none.
"""

from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(project, settings, scratch, state):
    from django.test import Client

    client = Client()
    steps = []
    steps.append({"step": 'password reset (admin)', "status": client.get("/admin/password_reset/").status_code})
    steps.append({"step": 'password reset post', "status": client.post("/password_reset/", {"email": "admin@example.com"}).status_code})
    steps.append({"step": 'accounts password reset', "status": client.post("/accounts/password_reset/", {"email": "admin@example.com"}).status_code})
    return steps
