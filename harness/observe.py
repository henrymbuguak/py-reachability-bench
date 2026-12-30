"""Run a project under a workload and record what loads, what executes, and how much of it ran.

This is the benchmark's oracle. It RUNS the target project, so trace.py starts it only inside a
container holding the project's exact pins, with networking off. Standard library only, and
Python 3.5+, so each project runs on the interpreter it was written for.

    python observe.py --project /src --settings myshop.settings \
        --workload /workloads/shop.py --out /out/workload.json

A workload file defines `run()` (what users do), `setup()` (test data: users, fixtures) and,
optionally, `startup()` (the app's documented start-up: settings, django.setup(), migrate,
collectstatic, the WSGI import), called in the order startup, setup, run. Every call in each is
recorded, each phase in its own field, so a call made only to build test data is never mistaken
for start-up. The output holds:

- loaded_modules: every module in sys.modules at the end, setup included, since a module that
  setup loads is loaded in production too, plus what every other Python process loaded.
- executed_functions: every function called during run(), named `module.Class.function`. Calls
  into Cython-compiled modules are included where the interpreter reports them (functions and
  methods of the builtin kind, as in PyYAML's _yaml), named by the class that defines them.
- untraced_modules: loaded Cython modules whose own function type is never reported (lxml, for
  one). A function of one of them that is not in executed_functions may still have run.
- startup_functions: every function called during startup(), named the same way, import-time
  calls of what it loads included. Empty if the workload defines no startup().
- setup_functions: every function called during setup(): test data, never a production path.
- processes: the other Python processes the run started (a server's master and workers),
  whose loaded modules are included above (harness/site/sitecustomize.py).
- packages: every installed distribution and its version, except the project's own (an
  .egg-info in the checkout, a develop install, or a pip install of the checkout), which is the
  application rather than a package it installs.
- module_distributions: for each of those distributions, the loaded modules whose files it
  installed (from its RECORD), so "this package never loads" can be checked directly.
- coverage: production modules loaded and production lines executed during run(), out of all
  of them (bench_production.py says which files count), so a reader can see how much a run left out.

A probe is a workload whose run() does one thing: sends one input, or runs one regression test.
Pass the project's workload with --base: the probe's own startup() and setup() are used if it
defines them, the base's otherwise, so the app starts as it does for the workload and every
function recorded under executed_functions is attributable to that one input.
"""

import argparse
import ast
import importlib.util
import json
import os
import platform
import re
import shutil
import sys
import sysconfig
import tempfile
import threading
import time
from pathlib import Path
from types import ModuleType

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bench_production as production  # noqa: E402

_STARTUP_CALLS = set()  # (filename, firstlineno) of calls during startup()
_SETUP_CALLS = set()  # ... during setup()
_CALLS = set()  # ... during run()
_PHASE = [_STARTUP_CALLS]  # where _profile records; switched as each phase starts
_LINES = {}  # filename -> set of line numbers, project files only
_PREFIX = [None]  # the project's folder with a trailing separator, set in main()
_C = object()  # marks a compiled call in the phase sets: (_C, module or class, name)


def _profile(frame, event, arg):
    if event == "call":
        code = frame.f_code
        _PHASE[0].add((code.co_filename, code.co_firstlineno))
    elif event == "c_call":
        # A call of compiled code. Kept as (owner, name) and named at the end (_compiled_name),
        # so the hook stays cheap: it fires for every builtin call.
        owner = getattr(arg, "__self__", None)
        if owner is None:
            owner = getattr(arg, "__objclass__", None)  # a method descriptor (3.8+)
        elif type(owner) is not ModuleType:
            owner = type(owner)  # a bound method: the instance's class
        _PHASE[0].add((_C, owner, getattr(arg, "__name__", None)))


class _OwnClass:
    """Keeps modules whole whose classes set their own `__class__`, when imported under the profile.

    Before Python 3.11, calling a Python profile function inside a class body can drop the body's
    own `__class__` if a method uses super(), a CPython fault. typing_extensions sets one in
    ParamSpec and others so that typing takes them for its own, and Django's LazyObject and the
    proxies of wrapt and lazy_object_proxy so that isinstance() sees the object they stand for;
    without it, correct code such as Protocol[P] or @admin.register is refused. So the calls such
    a module's import makes are recorded from a copy that is then thrown away, and the module
    itself is imported with the profile off.
    """

    def __init__(self):
        self.names = {"typing_extensions", "django.utils.functional", "wrapt.wrappers",
                      "lazy_object_proxy.slots"}

    def find_spec(self, name, path=None, target=None):
        if name not in self.names:
            return None
        self.names.discard(name)  # once; the search below finds the module itself
        spec = importlib.util.find_spec(name)
        if spec is not None and hasattr(spec.loader, "exec_module"):
            execute = spec.loader.exec_module
            spec.loader.exec_module = lambda module: self.execute(module, spec, execute)
        return spec

    @staticmethod
    def execute(module, spec, execute):
        import typing

        had = dict(vars(typing))
        copy = ModuleType(spec.name)
        copy.__spec__, copy.__file__, copy.__package__ = spec, spec.origin, spec.parent
        try:
            execute(copy)
        except Exception:
            pass  # the fault itself, met inside the copy
        if spec.name == "typing_extensions":  # it patches typing, and so did its copy
            vars(typing).clear()
            vars(typing).update(had)
        profile, trace = sys.getprofile(), sys.gettrace()
        sys.setprofile(None)
        sys.settrace(None)
        try:
            execute(module)
        finally:
            sys.settrace(trace)
            sys.setprofile(profile)


