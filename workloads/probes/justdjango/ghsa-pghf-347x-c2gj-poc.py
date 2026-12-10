"""poc-request for GHSA-pghf-347x-c2gj: the debug toolbar SQL panel's select form, posted as the panel posts it (hash = HMAC(SECRET_KEY, sql + params)).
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
    step("debug toolbar sql select", lambda: _toolbar(client, "/__debug__/sql_select/"))
    return steps


def _toolbar(client, url):
    import hashlib
    import hmac

    from django.conf import settings as conf

    sql, params = 'SELECT "core_item"."title" FROM "core_item"', "[]"
    mac = hmac.new(conf.SECRET_KEY.encode(), (sql + params).encode(), hashlib.sha1)
    return client.post(url, {"sql": sql, "raw_sql": sql, "params": params, "alias": "default",
                             "duration": "1.0", "hash": mac.hexdigest()})
