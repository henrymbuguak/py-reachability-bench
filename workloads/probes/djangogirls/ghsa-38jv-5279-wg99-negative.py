"""negative-request for GHSA-38jv-5279-wg99: an applicant ticks the newsletter box on the event's application form; ApplicationForm.save looks the address up at Mailchimp (requests.get) and subscribes it (requests.post). The run has no network, so Mailchimp is a loopback TLS stand-in: socket.getaddrinfo maps us8.api.mailchimp.com to it (a hosts entry for that one name), and REQUESTS_CA_BUNDLE trusts its throwaway certificate (standin-cert.pem, beside this probe; the key is a test key). The lookup redirects once and answers 404 chunked with Content-Encoding 'deflate, gzip'; the subscribe answers 200.
"""

from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(project, settings, scratch, state):
    from django.test import Client as _Client
    from django.test.utils import setup_test_environment

    from core.models import User

    setup_test_environment()  # as the workload's run() does
    steps = []

    def Client():  # noqa: N802
        # behind PythonAnywhere's TLS proxy, as SECURE_PROXY_SSL_HEADER expects (the workload's)
        return _Client(HTTP_X_FORWARDED_PROTO="https")

    def step(name, call):
        try:
            response = call()
            steps.append({"step": name, "status": response.status_code})
            return response
        except Exception as exc:  # the app's own errors are recorded, not raised
            steps.append({"step": name, "status": "error: " + type(exc).__name__})
            return None

    org = Client()
    org.force_login(User.objects.get(email="organizer@example.org"))
    city = state["city"]
    from applications.models import Question

    def apply(client, email, newsletter):
        answers = {"newsletter_optin": "yes" if newsletter else "no",
                   "g-recaptcha-response": "PASSED"}
        for q in Question.objects.filter(form__event__page_url=city):
            name = "question_{}".format(q.pk)
            if q.question_type == "email":
                answers[name] = email
            elif q.question_type == "choices":
                choices = q.choices.split(";")
                answers[name] = choices if q.is_multiple_choice else choices[0]
            else:
                answers[name] = "Probe applicant"
        return client.post("/{}/apply/".format(city), answers)
    import gzip
    import json
    import os
    import socket
    import ssl
    import threading
    import zlib
    from http.server import BaseHTTPRequestHandler, HTTPServer

    class Mailchimp(BaseHTTPRequestHandler):
        """Stands in for us8.api.mailchimp.com: the member lookup redirects once, then answers
        404 (not subscribed) chunked and encoded twice; the subscribe POST answers 200."""
        protocol_version = "HTTP/1.1"

        def do_GET(self):
            if "/moved/" not in self.path:
                self.send_response(301)
                self.send_header("Location", self.path.replace("/members/", "/moved/members/"))
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            body = gzip.compress(zlib.compress(json.dumps({"status": 404}).encode()))
            self.send_response(404)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Encoding", "deflate, gzip")
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            for i in range(0, len(body), 16):
                part = body[i:i + 16]
                self.wfile.write("{:x}\r\n".format(len(part)).encode() + part + b"\r\n")
            self.wfile.write(b"0\r\n\r\n")

        def do_POST(self):
            self.rfile.read(int(self.headers.get("Content-Length") or 0))
            body = json.dumps({"status": "pending"}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Mailchimp)
    context = ssl.SSLContext(ssl.PROTOCOL_SSLv23)
    context.load_cert_chain(str(HERE / "standin-cert.pem"), str(HERE / "standin-key.pem"))
    server.socket = context.wrap_socket(server.socket, server_side=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    port = server.server_address[1]
    real = socket.getaddrinfo

    def getaddrinfo(host, service, *args, **kwargs):  # a hosts-file entry for the one name
        if host == "us8.api.mailchimp.com":
            return real("127.0.0.1", port, *args, **kwargs)
        return real(host, service, *args, **kwargs)

    socket.getaddrinfo = getaddrinfo
    os.environ["REQUESTS_CA_BUNDLE"] = str(HERE / "standin-cert.pem")
    step("apply with newsletter", lambda: apply(Client(), "probe@example.org", True))
    return steps