def _lines(frame, event, arg):
    if event == "line":
        _LINES.setdefault(frame.f_code.co_filename, set()).add(frame.f_lineno)
    return _lines


def _trace(frame, event, arg):
    # Line events only in the project's own files; everything else returns at once.
    if event == "call" and frame.f_code.co_filename.startswith(_PREFIX[0]):
        _LINES.setdefault(frame.f_code.co_filename, set()).add(frame.f_lineno)
        return _lines
    return None


def _roots(project):
    roots = [project]
    for key in ("purelib", "platlib"):
        path = Path(sysconfig.get_paths()[key]).resolve()
        if path not in roots:
            roots.append(path)
    return roots


def _module_name(path, roots):
    for root in roots:
        try:
            rel = path.relative_to(root)
        except ValueError:
            continue
        parts = list(rel.with_suffix("").parts)
        if parts and parts[-1] == "__init__":
            parts = parts[:-1]
        return ".".join(parts) if parts else None
    return None


def _definitions(path):
    """First line of each def (its first decorator, as code objects count it) -> qualname."""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, SyntaxError, ValueError):
        return {}
    found = {}

    def walk(node, prefix):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                name = prefix + [child.name]
                if not isinstance(child, ast.ClassDef):
                    lines = [child.lineno] + [d.lineno for d in child.decorator_list]
                    for line in set(lines):
                        found[line] = ".".join(name)
                walk(child, name)

    walk(tree, [])
    return found


def _cython(module):
    """Whether a module was compiled by Cython: an extension module outside the standard library
    with the `__test__` dict Cython adds to every module it compiles."""
    path = str(getattr(module, "__file__", None) or "")
    if not path.endswith((".so", ".pyd")) or "__test__" not in vars(module):
        return False
    path = os.path.realpath(path)
    return any(path.startswith(os.path.realpath(sysconfig.get_paths()[k]) + os.sep)
               for k in ("purelib", "platlib"))


def _compiled_name(owner, name):
    """`module.Class.function` for a call into a Cython-compiled module, or None.
    The class is the one that defines the method, not the instance's (CLoader inherits
    get_single_node from _yaml.CParser)."""
    if not name or owner is None:
        return None
    if isinstance(owner, ModuleType):
        return owner.__name__ + "." + name if _cython(owner) else None
    if not isinstance(owner, type):
        return None
    for cls in owner.__mro__:
        if name in vars(cls):
            module = sys.modules.get(cls.__module__)
            if module is not None and _cython(module):
                return "{}.{}.{}".format(cls.__module__, cls.__qualname__, name)
            return None
    return None


def untraced_modules(modules):
    """Loaded Cython modules with functions no call of which can be recorded: Cython's own
    function type (`cython_function_or_method`, the default since Cython 3 and in modules built
    with binding=True) gets no profiler event on these interpreters. A function of one of these
    modules missing from executed_functions says nothing about whether it ran."""
    found = []
    for name in modules:
        module = sys.modules.get(name)
        if module is None or not _cython(module):
            continue
        values = list(vars(module).values())
        for v in list(values):
            if isinstance(v, type) and v.__module__ == name:
                values.extend(vars(v).values())
        if any(type(v).__name__.endswith("cython_function_or_method") for v in values):
            found.append(name)
    return sorted(found)


def executed_functions(project, calls):
    roots = _roots(project)
    names = set()
    cache = {}
    # A thread the application left running may still be adding to it: go over a copy.
    for call in tuple(calls):
        if call[0] is _C:
            name = _compiled_name(call[1], call[2])
            if name:
                names.add(name)
            continue
        filename, line = call
        path = Path(filename)
        if not path.is_absolute() or path.suffix != ".py":
            continue
        try:
            path = path.resolve()  # strict on 3.5: raises for a file since deleted
        except OSError:
            continue  # setup's scratch files: neither the project's nor a package's
        module = _module_name(path, roots)
        if module is None:
            continue
        if path not in cache:
            cache[path] = _definitions(path)
        qual = cache[path].get(line)
        if qual:
            names.add(module + "." + qual)
    return sorted(names)


