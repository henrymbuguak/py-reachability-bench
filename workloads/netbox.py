"""Workload for netbox-community/netbox at 8d0a3c8e (NetBox 2.11, Django 3.2, Python 3.6).

Shaped like the documented installation (docs/installation): PostgreSQL and Redis (services in
projects.yaml), `manage.py migrate`, gunicorn on netbox.wsgi, and the django-rq worker that
runs webhooks. An operator models a small network through the REST API, then uses the web UI:
CSV bulk import, Jinja2 export templates, image attachments in every format, journal entries,
config contexts and search. Then the workload visits every argument-free page of NetBox's own
apps, the pages of every object it made, and every REST endpoint the API root lists, and runs
the worker once, so the webhooks it queued fire (and fail offline).

The worker runs as rq's SimpleWorker, in this process, so its calls are observed; production
forks a work horse per job, which runs the same code.
"""

import json
import os
import sys
from pathlib import Path

from bench_images import FORMATS, make_images  # observe.py puts this folder on sys.path

APPS = ("circuits", "dcim", "extras", "ipam", "tenancy", "users", "virtualization")


def startup(project, settings, scratch):
    (scratch / "eval_settings.py").write_text(
        "from {} import *  # noqa\n"
        "MEDIA_ROOT = {!r}\n"
        "ALLOWED_HOSTS = ['testserver']\n"
        "EMAIL_BACKEND = 'django.core.mail.backends.locmem.EmailBackend'\n".format(
            settings, str(scratch / "media")),
        encoding="utf-8",
    )
    (scratch / "media" / "image-attachments").mkdir(parents=True)
    sys.path.insert(0, str(scratch))
    os.environ["DJANGO_SETTINGS_MODULE"] = "eval_settings"
    import django

    django.setup()
    from django.core.management import call_command

    call_command("migrate", verbosity=0)
    import netbox.wsgi  # noqa: F401 - gunicorn netbox.wsgi


def setup(project, settings, scratch):
    """Before observation, after start-up: test data."""
    images = make_images(scratch)
    from django.contrib.auth.models import User
    from users.models import Token

    admin = User.objects.create_superuser("admin", "admin@example.org", "s3cret-pass")
    Token.objects.create(user=admin, key="0123456789abcdef0123456789abcdef01234567",
                         write_enabled=True)
    return {"images": str(images)}


