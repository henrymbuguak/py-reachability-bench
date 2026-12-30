# /// script
# requires-python = ">=3.12"
# dependencies = ["pytest==8.3.4"]
# ///
"""Tests for harness/observe.py's call recording in startup(), setup() and run(), on a synthetic project. No Docker needed.

    uv run harness/test_observe.py
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import textwrap
import types
from pathlib import Path

import pytest

OBSERVE = Path(__file__).with_name("observe.py")

# A library whose import calls a function at module level, as `CA_BUNDLE = where()` does.
LIBRARY = textwrap.dedent("""
    def where():
        return "/bundle"

    BUNDLE = where()

    def used_at_request():
        return BUNDLE

    def make_fixture():
        return "a test row"
""")
# Imported for the first time during run(): its module-level call belongs to run().
LATE = textwrap.dedent("""
    def at_late_import():
        return 1

    VALUE = at_late_import()
""")
WORKLOAD = textwrap.dedent("""
    import sys
    import threading

    def startup(project, settings, scratch):
        import startlib  # start-up: its import-time call

    def setup(project, settings, scratch):
        import startlib
        startlib.make_fixture()  # test data
        # a module setup writes to scratch and runs; scratch is gone before names are resolved
        (scratch / "scratchmod.py").write_text("def made_in_scratch():\\n    return 1\\n")
        sys.path.insert(0, str(scratch))
        import scratchmod
        scratchmod.made_in_scratch()
        sys.path.remove(str(scratch))
        started = threading.Event()
        go = threading.Event()

        def worker():
            started.set()
            go.wait()
            import startlib
            startlib.used_at_request()  # called while run() runs, from a setup thread

        t = threading.Thread(target=worker)
        t.start()
        started.wait()
        return {"go": go, "thread": t}

    def run(project, settings, scratch, state):
        import startlib, latelib
        startlib.used_at_request()
        state["go"].set()
        state["thread"].join()
        return [{"step": "ran", "status": "ok"}]
""")


def observe(tmp_path: Path, workload: str, files: dict[str, str] | None = None) -> dict:
    project = tmp_path / "app"
    project.mkdir()
    for name, text in (files or {}).items():
        (project / name).parent.mkdir(parents=True, exist_ok=True)
        (project / name).write_text(text)
    (project / "startlib.py").write_text(LIBRARY)
    (project / "latelib.py").write_text(LATE)
    workloads = tmp_path / "workloads"
    workloads.mkdir()
    (workloads / "synthetic.py").write_text(workload)
    out = tmp_path / "out" / "workload.json"
    out.parent.mkdir()
    subprocess.run([sys.executable, str(OBSERVE), "--project", str(project), "--settings", "-",
                    "--workload", str(workloads / "synthetic.py"), "--out", str(out)],
                   check=True, capture_output=True, timeout=120)
    return json.loads(out.read_text())


@pytest.fixture
def observed(tmp_path: Path) -> dict:
    return observe(tmp_path, WORKLOAD)


def test_start_up_calls_are_recorded_as_startup_functions(observed: dict) -> None:
    # an import-time call during start-up: only in startup_functions
    assert "startlib.where" in observed["startup_functions"]
    assert "startlib.where" not in observed["setup_functions"]
    assert "startlib.where" not in observed["executed_functions"]


def test_test_data_calls_stay_in_setup_functions(observed: dict) -> None:
    assert "startlib.make_fixture" in observed["setup_functions"]
    assert "startlib.make_fixture" not in observed["startup_functions"]


def test_without_startup_nothing_is_start_up(tmp_path: Path) -> None:
    # all of setup() is test data then, start-up included: nothing a label may cite
    workload = WORKLOAD.replace("def startup(project, settings, scratch):\n"
                                "    import startlib  # start-up: its import-time call\n", "")
    assert "def startup" not in workload
    observed = observe(tmp_path, workload)
    assert observed["startup_functions"] == []
    assert "startlib.where" in observed["setup_functions"]


def test_run_keeps_its_own_calls(observed: dict) -> None:
    assert "startlib.used_at_request" in observed["executed_functions"]
    # an import-time call of a module first imported during run() belongs to run()
    assert "latelib.at_late_import" in observed["executed_functions"]
    assert "latelib.at_late_import" not in observed["setup_functions"]


def test_files_deleted_before_the_end_are_left_out(observed: dict) -> None:
    assert not any("made_in_scratch" in f for f in observed["setup_functions"])


def test_a_thread_from_setup_records_into_the_current_phase(observed: dict) -> None:
    assert "startlib.used_at_request" not in observed["setup_functions"]
    assert "startlib.used_at_request" not in observed["startup_functions"]


# A project's workload, as a probe's base: start-up, test data, and requests the probe never makes.
BASE = textwrap.dedent("""
    def startup(project, settings, scratch):
        import startlib

    def setup(project, settings, scratch):
        import startlib
        startlib.make_fixture()
        return {}

    def run(project, settings, scratch, state):
        import startlib
        startlib.used_at_request()
        return [{"step": "workload", "status": "ok"}]
