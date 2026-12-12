"""Workload for observe.py: start the app, then import every production module of the project.

Module loading depends far less on what users do than function calls do, so this sweep is the
strongest cheap check of a tool's import closure: every module it loads must be in the closure,
or a module-level clear could be wrong. It runs the project's code, so trace.py runs it only in
a container with networking off.

`--settings -` skips Django (Flask, FastAPI). Test code is skipped (bench_production.py), so the sweep
loads what production can load, never more.

An import that does not finish in IMPORT_SECONDS is stopped and recorded as an error: a script
that runs its server at module level (`app.run()` with no `__main__` guard) serves forever when
imported, and the sweep would never end. Processes it started (a development server's
reloader) are killed with it, so none keeps running or holds a port for the rest.

If django.setup() fails (settings that need what only the project's own manage.py or wsgi.py
sets up, or that make a request while loading, with no network), the error is the sweep's first
step and every module is still imported: what loads without the app registry is still data, and
the imports that need it record their own errors. A start-up that does not finish in
IMPORT_SECONDS is stopped the same way.
"""

import importlib
import os
import signal
import subprocess
import sys
import traceback

import bench_production as production

IMPORT_SECONDS = 300


class ImportTimeout(BaseException):
    """Not an Exception, so the app's own `except Exception` cannot swallow it."""


def _kill_descendants():
    """SIGKILL every process started under this one, then reap them."""
    out = subprocess.run(["ps", "-A", "-o", "pid=", "-o", "ppid="],
                         stdout=subprocess.PIPE, universal_newlines=True).stdout
    children = {}
    for line in out.splitlines():
        pid, ppid = (int(x) for x in line.split())
        children.setdefault(ppid, []).append(pid)
    me, found = os.getpid(), []
    todo = list(children.get(me, []))
    while todo:
        pid = todo.pop()
        found.append(pid)
        todo += children.get(pid, [])
    for pid in found:
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass
    for pid in found:
        try:
            os.waitpid(pid, 0)
        except OSError:  # not our child, or already reaped
            pass
    return len(found)


def _timeout(signum, frame):
    raise ImportTimeout("import did not finish in {} s".format(IMPORT_SECONDS))


_STARTUP_ERRORS = []  # the start-up's error, as the sweep's first step


def _error(exc):
    last = traceback.format_exception_only(type(exc), exc)[-1].strip()
    if isinstance(exc, ImportTimeout):
        last += "; {} process(es) it started killed".format(_kill_descendants())
    return last[:300]


def startup(project, settings, scratch):
    del _STARTUP_ERRORS[:]
    if settings != "-":
        os.environ.setdefault("DJANGO_SETTINGS_MODULE", settings)
        previous = signal.signal(signal.SIGALRM, _timeout)
        signal.alarm(IMPORT_SECONDS)
        try:
            import django

            django.setup()  # loads INSTALLED_APPS, as the app does at start
            signal.alarm(0)
        except (Exception, SystemExit, ImportTimeout) as exc:  # data, not a stop
            signal.alarm(0)
            _STARTUP_ERRORS.append({"step": "django.setup", "status": "error",
                                    "error": _error(exc)})
        finally:
            signal.signal(signal.SIGALRM, previous)


def setup(project, settings, scratch):
    return None  # no test data: the sweep only imports


def run(project, settings, scratch, state):
    steps = list(_STARTUP_ERRORS)
    names = sorted(set(production.files(project).values()), key=lambda n: (n.count("."), n))
    previous = signal.signal(signal.SIGALRM, _timeout)
    for name in names:
        if name in sys.modules:
            continue
        signal.alarm(IMPORT_SECONDS)
        try:
            importlib.import_module(name)
            signal.alarm(0)
            steps.append({"step": "import " + name, "status": "ok"})
        except BaseException as exc:  # a failed import is data, not a stop
            signal.alarm(0)
            steps.append({"step": "import " + name, "status": "error", "error": _error(exc)})
    signal.signal(signal.SIGALRM, previous)
    return steps
