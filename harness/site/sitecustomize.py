"""Record what every Python process in the container loaded, so servers and workers count.

trace.py puts this folder on PYTHONPATH, so each interpreter imports it at start. When the
process exits normally (including a server's graceful shutdown, and forked children, which
inherit the handler), it writes its modules and their files to $PRB_PROC_DIR/<pid>.json, and
observe.py merges them into the observation. Processes the harness starts for its own purposes
(making test images) set PRB_NO_RECORD. Standard library only, Python 3.5+.
"""

import os


def _register():
    folder = os.environ.get("PRB_PROC_DIR")
    if not folder or os.environ.get("PRB_NO_RECORD"):
        return
    import atexit
    import json
    import sys

    def dump():
        try:
            modules = {}
            for name, module in list(sys.modules.items()):
                modules[name] = getattr(module, "__file__", None)
            path = os.path.join(folder, "{}.json".format(os.getpid()))
            with open(path, "w") as out:
                json.dump({"argv": sys.argv[:6], "modules": modules}, out)
        except Exception:  # never break the process being observed
            pass

    atexit.register(dump)

    # os._exit skips atexit. multiprocessing's forked children end with it (after their own
    # finalizers), and so do billiard's (Celery's prefork pool) workers, from inside the worker;
    # so does any code that leaves a process that way. It records first. This file runs before
    # any of the app's code, so `from os import _exit` gets this one too.
    real_exit = os._exit

    def _exit(status):
        dump()
        real_exit(status)

    os._exit = _exit

    # uWSGI in async mode (gevent, for one) never runs Python's atexit, in any process; it does
    # call `uwsgi.atexit` in each worker as it stops. That module only exists once uWSGI has
    # set up the interpreter, after this file runs, so the hook goes in at the first import
    # that happens after it appears (loading the app is one). An app that sets uwsgi.atexit
    # itself afterwards replaces it.
    class _UwsgiHook(object):
        def find_spec(self, name, path=None, target=None):
            uwsgi = sys.modules.get("uwsgi")
            if uwsgi is not None:
                sys.meta_path.remove(self)
                previous = getattr(uwsgi, "atexit", None)

                def hook():
                    dump()
                    if previous is not None:
                        previous()

                uwsgi.atexit = hook
            return None

    # In every process: sys.argv is not always set yet here, so a uWSGI process cannot be told
    # apart. Elsewhere the finder costs one dict lookup per import.
    sys.meta_path.insert(0, _UwsgiHook())


_register()
