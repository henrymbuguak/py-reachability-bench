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
        try:
            steps += _stop(spec, started, project, env)
        finally:
            log.close()
    return steps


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


def _tail(scratch):
    try:
        return (scratch / "server.log").read_text()[-300:]
    except OSError:
        return ""
