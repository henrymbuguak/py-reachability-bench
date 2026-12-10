"""negative-request for GHSA-w24h-v9qh-8gxj: the pages that run queries, and the debug toolbar's EXPLAIN view (which runs raw SQL, not QuerySet.explain).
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
    client.force_login(get_user_model().objects.get(username="admin"))
    step("add to cart", lambda: client.get("/add-to-cart/red-shirt/"))
    step("order summary", lambda: client.get("/order-summary/"))
    step("admin items", lambda: client.get("/admin/core/item/"))
    step("debug toolbar sql explain", lambda: _toolbar(client, "/__debug__/sql_explain/"))
    return steps


def _toolbar(client, url):
    import hashlib
    import hmac

    from django.conf import settings as conf

    sql, params = 'SELECT "core_item"."title" FROM "core_item"', "[]"
    mac = hmac.new(conf.SECRET_KEY.encode(), (sql + params).encode(), hashlib.sha1)
    return client.post(url, {"sql": sql, "raw_sql": sql, "params": params, "alias": "default",
                             "duration": "1.0", "hash": mac.hexdigest()})
