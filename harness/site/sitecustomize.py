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


_register()
