"""Tests for workloads/bench_server.py's stop handling. Linux (it reads /proc), so run in Docker:

    docker run --rm -v "$PWD":/r:ro python:3.8-buster python /r/harness/test_bench_server.py

A fake server forks two workers. On SIGTERM it exits at once and abandons them (as uWSGI 2.0
does); on SIGUSR1 it stops them and waits, as a graceful stop does.
"""

import json
import os
import sys
import tempfile
import textwrap
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "workloads"))
import bench_server  # noqa: E402

FAKE = textwrap.dedent("""
    import os, signal, socket, sys, time
    s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("127.0.0.1", int(sys.argv[1]))); s.listen(5)
    open("server.pid", "w").write(str(os.getpid()))
    kids = []
    for _ in range(2):
        pid = os.fork()
        if pid == 0:
            signal.signal(signal.SIGTERM, lambda *a: os._exit(0))
            while True:
                time.sleep(0.1)
        kids.append(pid)
    def graceful(*a):
        for k in kids:
            os.kill(k, signal.SIGTERM)
        for k in kids:
            os.waitpid(k, 0)
        os._exit(0)
    signal.signal(signal.SIGUSR1, graceful)
    signal.signal(signal.SIGTERM, lambda *a: os._exit(0))  # abandons the workers
    hung = []
    REDIRECTS = {"/abs": "http://testserver/target?x=1", "/rel": "/target",
                 "/away": "https://example.com/", "/https": "https://testserver/https",
                 "/loop": "/loop"}
    while True:
        c, _ = s.accept()
        words = c.recv(1024).split(b" ")
        if len(words) < 2:  # the readiness check connects and closes without a request
            c.close()
            continue
        path = words[1].decode()
        if path == "/hang":  # accepted, never answered
            print("hanging on /hang", flush=True)
            hung.append(c)
            continue
        if path in REDIRECTS:
            head = "HTTP/1.0 302 Found\\r\\nLocation: {}\\r\\n".format(REDIRECTS[path])
        elif path.startswith("/target") or path == "/":
            head = "HTTP/1.0 200 OK\\r\\n"
        else:
            head = "HTTP/1.0 404 Not Found\\r\\n"
        c.sendall((head + "Content-Length: 0\\r\\n\\r\\n").encode()); c.close()
""")
STOP = [sys.executable, "-c",
        "import os, signal; os.kill(int(open('server.pid').read()), signal.SIGUSR1)"]


def serve(port, stop=None, paths=("/",), request_timeout=None):
    folder = Path(tempfile.mkdtemp())
    (folder / "fake.py").write_text(FAKE)
    spec = {"command": [sys.executable, "fake.py", str(port)], "port": port, "source": "test"}
    if stop:
        spec["stop"] = stop
    if request_timeout:
        spec["request_timeout"] = request_timeout
    os.environ["PRB_SERVER"] = json.dumps(spec)
    return bench_server.serve(folder, folder, list(paths))


def statuses(steps):
    return [(s["step"], s["status"]) for s in steps]


def test_abandoned_workers_are_reported_and_killed():
    steps = serve(18001)
    assert statuses(steps)[:2] == [("server " + sys.executable + " fake.py", "started"),
                                   ("via server GET /", 200)]
    assert steps[-1]["step"] == "server stop"
    assert steps[-1]["status"].startswith("error: 2 process(es) left running")


def test_stop_command_stops_gracefully():
    steps = serve(18002, stop=STOP)
    assert [s for s in steps if "stop" in s["step"]] == [], steps


def test_failing_stop_command_is_reported():
    steps = serve(18003, stop=[sys.executable, "-c", "raise SystemExit(3)"])
    assert ("server stop command", "error: exit 3") in statuses(steps)


def test_hanging_stop_command_is_reported_and_the_server_killed():
    steps = serve(18004, stop=[sys.executable, "-c", "import time; time.sleep(600)"])
    assert ("server stop command", "error: stop command timed out after 60 s") in statuses(steps)
    assert ("server stop", "error: killed after 60 s") in statuses(steps)


def test_redirects_are_recorded_and_followed_only_on_the_apps_host():
    steps = serve(18005, stop=STOP, paths=["/abs", "/rel", "/away", "/https", "/loop"])
    gets = [(s["step"], s["status"], s.get("location")) for s in steps
            if s["step"].startswith("via server")]
    assert gets == [
        ("via server GET /abs", 302, "http://testserver/target?x=1"),  # the app's own Host
        ("via server GET /target?x=1", 200, None),
        ("via server GET /rel", 302, "/target"),                       # relative
        ("via server GET /target", 200, None),
        ("via server GET /away", 302, "https://example.com/"),         # elsewhere: ends
        ("via server GET /https", 302, "https://testserver/https"),    # same path: ends
        ("via server GET /loop", 302, "/loop"),
    ]


def test_a_request_that_times_out_says_how_long_it_waited_and_what_the_server_said():
    steps = serve(18006, stop=STOP, paths=["/", "/hang", "/target"], request_timeout=2)
    gets = [s for s in steps if s["step"].startswith("via server")]
    assert [g["status"] for g in gets][0] == 200 and gets[2]["status"] == 200, gets
    hung = gets[1]
    assert str(hung["status"]).startswith("error: "), hung
    assert 1.5 <= hung["elapsed_s"] < 10, hung
    assert hung["server_processes"] == 3, hung  # the server and its two workers
    assert "hanging on /hang" in hung["detail"], hung
    assert "elapsed_s" not in gets[0] and "detail" not in gets[0]


if __name__ == "__main__":
    failed = 0
    for name, test in sorted(globals().items()):
        if name.startswith("test_"):
            try:
                test()
                print("ok  ", name)
            except AssertionError as exc:
                failed += 1
                print("FAIL", name, exc)
    sys.exit(1 if failed else 0)