def coverage(project, loaded):
    files = production.files(project)
    modules = set(files.values())
    total = covered = 0
    per_file = {}
    for path, module in files.items():
        lines = production.executable_lines(path)
        if not lines:
            continue
        ran = len(lines & _LINES.get(str(path), set()))
        total += len(lines)
        covered += ran
        if module in loaded:
            per_file[str(path.relative_to(project))] = [ran, len(lines)]
    return {
        "production_modules": len(modules),
        "production_modules_loaded": len(modules & set(loaded)),
        "production_lines": total,
        "production_lines_executed": covered,
        "files": per_file,  # loaded files only: [lines executed during run(), executable lines]
    }


def _canonical(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def _inside(path, folders):
    path = os.path.realpath(str(path))
    return any(path == f or path.startswith(f + os.sep) for f in folders)


def _own(folders, location, direct_url=None):
    """Whether a distribution is the project's own (or the harness's): its metadata lies in one of
    `folders` (an .egg-info in the checkout, a develop install), or pip installed it from one of
    them (direct_url.json). Such a distribution is the application, not a package it installs,
    and whether it is found depends on sys.path, so a sweep and a workload could disagree."""
    if location is not None and _inside(location, folders):
        return True
    if direct_url:
        try:
            url = json.loads(direct_url).get("url", "")
        except ValueError:
            return False
        if url.startswith("file://") and _inside(url[len("file://"):], folders):
            return True
    return False


def _distributions(folders):
    """[(name, version, [installed file paths])] for each installed distribution that is not the
    project's own (_own), from RECORD or, for old installs, installed-files.txt."""
    try:
        from importlib import metadata
    except ImportError:  # Python < 3.8
        metadata = None
    found = []
    if metadata is not None:
        for d in metadata.distributions():
            if _own(folders, d.locate_file(""), d.read_text("direct_url.json")):
                continue
            files = [str(d.locate_file(f)) for f in d.files or ()]
            found.append((d.metadata["Name"], d.version, files))
        return found
    try:
        import pkg_resources
    except ImportError:
        return found
    for d in pkg_resources.working_set:
        direct = d.get_metadata("direct_url.json") if d.has_metadata("direct_url.json") else None
        if _own(folders, d.location, direct):
            continue
        files = []
        found.append((d.project_name, d.version, files))
        if d.has_metadata("RECORD"):
            for line in d.get_metadata_lines("RECORD"):
                files.append(os.path.join(d.location, line.split(",")[0]))
        elif d.has_metadata("installed-files.txt"):
            base = getattr(d, "egg_info", None) or d.location
            for line in d.get_metadata_lines("installed-files.txt"):
                files.append(os.path.join(base, line))
    return found


def module_distributions(files, dists):
    """{distribution: [loaded modules whose file it installed]}, so a tool's claim that a
    package never loads can be checked without knowing the package's import names.
    `files` maps each loaded module to its file (or None); `dists` is _distributions()."""
    owner = {}
    for name, _version, paths in dists:
        for path in paths:
            if path.endswith((".py", ".so", ".pyd")):
                owner[os.path.realpath(path)] = _canonical(name)
    by_dist = {}
    for module, path in files.items():
        dist = owner.get(os.path.realpath(path)) if path else None
        if dist:
            by_dist.setdefault(dist, []).append(module)
    return {d: sorted(ms) for d, ms in sorted(by_dist.items())}


def other_processes():
    """What every other Python process in the container loaded (harness/site/sitecustomize.py):
    a server's master and workers, a job worker. Returns ({module: file}, [process summaries])."""
    folder = os.environ.get("PRB_PROC_DIR")
    files, processes = {}, []
    if not folder or not os.path.isdir(folder):
        return files, processes
    for name in sorted(os.listdir(folder)):
        if name == "{}.json".format(os.getpid()):
            continue
        try:
            with open(os.path.join(folder, name)) as f:
                data = json.load(f)
        except (OSError, ValueError):
            continue
        files.update(data.get("modules", {}))
        processes.append({"argv": data.get("argv", []), "modules": len(data.get("modules", {}))})
    processes.sort(key=lambda p: (" ".join(p["argv"]), p["modules"]))
    return files, processes


def _load_workload(path, name="bench_workload"):
    spec = importlib.util.spec_from_file_location(name, str(path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _versions(dists):
    return {name.lower(): version for name, version, _files in dists}


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--project", required=True, type=Path)
    parser.add_argument("--settings", required=True, help="Django settings module, or -")
    parser.add_argument("--workload", required=True, type=Path)
    parser.add_argument("--base", type=Path,
                        help="for a probe: the project's workload, whose startup() and setup() "
                             "the probe uses unless it defines its own; never observed")
    parser.add_argument("--helpers", type=Path,
                        help="the public workloads folder, for shared helpers; never observed")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()

    if os.environ.get("PRB_PROC_DIR"):
        os.makedirs(os.environ["PRB_PROC_DIR"], exist_ok=True)
    project = args.project.resolve()
    _PREFIX[0] = str(project) + os.sep
    production.freeze(project)  # the project's files before it runs: never what it writes
    out = args.out.parent.resolve() / args.out.name  # resolve() is strict on 3.5
    workload_path = args.workload.resolve()
    sys.path.insert(0, str(workload_path.parent))  # a workload may import its helpers
    if args.helpers:  # and the shared ones (bench_server, bench_images), wherever it is kept
        sys.path.insert(1, str(args.helpers.resolve()))
    workload = _load_workload(workload_path)
    base_path = args.base.resolve() if args.base else None
    if base_path is not None:
        sys.path.insert(1, str(base_path.parent))  # the base may import its helpers too
        base = _load_workload(base_path, "bench_base")
        for phase in ("startup", "setup"):
            if getattr(workload, phase, None) is None and getattr(base, phase, None) is not None:
                setattr(workload, phase, getattr(base, phase))
    scratch = Path(tempfile.mkdtemp(prefix="bench-observe-"))
    sys.path.insert(0, str(project))
    os.chdir(str(scratch))
    started = time.time()
    sys.meta_path.insert(0, _OwnClass())
    # The profile is on from startup(): a thread started in one phase records into the current one.
    sys.setprofile(_profile)
    threading.setprofile(_profile)
    try:
        startup = getattr(workload, "startup", None)
        if startup is not None:
            startup(project=project, settings=args.settings, scratch=scratch)
        _PHASE[0] = _SETUP_CALLS
        state = workload.setup(project=project, settings=args.settings, scratch=scratch)
    except BaseException:
        sys.setprofile(None)
        threading.setprofile(None)
        raise
    _PHASE[0] = _CALLS
    sys.settrace(_trace)
    threading.settrace(_trace)
    try:
        steps = workload.run(
            project=project, settings=args.settings, scratch=scratch, state=state
        )
    finally:
        sys.settrace(None)
        threading.settrace(None)
        sys.setprofile(None)
        threading.setprofile(None)
        os.chdir(str(project))
        shutil.rmtree(str(scratch), ignore_errors=True)
    files, processes = other_processes()
    for name, module in list(sys.modules.items()):
        files[name] = getattr(module, "__file__", None)
    # The harness and the workload are not the application: leave their own modules out.
    ours = tuple(str(d) + os.sep for d in (Path(__file__).resolve().parent, workload_path.parent,
                                           base_path.parent if base_path else None,
                                           args.helpers.resolve() if args.helpers else None) if d)
    files = {m: f for m, f in files.items() if not str(f or "").startswith(ours)}
    loaded = sorted(files)
    # The project's own distribution is the application, not an installed package: left out.
    dists = _distributions([os.path.realpath(d.rstrip(os.sep)) for d in ours + (str(project),)])
    result = {
        "project": project.name,
        "workload": args.workload.name,
        "python": platform.python_version(),
        "packages": _versions(dists),
        "seconds": round(time.time() - started, 1),
        "steps": steps,
        "loaded_modules": loaded,
        "executed_functions": executed_functions(project, _CALLS),
        "startup_functions": executed_functions(project, _STARTUP_CALLS),
        "setup_functions": executed_functions(project, _SETUP_CALLS),
        "coverage": coverage(project, loaded),
        "untraced_modules": untraced_modules(loaded),
        "module_distributions": module_distributions(files, dists),
        "processes": processes,
    }
    out.write_text(json.dumps(result, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    c = result["coverage"]
    print(
        "observed {} steps: {} modules loaded ({}/{} production), {} functions executed, "
        "{}/{} production lines -> {}".format(
            len(steps), len(loaded), c["production_modules_loaded"], c["production_modules"],
            len(result["executed_functions"]), c["production_lines_executed"],
            c["production_lines"], out,
        )
    )


def end(seconds=10):
    """End the process once the record is written, even if the application's threads never do.

    Python waits for every non-daemon thread before it exits, so importing a module that starts an
    endless one would keep the container running. The record is complete by now: nothing is lost."""
    deadline = time.time() + seconds
    for thread in threading.enumerate():
        if thread is not threading.current_thread() and not thread.daemon:
            thread.join(max(0, deadline - time.time()))
            if thread.is_alive():
                print("ended with threads of the application still running")
                sys.stdout.flush()
                sys.stderr.flush()
                os._exit(0)


if __name__ == "__main__":
    main()
    end()
