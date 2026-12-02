"""Run the project's documented production server for a few real requests.

A workload drives the app through the framework's test client, which never loads the server
the project deploys with (gunicorn, uwsgi). That server's code runs on every production request,
so a workload calls `serve()` near its end: the command from `run.server` in projects.yaml
(passed in as PRB_SERVER) starts with the workload's own settings and data, takes a few HTTP
requests on loopback, and shuts down gracefully, so harness/site records what its master and
workers loaded. Standard library only, Python 3.5+.
"""

import json
import os
import signal
import socket
import subprocess
import time
import urllib.error
import urllib.request


def serve(project, scratch, paths, host="testserver"):
    """Start the server, GET each path, stop it. Returns step records for the workload."""
    spec = json.loads(os.environ.get("PRB_SERVER") or "null")
    if not spec:
        return []
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(
        p for p in (env.get("PYTHONPATH"), str(scratch), str(project)) if p
    )
    log = open(str(scratch / "server.log"), "w")
    started = subprocess.Popen(spec["command"], cwd=str(project), env=env, stdout=log,
                               stderr=subprocess.STDOUT)
    steps = []
    try:
        if not _wait(spec["port"], started):
            steps.append({"step": "server " + " ".join(spec["command"][:2]),
                          "status": "error: did not start", "detail": _tail(scratch)})
            return steps
        steps.append({"step": "server " + " ".join(spec["command"][:2]), "status": "started"})
        for path in paths:
            request = urllib.request.Request(
                "http://127.0.0.1:{}{}".format(spec["port"], path), headers={"Host": host})
            try:
                with urllib.request.urlopen(request, timeout=60) as response:
                    status = response.status
            except urllib.error.HTTPError as exc:
                status = exc.code
            except Exception as exc:
                status = "error: " + type(exc).__name__
            steps.append({"step": "via server GET " + path, "status": status})
    finally:
        started.send_signal(signal.SIGTERM)  # graceful: workers exit normally and record
        try:
            started.wait(timeout=60)
        except subprocess.TimeoutExpired:
            started.kill()
            steps.append({"step": "server stop", "status": "error: killed after 60 s"})
        log.close()
    return steps


def _wait(port, process, seconds=120):
    deadline = time.time() + seconds
    while time.time() < deadline:
        if process.poll() is not None:
            return False
        try:
            socket.create_connection(("127.0.0.1", port), timeout=1).close()
            return True
        except OSError:
            time.sleep(0.2)
    return False


def _tail(scratch):
    try:
        return (scratch / "server.log").read_text()[-300:]
    except OSError:
        return ""