""")
# A probe: one input in run(); start-up and test data come from the project's workload.
PROBE = textwrap.dedent("""
    def run(project, settings, scratch, state):
        import latelib
        return [{"step": "one input", "status": "ok"}]
""")


def probe(tmp_path: Path, probe_source: str) -> dict:
    project = tmp_path / "app"
    project.mkdir()
    (project / "startlib.py").write_text(LIBRARY)
    (project / "latelib.py").write_text(LATE)
    workloads = tmp_path / "workloads"
    (workloads / "probes" / "synthetic").mkdir(parents=True)
    (workloads / "synthetic.py").write_text(BASE)
    (workloads / "probes" / "synthetic" / "one.py").write_text(probe_source)
    out = tmp_path / "out" / "one.json"
    out.parent.mkdir()
    subprocess.run([sys.executable, str(OBSERVE), "--project", str(project), "--settings", "-",
                    "--workload", str(workloads / "probes" / "synthetic" / "one.py"),
                    "--base", str(workloads / "synthetic.py"), "--out", str(out)],
                   check=True, capture_output=True, timeout=120)
    return json.loads(out.read_text())


def test_a_probe_starts_the_app_as_its_workload_does(tmp_path: Path) -> None:
    observed = probe(tmp_path, PROBE)
    assert "startlib.where" in observed["startup_functions"]
    assert "startlib.make_fixture" in observed["setup_functions"]


def test_a_probe_records_only_its_own_input(tmp_path: Path) -> None:
    observed = probe(tmp_path, PROBE)
    assert "latelib.at_late_import" in observed["executed_functions"]
    # the workload's run() never ran, so none of its requests is in the probe
    assert "startlib.used_at_request" not in observed["executed_functions"]
    assert observed["steps"] == [{"step": "one input", "status": "ok"}]


def test_a_probes_own_setup_replaces_the_workloads(tmp_path: Path) -> None:
    observed = probe(tmp_path, PROBE + textwrap.dedent("""
        def setup(project, settings, scratch):
            return {}
    """))
    assert "startlib.make_fixture" not in observed["setup_functions"]
    assert "startlib.where" in observed["startup_functions"]  # startup still the workload's


def test_files_the_app_writes_into_its_folder_are_not_its_code(tmp_path: Path) -> None:
    # an app that keeps its data inside its own folder, as some deployments do
    observed = observe(tmp_path, BASE.replace(
        "def startup(project, settings, scratch):\n",
        "def startup(project, settings, scratch):\n"
        "    (project / 'data').mkdir()\n"
        "    (project / 'data' / 'generated.py').write_text('X = 1\\n')\n"))
    assert (tmp_path / "app" / "data" / "generated.py").is_file()
    assert observed["coverage"]["production_modules"] == 2  # startlib and latelib only


# --- calls into Cython-compiled modules ------------------------------------------------------

sys.path.insert(0, str(OBSERVE.parent))
import observe as observe_module  # noqa: E402


def _fake_cython(monkeypatch, name: str, cyfunction: bool) -> types.ModuleType:
    """A module that looks as Cython leaves one: an extension file in site-packages and the
    `__test__` dict. With cyfunction, it also holds a value of Cython's own function type."""
    import sysconfig

    module = types.ModuleType(name)
    module.__file__ = str(Path(sysconfig.get_paths()["purelib"]) / (name + ".cpython-38.so"))
    module.__test__ = {}

    class CParser:
        def get_single_node(self):
            return None

    CParser.__module__ = name
    CParser.__qualname__ = "CParser"
    module.CParser = CParser
    if cyfunction:
        cython_function_or_method = type("cython_function_or_method", (), {})
        module.clean_html = cython_function_or_method()
    monkeypatch.setitem(sys.modules, name, module)
    return module


def test_a_cython_method_is_named_by_the_class_that_defines_it(monkeypatch) -> None:
    module = _fake_cython(monkeypatch, "fake_yaml", cyfunction=False)

    class CLoader(module.CParser):  # defined elsewhere, as yaml.cyaml.CLoader is
        pass

    calls = {(observe_module._C, CLoader, "get_single_node")}
    assert observe_module.executed_functions(Path("/nowhere"), calls) == [
        "fake_yaml.CParser.get_single_node"]


