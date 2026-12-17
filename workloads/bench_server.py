"""Run the project's documented production server for a few real requests.

A workload drives the app through the framework's test client, which never loads the server
the project deploys with (gunicorn, uwsgi). That server's code runs on every production request,
so a workload calls `serve()` near its end: the command from `run.server` in projects.yaml
(passed in as PRB_SERVER) starts with the workload's own settings and data, takes a few HTTP
requests on loopback, and shuts down gracefully, so harness/site records what its master and
workers loaded. Standard library only, Python 3.5+.

Graceful means every worker exits normally, so it records. The default is SIGTERM to the
server (gunicorn's graceful stop). A server that takes something else (uWSGI 2.0 reloads on
SIGTERM and abandons its workers on SIGINT) names it in run.server.stop: a command, run from the
same folder once the requests are done. Any process the server started that is still running
after the server exits is reported as a step and killed, since what it loaded is missing.

A request has `run.server.request_timeout` seconds to answer (60 if not given). One that does
not, or fails another way, is a step whose status says why, with `elapsed_s` (how long it
waited), `server_processes` (how many of the server's processes were alive then) and the end of
the server's log as `detail`: enough to tell a slow request from a hung server.

Redirects are not followed: each 3xx is a step with its `location`. A Location on the app's
own host (relative, the Host the requests name, or loopback on the server's port) is requested
as the next step, by its path; one elsewhere ends there.
"""

import json
import os
import signal
import socket
import subprocess
import time
import urllib.error
import urllib.parse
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
    # Its own process group, so processes it leaves behind can be found and stopped.
    started = subprocess.Popen(spec["command"], cwd=str(project), env=env, stdout=log,
                               stderr=subprocess.STDOUT, start_new_session=True)
    steps = []
    try:
        if not _wait(spec["port"], started):
            steps.append({"step": "server " + " ".join(spec["command"][:2]),
                          "status": "error: did not start", "detail": _tail(scratch)})
            return steps
        steps.append({"step": "server " + " ".join(spec["command"][:2]), "status": "started"})
        timeout = spec.get("request_timeout", 60)
        for path in paths:
            for step in _get_following_own_redirects(spec["port"], path, host, timeout):
                if str(step["status"]).startswith("error"):
                    step["server_processes"] = len(_group(started.pid, seconds=0))
                    step["detail"] = _tail(scratch)
                steps.append(step)
    finally:
        try:
            steps += _stop(spec, started, project, env)
        finally:
            log.close()
    return steps


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None  # the 3xx comes back as an HTTPError, with its Location


_opener = urllib.request.build_opener(_NoRedirect)


def _get(port, path, host, timeout=60):
    """One GET. Returns (status, Location or None, seconds waited if it failed, else None)."""
    request = urllib.request.Request("http://127.0.0.1:{}{}".format(port, path),
                                     headers={"Host": host})
    began = time.time()
    try:
        with _opener.open(request, timeout=timeout) as response:
            return response.status, None, None
    except urllib.error.HTTPError as exc:
        return exc.code, exc.headers.get("Location"), None
    except Exception as exc:
        return "error: " + type(exc).__name__, None, round(time.time() - began, 1)


def _own_path(location, port, host):
    """The path of a Location on the app's own host (as the request named it, or loopback with
    the server's port), else None. A relative Location is the app's own."""
    url = urllib.parse.urlsplit(location)
    own = {host.lower(), "127.0.0.1:{}".format(port), "localhost:{}".format(port)}
    if url.netloc and url.netloc.lower() not in own:
        return None
    path = url.path or "/"
    if not path.startswith("/"):
        return None  # relative to the request's folder: not worth guessing
    return path + ("?" + url.query if url.query else "")


def _get_following_own_redirects(port, path, host, timeout=60, hops=5):
    """GET a path; record each 3xx with its Location, and request a Location on the app's own
    host as the next step. Redirects are not followed blindly: an absolute Location on the
    Host the request named (http://testserver/...) cannot be reached from here, and one to
    another site is not the app. A path already requested in the chain ends it (an https
    redirect to the same host would loop)."""
    steps, seen = [], set()
    while True:
        seen.add(path)
        status, location, waited = _get(port, path, host, timeout)
        step = {"step": "via server GET " + path, "status": status}
        if waited is not None:
            step["elapsed_s"] = waited
        steps.append(step)
        if not (isinstance(status, int) and 300 <= status < 400 and location):
            return steps
        step["location"] = location
        nxt = _own_path(location, port, host)
        if nxt is None or nxt in seen or len(steps) > hops:
            return steps
        path = nxt


def _stop(spec, started, project, env):
    """Stop gracefully (run.server.stop, else SIGTERM); report what had to be killed."""
    steps = []
    if spec.get("stop") and started.poll() is None:
        quiet = dict(env, PRB_NO_RECORD="1")  # the stop command is the harness's, not the app's
        try:
            done = subprocess.run(spec["stop"], cwd=str(project), env=quiet, timeout=60,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        except subprocess.TimeoutExpired:  # record, don't stop: the kills below still run
            steps.append({"step": "server stop command",
                          "status": "error: stop command timed out after 60 s"})
        else:
            if done.returncode != 0:
                steps.append({"step": "server stop command", "status": "error: exit {}".format(
                    done.returncode), "detail": done.stdout.decode(errors="replace")[-200:]})
    elif started.poll() is None:
        started.send_signal(signal.SIGTERM)
    try:
        started.wait(timeout=60)
    except subprocess.TimeoutExpired:
        started.kill()
        started.wait()
        steps.append({"step": "server stop", "status": "error: killed after 60 s"})
    left = _group(started.pid)
    if left:
        steps.append({"step": "server stop", "status": "error: {} process(es) left running, "
                      "killed; what they loaded is missing".format(len(left))})
        try:
            os.killpg(started.pid, signal.SIGKILL)
        except OSError:
            pass
    return steps


def _group(pgid, seconds=5):
    """Processes still in the server's group (not zombies) after up to `seconds`."""
    deadline = time.time() + seconds
    while True:
        left = []
        for stat in os.listdir("/proc"):
            if not stat.isdigit():
                continue
            try:
                with open("/proc/{}/stat".format(stat)) as f:
                    fields = f.read().rsplit(")", 1)[1].split()
            except OSError:
                continue
            if int(fields[2]) == pgid and fields[0] != "Z":
                left.append(int(stat))
        if not left or time.time() >= deadline:
            return left
        time.sleep(0.2)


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


def _tail(scratch, chars=300):
    try:
        return (scratch / "server.log").read_text(errors="replace")[-chars:]
    except OSError:
        return ""
