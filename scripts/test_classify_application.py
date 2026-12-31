# /// script
# requires-python = ">=3.12"
# dependencies = ["markdown-it-py==3.0.0", "docutils==0.21.2", "pytest==8.3.4"]
# ///
"""Tests for classify_application.py (SELECTION.md, criterion 2) on small made-up trees.

    uv run scripts/test_classify_application.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import classify_application as ca

LEAD = "# Thing\n\nThing keeps track of the plants in your garden.\n"


def tree(root: Path, files: dict[str, str]) -> Path:
    for name, text in {"README.md": LEAD, **files}.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    return root


def run(root: Path, files: dict[str, str], description: str = "") -> tuple[str, str]:
    c = ca.classify("someone/thing", description, tree(root, files))
    return c["decision"], c["step"]


# The calls that start the web applications in projects.yaml, and close variants.
@pytest.mark.parametrize("line", [
    "application = get_wsgi_application()",
    "application = get_asgi_application()",
    "app = create_app()",
    "app = create_app('config')",
    "app = create_app(env)",
    "app = create_application()  # pylint: disable=invalid-name",
    "app = get_application()",
    "app = make_wsgi_app()",
    "app = Flask(__name__)",
    "app = flask.Flask(__name__)",
    "app = CustomFlask(__name__)",
    "app = FastAPI()",
    "app: FastAPI = FastAPI(title='x')",
    "app = Starlette()",
    "application = DjangoWhiteNoise(get_wsgi_application())",
    'application = ProtocolTypeRouter({\n    "http": get_asgi_application(),\n})',
])
def test_web_entry_points_count(tmp_path, line):
    assert run(tmp_path, {"thing/main.py": f"import x\n{line}\n"}) == ("included", "2.3")


@pytest.mark.parametrize("line", [
    "app = typer.Typer()",  # what let openapi-python-client in under version 3
    'app = Celery("thing")',
    "app = QApplication(sys.argv)",
    "app = FakeApp()",
    "app = App()",
    "app = Typer()  # not a Flask() app",
    "app = Typer(\n    # unlike create_app()\n    name='x')",
    "app = Typer()\nother = Flask(__name__)",
    "def main():\n    app = Flask(__name__)",
    "flask_app = Flask(__name__)",
])
def test_other_objects_do_not_count(tmp_path, line):
    assert run(tmp_path, {"thing/main.py": f"import x\n{line}\n"}) == ("excluded", "2.4")


def test_a_later_web_entry_point_in_the_same_file_counts(tmp_path):
    text = 'app = Celery("x")\napplication = get_wsgi_application()\n'
    assert run(tmp_path, {"thing/main.py": text}) == ("included", "2.3")


def test_marker_in_the_repository_name(tmp_path):
    root = tree(tmp_path, {"app.py": "app = Flask(__name__)\n"})
    assert ca.classify("tutorial/garden", "", root)["decision"] == "included"  # the owner's name doesn't count
    for name in ("docker-tutorial", "django_blog_tutorial", "flask-restful-example"):
        c = ca.classify(f"someone/{name}", "", root)
        assert (c["decision"], c["step"]) == ("excluded", "2.1"), name


@pytest.mark.parametrize("path,counts", [
    ("api_demo.py", False), ("data/example.py", False), ("ai-notebooks/shop/app.py", False),
    ("templated_tests/python_fastapi/app.py", False), ("speed/vllm_example/server.py", False),
    ("latest/app.py", True), ("contest.py", True), ("attested/app.py", True)])
def test_entry_points_that_show_or_test_something_else(tmp_path, path, counts):
    got = run(tmp_path, {path: "app = FastAPI()\n"})
    assert got == (("included", "2.3") if counts else ("excluded", "2.4"))


@pytest.mark.parametrize("folder", [
    "tests", "examples", "docs", "scripts", ".github", "cms/project_template/project_name",
    "app-templates", "templates", "cookiecutter-thing",
])
def test_skipped_folders(tmp_path, folder):
    assert run(tmp_path, {f"{folder}/wsgi.py": "app = Flask(__name__)\n"}) == ("excluded", "2.4")


def test_template_must_be_a_whole_word(tmp_path):
    assert run(tmp_path, {"contemplated/wsgi.py": "app = Flask(__name__)\n"})[0] == "included"


def test_depth_limit(tmp_path):
    assert run(tmp_path, {"a/b/c/wsgi.py": "app = Flask(__name__)\n"})[0] == "included"
    assert run(tmp_path / "deep", {"a/b/c/d/wsgi.py": "app = Flask(__name__)\n"})[0] == "excluded"


@pytest.mark.parametrize("name", ["Procfile", "app.json", "fly.toml", "render.yaml", "app.yaml"])
def test_deployment_manifests_count(tmp_path, name):
    assert run(tmp_path, {name: ""}) == ("included", "2.3")


@pytest.mark.parametrize("name", ["Dockerfile", "docker-compose.yml"])
def test_docker_files_do_not(tmp_path, name):
    assert run(tmp_path, {name: ""}) == ("excluded", "2.4")


@pytest.mark.parametrize("command", [
    "pip install thing", "pip3 install -U thing", "pipx install thing", "uv tool install thing",
    "uv add thing", "poetry add thing", "pdm add 'thing[web]'", "pip install thing==1.0",
])
def test_installing_its_own_name_excludes(tmp_path, command):
    files = {"README.md": f"{LEAD}\n```\n{command}\n```\n", "wsgi.py": "app = Flask(__name__)\n"}
    assert run(tmp_path, files) == ("excluded", "2.2")


@pytest.mark.parametrize("command", ["pip install things", "pip install -r requirements.txt",
                                     "pipx install poetry"])
def test_installing_something_else_does_not(tmp_path, command):
    files = {"README.md": f"{LEAD}\n```\n{command}\n```\n", "wsgi.py": "app = Flask(__name__)\n"}
    assert run(tmp_path, files) == ("included", "2.3")


def test_installed_apps_excludes(tmp_path):
    files = {"README.md": LEAD + "\nAdd it to `INSTALLED_APPS`.\n", "Procfile": ""}
    assert run(tmp_path, files) == ("excluded", "2.2")


@pytest.mark.parametrize("words", [*sorted(ca.NOT_APPLICATION), "companion code", "this course"])
def test_marker_words_exclude(tmp_path, words):
    assert run(tmp_path, {"Procfile": ""}, f"Here is {words} stuff") == ("excluded", "2.1")


@pytest.mark.parametrize("text", ["A platform for running courses", "Tracks, for example, plants"])
def test_words_that_describe_real_applications(tmp_path, text):
    assert run(tmp_path, {"Procfile": ""}, text) == ("included", "2.3")


if __name__ == "__main__":
    sys.exit(pytest.main(["-q", "-p", "no:cacheprovider", __file__]))