def test_a_module_level_cython_function_is_named_by_its_module(monkeypatch) -> None:
    module = _fake_cython(monkeypatch, "fake_etree", cyfunction=False)
    calls = {(observe_module._C, module, "fromstring")}
    assert observe_module.executed_functions(Path("/nowhere"), calls) == ["fake_etree.fromstring"]


def test_builtins_and_other_compiled_code_are_not_named(monkeypatch) -> None:
    import builtins
    import json as stdlib_json

    calls = {(observe_module._C, builtins, "len"), (observe_module._C, dict, "get"),
             (observe_module._C, stdlib_json, "dumps"), (observe_module._C, None, "x")}
    assert observe_module.executed_functions(Path("/nowhere"), calls) == []


def test_cython_modules_with_untraceable_functions_are_listed(monkeypatch) -> None:
    _fake_cython(monkeypatch, "fake_clean", cyfunction=True)
    _fake_cython(monkeypatch, "fake_yaml", cyfunction=False)
    assert observe_module.untraced_modules(["fake_clean", "fake_yaml", "json"]) == ["fake_clean"]


def test_a_c_call_is_recorded_in_the_current_phase() -> None:
    phase = set()
    observe_module._PHASE[0] = phase
    observe_module._profile(None, "c_call", dict.get)  # a method descriptor
    observe_module._profile(None, "c_call", {}.get)  # a bound method: the instance's class
    observe_module._profile(None, "c_call", len)  # a module-level builtin
    import builtins

    assert phase == {(observe_module._C, dict, "get"), (observe_module._C, builtins, "len")}


def test_calls_added_while_they_are_read_do_not_stop_the_record(tmp_path: Path, monkeypatch) -> None:
    # a thread the application left running goes on recording into the same set
    calls = {(str(tmp_path / "m{}.py".format(n)), 1) for n in range(5)}

    def name_and_add(path, roots):
        calls.add((str(tmp_path / "late{}.py".format(len(calls))), 1))
        return None

    monkeypatch.setattr(observe_module, "_module_name", name_and_add)
    for n in range(5):
        (tmp_path / "m{}.py".format(n)).write_text("")
    assert observe_module.executed_functions(tmp_path, calls) == []
    assert len(calls) == 10


def test_an_observation_lists_untraced_modules(observed: dict) -> None:
    assert observed["untraced_modules"] == []


def _dist_info(folder: Path, name: str, version: str, direct_url: str | None = None) -> None:
    info = folder / f"{name}-{version}.dist-info"
    info.mkdir(parents=True)
    (info / "METADATA").write_text(f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\n")
    (info / "RECORD").write_text(f"{name}.py,,\n")
    (folder / f"{name}.py").write_text("X = 1\n")
    if direct_url is not None:
        (info / "direct_url.json").write_text(json.dumps({"url": direct_url, "dir_info": {}}))


def test_the_projects_own_distribution_is_not_a_package(tmp_path: Path) -> None:
    # a checkout with an .egg-info in it, as setup.py develop leaves, is found through sys.path
    # in some runs and not others; it is the application, so it is never in packages
    egg = tmp_path / "app" / "theapp.egg-info"
    site = tmp_path / "site"
    project_url = (tmp_path / "app").resolve().as_uri()
    _dist_info(site, "thirdparty", "2.0")
    _dist_info(site, "installedapp", "1.0", direct_url=project_url)  # pip install /src
    _dist_info(site, "fromelsewhere", "3.0", direct_url=(tmp_path / "wheels").resolve().as_uri())
    workload = BASE.replace(
        "def startup(project, settings, scratch):\n",
        "def startup(project, settings, scratch):\n    import thirdparty, installedapp\n")
    env = {**os.environ, "PYTHONPATH": str(site)}
    (tmp_path / "app").mkdir()
    egg.mkdir()
    (egg / "PKG-INFO").write_text("Metadata-Version: 1.1\nName: theapp\nVersion: 0.1\n")
    (tmp_path / "app" / "theapp.py").write_text("X = 1\n")
    observed = observe_in(tmp_path, workload, env)
    packages = observed["packages"]
    assert packages["thirdparty"] == "2.0"
    assert packages["fromelsewhere"] == "3.0"
    assert "theapp" not in packages
    assert "installedapp" not in packages
    assert observed["module_distributions"]["thirdparty"] == ["thirdparty"]
    assert "installedapp" not in observed["module_distributions"]


def observe_in(tmp_path: Path, workload: str, env: dict) -> dict:
    """observe(), for a project folder the test has already made."""
    project = tmp_path / "app"
    for name, text in (("startlib.py", LIBRARY), ("latelib.py", LATE)):
        (project / name).write_text(text)
    workloads = tmp_path / "workloads"
    workloads.mkdir()
    (workloads / "synthetic.py").write_text(workload)
    out = tmp_path / "out" / "workload.json"
    out.parent.mkdir()
    subprocess.run([sys.executable, str(OBSERVE), "--project", str(project), "--settings", "-",
                    "--workload", str(workloads / "synthetic.py"), "--out", str(out)],
                   check=True, capture_output=True, timeout=120, env=env)
    return json.loads(out.read_text())


ENDLESS = textwrap.dedent("""
    import threading
    import time

    def forever():
        while True:
            time.sleep(1)

    threading.Thread(target=forever).start()
""")


def test_an_endless_thread_does_not_keep_the_process_alive(tmp_path: Path) -> None:
    # An application module that starts a thread which never ends: the record is written, and the process ends.
    project = tmp_path / "app"
    project.mkdir()
    (project / "endless.py").write_text(ENDLESS)
    workload = tmp_path / "workloads" / "endless_thread.py"
    workload.parent.mkdir()
    workload.write_text("def setup(project, settings, scratch):\n    pass\n\n\ndef run(project, settings, scratch, state):\n"
                        "    import endless\n    return [{'step': 'imported', 'status': 'ok'}]\n")
    out = tmp_path / "out" / "o.json"
    out.parent.mkdir()
    done = subprocess.run([sys.executable, str(OBSERVE), "--project", str(project), "--settings", "-",
                           "--workload", str(workload), "--out", str(out)], check=True, timeout=60, capture_output=True, text=True)
    assert "endless" in json.loads(out.read_text())["loaded_modules"]
    assert "threads of the application still running" in done.stdout


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))


