"""poc-request for GHSA-6q48-6c7w-9gw2: an operator adds three webhooks for new sites (POST, SSL verification on, no CA file): one to a loopback receiver, one to a non-ASCII host name, one to https on the loopback port. Creating a site queues them, and the django-rq worker (as the workload: SimpleWorker, burst) sends them. The receiver redirects once, then answers chunked with Content-Encoding 'deflate, gzip'; the other two fail offline. The probe records the CA bundle requests hands urllib3 for the https webhook, and whether certifi's bundle holds the advisory's certificate.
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

    import certifi
    import requests.adapters

    used = []
    original = requests.adapters.HTTPAdapter.cert_verify

    def cert_verify(self, conn, url, verify, cert):
        result = original(self, conn, url, verify, cert)
        if url.startswith("https:"):
            used.append(getattr(conn, "ca_certs", None))
        return result

    requests.adapters.HTTPAdapter.cert_verify = cert_verify
    import gzip
    import threading
    import zlib
    from http.server import BaseHTTPRequestHandler, HTTPServer

    class Target(BaseHTTPRequestHandler):
        """The webhook's receiver: redirects once, then answers chunked and encoded twice."""
        protocol_version = "HTTP/1.1"

        def handle_one(self):
            self.rfile.read(int(self.headers.get("Content-Length") or 0))
            if not self.path.startswith("/moved/"):
                self.send_response(301)
                self.send_header("Location", "/moved" + self.path)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            body = gzip.compress(zlib.compress(b'{"ok": true}'))
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Encoding", "deflate, gzip")
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            for i in range(0, len(body), 16):
                part = body[i:i + 16]
                self.wfile.write("{:x}\r\n".format(len(part)).encode() + part + b"\r\n")
            self.wfile.write(b"0\r\n\r\n")

        do_GET = do_POST = handle_one

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Target)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_address[1]
    for name, url in (("plain", "http://127.0.0.1:{}/netbox".format(port)),
                      ("idn", "http://b\u00fccher.example/netbox"),
                      ("tls", "https://127.0.0.1:{}/netbox".format(port))):
        create("extras/webhooks", {"content_types": ["dcim.site"], "name": name,
                                   "type_create": True, "payload_url": url,
                                   "http_method": "POST", "ssl_verification": True})
    site = create("dcim/sites", {"name": "Probe", "slug": "probe", "status": "active"})
    from django.conf import settings as conf
    from django.core.management import call_command

    try:  # as the workload: the rq worker, in this process
        call_command("rqworker", *sorted(conf.RQ_QUEUES), burst=True, worker_class="rq.SimpleWorker")
        steps.append({"step": "manage.py rqworker --burst", "status": "ok"})
    except Exception as exc:
        steps.append({"step": "manage.py rqworker --burst", "status": "error: " + type(exc).__name__})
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