def run(project, settings, scratch, state):
    from django.test import Client
    from django.test.utils import setup_test_environment
    from django.urls import NoReverseMatch, get_resolver, reverse

    setup_test_environment()
    steps = []

    def step(name, call):
        try:
            response = call()
            steps.append({"step": name, "status": response.status_code})
            return response
        except Exception as exc:  # the app's own errors are data; carry on
            import traceback

            frames = traceback.extract_tb(exc.__traceback__)[-4:]
            steps.append({"step": name, "status": "error: " + type(exc).__name__,
                          "detail": str(exc)[:200],
                          "where": ["{}:{} {}".format(f.filename, f.lineno, f.name)
                                    for f in frames]})
            return None

    api = Client(HTTP_AUTHORIZATION="Token 0123456789abcdef0123456789abcdef01234567",
                 HTTP_ACCEPT="application/json")
    made = {}

    def create(endpoint, data, key=None):
        response = step("api create " + endpoint, lambda: api.post(
            "/api/{}/".format(endpoint), json.dumps(data), content_type="application/json"))
        if response is not None and response.status_code == 201:
            made[key or endpoint] = response.json()["id"]
        return made.get(key or endpoint)

    # --- a small network, through the REST API --------------------------------------------
    create("tenancy/tenant-groups", {"name": "Customers", "slug": "customers"})
    create("tenancy/tenants", {"name": "Acme", "slug": "acme",
                               "group": made.get("tenancy/tenant-groups")})
    create("extras/tags", {"name": "Core", "slug": "core", "color": "ff0000"})
    create("dcim/regions", {"name": "Africa", "slug": "africa"})
    create("dcim/site-groups", {"name": "Edge", "slug": "edge"})
    site = create("dcim/sites", {"name": "NBO1", "slug": "nbo1", "status": "active",
                                 "region": made.get("dcim/regions"),
                                 "tenant": made.get("tenancy/tenants"),
                                 "tags": [{"name": "Core"}], "time_zone": "Africa/Nairobi",
                                 "physical_address": "1 Road, Nairobi"})
    create("dcim/locations", {"name": "Hall A", "slug": "hall-a", "site": site})
    create("dcim/rack-roles", {"name": "Network", "slug": "network", "color": "00ff00"})
    rack = create("dcim/racks", {"name": "R1", "site": site, "status": "active",
                                 "role": made.get("dcim/rack-roles"), "u_height": 42})
    create("dcim/manufacturers", {"name": "Juniper", "slug": "juniper"})
    dtype = create("dcim/device-types", {"manufacturer": made.get("dcim/manufacturers"),
                                         "model": "MX204", "slug": "mx204", "u_height": 1})
    create("dcim/interface-templates", {"device_type": dtype, "name": "et-0/0/0",
                                        "type": "100gbase-x-qsfp28"})
    create("dcim/console-port-templates", {"device_type": dtype, "name": "con0"})
    create("dcim/power-port-templates", {"device_type": dtype, "name": "psu0"})
    create("dcim/device-roles", {"name": "Router", "slug": "router", "color": "0000ff"})
    create("dcim/platforms", {"name": "Junos", "slug": "junos",
                              "napalm_driver": "junos"})
    devices = [create("dcim/devices", {
        "name": "rtr{}".format(i), "device_type": dtype, "device_role": made.get(
            "dcim/device-roles"), "site": site, "rack": rack, "position": i * 2,
        "face": "front", "status": "active", "platform": made.get("dcim/platforms")},
        key="device{}".format(i)) for i in (1, 2)]
    ifaces = [create("dcim/interfaces", {"device": d, "name": "xe-0/0/1",
                                         "type": "10gbase-x-sfpp", "mtu": 9000},
                     key="iface{}".format(n)) for n, d in enumerate(devices)]
    create("dcim/cables", {"termination_a_type": "dcim.interface",
                           "termination_a_id": ifaces[0],
                           "termination_b_type": "dcim.interface",
                           "termination_b_id": ifaces[1], "status": "connected",
                           "label": "x1", "color": "aaaaaa"})
    create("dcim/power-panels", {"site": site, "name": "PP1"})
    create("dcim/power-feeds", {"power_panel": made.get("dcim/power-panels"), "name": "F1",
                                "rack": rack})
    create("dcim/virtual-chassis", {"name": "vc1", "master": devices[0]})
    create("ipam/rirs", {"name": "AFRINIC", "slug": "afrinic"})
    create("ipam/aggregates", {"prefix": "10.0.0.0/8", "rir": made.get("ipam/rirs")})
    create("ipam/roles", {"name": "Infra", "slug": "infra"})
    create("ipam/vrfs", {"name": "core", "rd": "65000:1"})
    create("ipam/route-targets", {"name": "65000:100"})
    create("ipam/prefixes", {"prefix": "10.1.0.0/24", "vrf": made.get("ipam/vrfs"),
                             "site": site, "status": "active", "is_pool": True})
    create("ipam/ip-addresses", {"address": "10.1.0.1/24", "vrf": made.get("ipam/vrfs"),
                                 "assigned_object_type": "dcim.interface",
                                 "assigned_object_id": ifaces[0], "dns_name": "rtr1.example"})
    create("ipam/ip-addresses", {"address": "2001:db8::1/64"}, key="ipv6")
    create("ipam/vlan-groups", {"name": "Site VLANs", "slug": "site-vlans"})
    create("ipam/vlans", {"vid": 100, "name": "mgmt", "group": made.get("ipam/vlan-groups")})
    create("ipam/vlans", {"vid": 200, "name": "users", "site": site}, key="vlan-site")
    create("ipam/services", {"device": devices[0], "name": "ssh", "protocol": "tcp",
                             "ports": [22]})
    create("circuits/providers", {"name": "Safaricom", "slug": "safaricom", "asn": 33771})
    create("circuits/circuit-types", {"name": "Transit", "slug": "transit"})
    create("circuits/circuits", {"cid": "C-1", "provider": made.get("circuits/providers"),
                                 "type": made.get("circuits/circuit-types"),
                                 "commit_rate": 10000})
    create("circuits/circuit-terminations", {"circuit": made.get("circuits/circuits"),
                                             "term_side": "A", "site": site,
                                             "port_speed": 10000})
    create("virtualization/cluster-types", {"name": "KVM", "slug": "kvm"})
    create("virtualization/clusters", {"name": "kvm1", "type": made.get(
        "virtualization/cluster-types"), "site": site})
    vm = create("virtualization/virtual-machines", {"name": "vm1", "cluster": made.get(
        "virtualization/clusters"), "vcpus": 2, "memory": 2048, "status": "active"})
    create("virtualization/interfaces", {"virtual_machine": vm, "name": "eth0"})
    create("extras/custom-fields", {"content_types": ["dcim.site"], "type": "text",
                                    "name": "owner", "label": "Owner"})
    create("extras/export-templates", {
        "content_type": "dcim.site", "name": "Sites YAML", "mime_type": "text/yaml",
        "file_extension": "yaml",
        "template_code": "{% for s in queryset %}- name: {{ s.name | upper }}\n"
                         "  tz: {{ s.time_zone }}\n{% endfor %}"})
    create("extras/config-contexts", {"name": "ntp", "weight": 1000,
                                      "data": {"ntp": ["10.0.0.1"]}, "sites": [site]})
    create("extras/webhooks", {"content_types": ["dcim.site", "dcim.device"],
                               "name": "CMDB", "type_create": True, "type_update": True,
                               "payload_url": "http://hooks.example.org/netbox",
                               "http_method": "POST",
                               "body_template": '{"site": "{{ data.name }}"}'})
    create("extras/journal-entries", {"assigned_object_type": "dcim.site",
                                      "assigned_object_id": site, "kind": "info",
                                      "comments": "Commissioned **today**"})
    step("api update site", lambda: api.patch(
        "/api/dcim/sites/{}/".format(site), json.dumps({"description": "Primary",
                                                       "custom_fields": {"owner": "ops"}}),
        content_type="application/json"))
    step("api bulk update", lambda: api.patch("/api/dcim/devices/", json.dumps(
        [{"id": d, "comments": "bulk"} for d in devices if d]),
        content_type="application/json"))
    step("api device config context", lambda: api.get(
        "/api/dcim/devices/{}/?exclude=config_context".format(devices[0])))
    step("api available ips", lambda: api.post(
        "/api/ipam/prefixes/{}/available-ips/".format(made.get("ipam/prefixes")),
        json.dumps({"description": "next"}), content_type="application/json"))
    step("api available prefixes", lambda: api.get(
        "/api/ipam/prefixes/{}/available-prefixes/".format(made.get("ipam/prefixes"))))
    step("api trace", lambda: api.get("/api/dcim/interfaces/{}/trace/".format(ifaces[0])))
    step("api rack elevation svg", lambda: api.get(
        "/api/dcim/racks/{}/elevation/?render=svg".format(rack), HTTP_ACCEPT="image/svg+xml"))
    step("api napalm (offline)", lambda: api.get(
        "/api/dcim/devices/{}/napalm/?method=get_facts".format(devices[0])))
    step("api bad token", lambda: Client(HTTP_AUTHORIZATION="Token nope").get("/api/dcim/"))

    # --- the web UI -----------------------------------------------------------------------
    ui = Client()
    step("login form", lambda: ui.get("/login/"))
    step("bad login", lambda: ui.post("/login/", {"username": "admin", "password": "x"}))
    step("login", lambda: ui.post("/login/", {"username": "admin", "password": "s3cret-pass"}))
    step("home", lambda: ui.get("/"))
    for q in ("nbo", "10.1.0", "rtr1", "C-1"):
        step("search " + q, lambda: ui.get("/search/?q=" + q))
    step("import sites form", lambda: ui.get("/dcim/sites/import/"))
    step("import sites", lambda: ui.post("/dcim/sites/import/", {"csv": (
        "name,slug,status,region,time_zone,description\n"
        "MBA1,mba1,planned,Africa,Africa/Nairobi,\"Coast, \"\"new\"\"\"\n"
        "KSM1,ksm1,active,,UTC,\n")}))
    step("import bad csv", lambda: ui.post("/dcim/sites/import/", {"csv": "name\n\"broken"}))
    step("import devices", lambda: ui.post("/dcim/devices/import/", {"csv": (
        "name,device_role,manufacturer,device_type,status,site\n"
        "sw1,Router,Juniper,MX204,active,NBO1\n")}))
    step("import ip addresses", lambda: ui.post("/ipam/ip-addresses/import/", {"csv": (
        "address,status,description\n10.1.0.10/24,active,imported\n")}))
    step("export sites csv", lambda: ui.get("/dcim/sites/?export=table"))
    step("export sites template", lambda: ui.get("/dcim/sites/?export=Sites YAML"))
    step("export devices csv", lambda: ui.get("/dcim/devices/?export"))
    step("bulk edit form", lambda: ui.post("/dcim/devices/edit/", {
        "pk": [d for d in devices if d], "_apply": "", "status": "planned"}))
    for fmt in FORMATS:
        path = Path(state["images"]) / ("upload." + fmt)
        with path.open("rb") as image:
            step("image attachment " + fmt, lambda: ui.post(
                "/dcim/sites/{}/images/add/".format(site), {"name": fmt, "image": image}))
    step("journal add", lambda: ui.post("/extras/journal-entries/add/", {
        "assigned_object_type": "dcim.site", "assigned_object_id": site, "kind": "warning",
        "comments": "UI entry", "return_url": "/"}))
    step("rack elevation", lambda: ui.get("/dcim/rack-elevations/?site_id={}".format(site)))
    step("cable trace", lambda: ui.get("/dcim/interfaces/{}/trace/".format(ifaces[0])))
    step("user profile", lambda: ui.get("/user/profile/"))
    step("user preferences", lambda: ui.post("/user/preferences/", {
        "pagination__per_page": "100", "_update": ""}))
    step("user api tokens", lambda: ui.get("/user/api-tokens/"))
    step("user password", lambda: ui.post("/user/password/", {
        "old_password": "s3cret-pass", "new_password1": "C0rrect-h0rse-b",
        "new_password2": "C0rrect-h0rse-b"}))

    # --- every argument-free page of NetBox's own apps ------------------------------------
    resolver = get_resolver()
    seen = set()
    for namespace in APPS:
        if namespace not in resolver.namespace_dict:
            continue
        sub = resolver.namespace_dict[namespace][1]
        for name in sorted(n for n in sub.reverse_dict if isinstance(n, str)):
            try:
                url = reverse("{}:{}".format(namespace, name))
            except NoReverseMatch:
                continue
            if url in seen or "logout" in url:
                continue
            seen.add(url)
            step("GET " + url, lambda: ui.get(url))

    # --- the pages of every object made ---------------------------------------------------
    from django.apps import apps

    for model in sorted(apps.get_models(), key=lambda m: m._meta.label):
        if model._meta.app_label not in APPS or not hasattr(model, "get_absolute_url"):
            continue
        obj = model.objects.order_by("pk").first()
        if obj is None:
            continue
        try:
            url = obj.get_absolute_url()
        except Exception:
            continue
        for suffix in ("", "edit/", "changelog/", "journal/", "delete/"):
            step("GET {} {}".format(model._meta.label, suffix or "detail"),
                 lambda: ui.get(url + suffix))

    # --- every REST endpoint the API root lists -------------------------------------------
    root = step("api root", lambda: api.get("/api/"))
    def links(body):
        return sorted(v for v in body.values() if isinstance(v, str)
                      and v.startswith("http://testserver/api/")) \
            if isinstance(body, dict) else []

    for app_url in links(root.json() if root is not None else {}):
        listing = step("api " + app_url, lambda: api.get(app_url))
        if listing is None or listing.status_code != 200 or \
                not isinstance(listing.json(), dict):
            continue
        for endpoint in links(listing.json()):
            page = step("api list " + endpoint, lambda: api.get(endpoint + "?limit=3"))
            step("api brief " + endpoint, lambda: api.get(endpoint + "?brief=1&q=a"))
            body = page.json() if page is not None and page.status_code == 200 else None
            results = body.get("results") if isinstance(body, dict) else None
            if results and isinstance(results[0], dict) and results[0].get("url"):
                step("api detail " + endpoint, lambda: api.get(results[0]["url"]))
    step("api status", lambda: api.get("/api/status/"))
    step("api schema", lambda: api.get("/api/swagger.json"))
    step("api docs", lambda: ui.get("/api/docs/"))

    # --- the worker: the queued webhooks fire -------------------------------------------
    from django.core.management import call_command

    try:
        from django.conf import settings as conf

        call_command("rqworker", *sorted(conf.RQ_QUEUES), burst=True,
                     worker_class="rq.SimpleWorker")
        steps.append({"step": "manage.py rqworker --burst", "status": "ok"})
    except Exception as exc:
        steps.append({"step": "manage.py rqworker --burst",
                      "status": "error: " + type(exc).__name__, "detail": str(exc)[:200]})
    step("background tasks", lambda: ui.get("/admin/background-tasks/"))
    step("admin", lambda: ui.get("/admin/"))
    step("logout", lambda: ui.get("/logout/"))

    # --- the production server (contrib/netbox.service: gunicorn) takes real requests -----
    from bench_server import serve

    steps += serve(project, scratch, ["/", "/login/", "/api/", "/api/status/", "/dcim/sites/",
                                      "/no/such/page/"])
    return steps
