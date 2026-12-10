"""poc-request for GHSA-2xpw-w6gg-jr37: a user adds a webhook integration and sends its test notification; HttpTransport posts it with requests. The receiver is a loopback stand-in on 127.0.0.2, since the run has no network.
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
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    class StandIn(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers.get("Content-Length") or 0))
            self.send_response(200)
            self.send_header("Content-Length", "2")
            self.end_headers()
            self.wfile.write(b"ok")
        do_GET = do_POST

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.2", 0), StandIn)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    def webhook(url):
        step("add webhook", lambda: alice.post(base + "add_webhook/", {
            "name": "Probe", "method_down": "POST", "url_down": url,
            "body_down": '{"check": "$NAME"}', "headers_down": "X-Token: $CODE",
            "method_up": "POST", "url_up": url}))
        from hc.api.models import Channel

        channel = Channel.objects.filter(project__code=state["project"], kind="webhook").last()
        step("test notification", lambda: alice.post(
            "/integrations/{}/test/".format(channel.code)))
    webhook("http://127.0.0.2:%d/down" % server.server_address[1])
    return steps
