"""Workload for henrymbuguak/Shopping-Cart-Using-Django-2.0-and-Python-3.6.

What a visitor and a shop admin actually do: browse, add to cart, check out, log in to the
admin, and upload a product image in each format a browser or attacker could send. Test images
are made in a separate process, so making them does not count as the app running code.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from bench_images import FORMATS, make_images  # observe.py puts this folder on sys.path


def startup(project, settings, scratch):
    """The app's start-up: settings on a throwaway database, django.setup(), migrate."""
    (scratch / "eval_settings.py").write_text(
        "from {} import *  # noqa\n"
        "DATABASES = {{'default': {{'ENGINE': 'django.db.backends.sqlite3', "
        "'NAME': {!r}}}}}\n"
        "MEDIA_ROOT = {!r}\n"
        "ALLOWED_HOSTS = ['testserver']\n".format(
            settings, str(scratch / "db.sqlite3"), str(scratch / "media")
        ),
        encoding="utf-8",
    )
    sys.path.insert(0, str(scratch))
    os.environ["DJANGO_SETTINGS_MODULE"] = "eval_settings"
    import django  # noqa: PLC0415

    django.setup()
    from django.core.management import call_command  # noqa: PLC0415
    from django.db.backends.signals import connection_created  # noqa: PLC0415

    # Django 2.0 predates SQLite 3.26's ALTER TABLE change (fixed in Django 2.0.10); restore
    # the old behaviour so its migrations run on a current SQLite.
    connection_created.connect(
        lambda connection, **_: connection.cursor().execute("PRAGMA legacy_alter_table = ON"),
        weak=False,
    )

    call_command("migrate", run_syncdb=True, verbosity=0)  # the repo ships no migrations


def setup(project, settings, scratch):
    """Before observation, after start-up: an admin user, one product, test images."""
    images = make_images(scratch)
    from django.contrib.auth import get_user_model  # noqa: PLC0415
    from shop.models import Category, Product  # noqa: PLC0415

    get_user_model().objects.create_superuser("admin", "admin@example.com", "s3cret-pass")
    category = Category.objects.create(name="Shoes", slug="shoes")
    Product.objects.create(
        category=category, name="Red shoe", slug="red-shoe", price="49.90", stock=5
    )
    return {"images": images, "category": category.id}


def run(project, settings, scratch, state):
    from django.test import Client  # noqa: PLC0415
    from django.test.utils import setup_test_environment  # noqa: PLC0415
    from django.urls import reverse  # noqa: PLC0415

    setup_test_environment()
    client = Client()
    steps = []

    def step(name, response):
        steps.append({"step": name, "status": response.status_code})

    step("home", client.get("/"))
    step("category", client.get("/shoes/"))
    step("product", client.get("/1/red-shoe/"))
    # the project mounts the cart at 'cart' without a slash, so ask its URLconf for the paths
    step("cart add", client.post(reverse("cart:cart_add", args=[1]), {"quantity": "2"}))
    step("cart", client.get(reverse("cart:cart_detail")))
    step("checkout form", client.get("/orders/create/"))
    step("no trailing slash", client.get("/orders/create"))
    step("not found", client.get("/no/such/page/"))
    step(
        "checkout",
        client.post(
            "/orders/create/",
            {"first_name": "Ann", "last_name": "Lee", "email": "ann@example.com",
             "address": "1 Road", "postal_code": "00100", "city": "Nairobi"},
        ),
    )
    step("cart add again", client.post(reverse("cart:cart_add", args=[1]), {"quantity": "1"}))
    step("cart remove", client.get(reverse("cart:cart_remove", args=[1])))
    step("admin redirect", client.get("/admin"))
    step("admin login form", client.get("/admin/login/"))
    step("admin bad login", client.post("/admin/login/", {"username": "admin", "password": "x"}))
    step(
        "admin login",
        client.post(
            "/admin/login/", {"username": "admin", "password": "s3cret-pass", "next": "/admin/"}
        ),
    )
    step("admin products", client.get("/admin/shop/product/"))
    step("admin add form", client.get("/admin/shop/product/add/"))
    for fmt in FORMATS:
        path = Path(state["images"]) / ("upload." + fmt)
        with path.open("rb") as image:
            response = client.post(
                "/admin/shop/product/add/",
                {"category": state["category"], "name": "Upload " + fmt, "slug": "up-" + fmt,
                 "description": "", "price": "1.00", "stock": "1", "available": "on",
                 "image": image},
            )
        step("admin upload " + fmt, response)
    step("admin logout", client.get("/admin/logout/"))
    return steps
