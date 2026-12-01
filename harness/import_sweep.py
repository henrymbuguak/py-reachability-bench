"""Workload for observe.py: start the app, then import every production module of the project.

Module loading depends far less on what users do than function calls do, so this sweep is the
strongest cheap check of a tool's import closure: every module it loads must be in the closure,
or a module-level clear could be wrong. It runs the project's code, so trace.py runs it only in
a container with networking off.

`--settings -` skips Django (Flask, FastAPI). Test code is skipped (bench_production.py), so the sweep
loads what production can load, never more.
"""

import importlib
import os
import sys
import traceback

import bench_production as production


def setup(project, settings, scratch):
    if settings != "-":
        os.environ.setdefault("DJANGO_SETTINGS_MODULE", settings)
        import django

        django.setup()  # loads INSTALLED_APPS, as the app does at start
    return None


def run(project, settings, scratch, state):
    steps = []
    names = sorted(set(production.files(project).values()), key=lambda n: (n.count("."), n))
    for name in names:
        if name in sys.modules:
            continue
        try:
            importlib.import_module(name)
            steps.append({"step": "import " + name, "status": "ok"})
        except BaseException as exc:  # a failed import is data, not a stop
            last = traceback.format_exception_only(type(exc), exc)[-1].strip()
            steps.append({"step": "import " + name, "status": "error", "error": last[:300]})
    return steps