# As typing_extensions' ParamSpec before Python 3.10: its body sets __class__, and a method uses
# super(). Before Python 3.11 a profile function called in the body drops that __class__.
TYPING_EXTENSIONS = textwrap.dedent("""
    import typing

    def at_import():
        return typing.TypeVar

    typing.patched_by = typing.__dict__.get("patched_by", 0) + 1

    class ParamSpec(list):
        __class__ = at_import()
        after = len("a compiled call later in the body")

        def __init__(self, name):
            super().__init__([self])
""")


@pytest.mark.parametrize("phase", ["startup", "run"])
def test_typing_extensions_is_whole_and_its_import_recorded(tmp_path: Path, phase: str) -> None:
    asked = """
import typing, typing_extensions
if not isinstance(typing_extensions.ParamSpec("P"), typing.TypeVar) or typing.patched_by != 1:
    raise SystemExit("typing_extensions is not whole")
"""
    body = textwrap.indent(asked, "    ")
    workload = "".join(
        f"def {name}(project, settings, scratch{', state' if name == 'run' else ''}):\n"
        + (body if name == phase else "    pass\n") + ("    return []\n" if name == "run" else "")
        for name in ("startup", "setup", "run"))
    observed = observe(tmp_path, workload, {"typing_extensions.py": TYPING_EXTENSIONS})
    field = {"startup": "startup_functions", "run": "executed_functions"}[phase]
    assert "typing_extensions.at_import" in observed[field]
    assert "typing_extensions" in observed["loaded_modules"]


# As Django 4.2's LazyObject: isinstance() sees the wrapped object's class through __class__.
FUNCTIONAL = textwrap.dedent("""
    from .other import ANSWER

    def at_import():
        return ANSWER

    class LazyObject:
        def __init__(self, wrapped):
            self.wrapped = wrapped

        def __getattribute__(self, name):
            return super().__getattribute__(name)

        __class__ = property(lambda self: type(self.wrapped))
        after = at_import()
""")


def test_django_lazy_object_is_whole_and_its_import_recorded(tmp_path: Path) -> None:
    workload = textwrap.dedent("""
        def startup(project, settings, scratch):
            from django.utils.functional import LazyObject
            if not isinstance(LazyObject(1), int):
                raise SystemExit("LazyObject is not whole")

        def setup(project, settings, scratch):
            pass

        def run(project, settings, scratch, state):
            return []
    """)
    observed = observe(tmp_path, workload, {
        "django/__init__.py": "", "django/utils/__init__.py": "",
        "django/utils/other.py": "ANSWER = 42\n", "django/utils/functional.py": FUNCTIONAL})
    assert "django.utils.functional.at_import" in observed["startup_functions"]
