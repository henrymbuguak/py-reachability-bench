"""poc-request for GHSA-g4mx-q9vg-27p4: a logged-in shopper checks out and pays; PaymentView calls Stripe through stripe's RequestsClient. Stripe's API is a loopback stand-in (stripe.api_base points at it), since the run has no network.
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
    import json
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    import stripe

    class StandIn(BaseHTTPRequestHandler):
        def do_POST(self):
            self.rfile.read(int(self.headers.get("Content-Length") or 0))
            body = json.dumps({"id": "cus_probe", "object": "customer", "paid": True}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        do_GET = do_POST

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), StandIn)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    stripe.api_base = "http://127.0.0.1:%d" % server.server_address[1]
    client.force_login(get_user_model().objects.get(username="admin"))
    step("add to cart", lambda: client.get("/add-to-cart/red-shirt/"))
    step("checkout", lambda: client.post("/checkout/", {
        "shipping_address": "1 Road", "shipping_address2": "", "shipping_country": "KE",
        "shipping_zip": "00100", "same_billing_address": "on", "set_default_shipping": "on",
        "payment_option": "S"}))
    step("payment", lambda: client.post("/payment/stripe/", {"stripeToken": "tok_visa"}))
    return steps
