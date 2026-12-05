# /// script
# requires-python = ">=3.12"
# dependencies = ["pytest==8.3.4"]
# ///
"""pypi_asof: an upstream failure is logged, and is not served as an empty project. No Docker.

    uv run harness/test_pypi_asof.py
"""

import io
import json
import sys
import threading
import urllib.error
import urllib.request
from http.server import HTTPServer
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
import pypi_asof  # noqa: E402

CUTOFF = "2021-05-31T23:59:59Z"  # shop's pins resolve as of a date like this
REAL_URLOPEN = urllib.request.urlopen  # the test's own requests to the local index


def serve(monkeypatch, upstream):
    """Start the index on a free port with `upstream` standing in for PyPI."""
    monkeypatch.setattr(pypi_asof.urllib.request, "urlopen",
                        lambda request, timeout: upstream(request.full_url))
    monkeypatch.setattr(pypi_asof.time, "sleep", lambda seconds: None)
    pypi_asof.Handler.cutoff = CUTOFF
    server = HTTPServer(("127.0.0.1", 0), pypi_asof.Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def get(server, project):
    url = "http://127.0.0.1:{}/simple/{}/".format(server.server_port, project)
    try:
        with REAL_URLOPEN(url, timeout=10) as response:
            return response.status, response.read().decode()
    except urllib.error.HTTPError as exc:
        return exc.code, ""


def test_an_upstream_failure_is_logged_and_retried(monkeypatch, capsys) -> None:
    calls = []

    def down(url):
        calls.append(url)
        raise urllib.error.URLError("Temporary failure in name resolution")

    server = serve(monkeypatch, down)
    try:
        status, _ = get(server, "django")
    finally:
        server.shutdown()
    assert status == 502  # not an empty page, which pip reads as "from versions: none"
    assert len(calls) == 3
    err = capsys.readouterr().err
    assert err.count("pypi_asof: upstream error django") == 3
    assert "URLError" in err and "try 3 of 3" in err


def test_a_failure_then_success_serves_the_page(monkeypatch, capsys) -> None:
    body = {"files": [{"filename": "Django-3.2.3.tar.gz", "url": "https://files.example/d.tgz",
                       "hashes": {}, "upload-time": "2021-05-13T00:00:00Z"},
                      {"filename": "Django-3.2.4.tar.gz", "url": "https://files.example/e.tgz",
                       "hashes": {}, "upload-time": "2021-06-02T00:00:00Z"}]}
    answers = [urllib.error.HTTPError("u", 503, "Service Unavailable", {}, None)]

    def flaky(url):
        if answers:
            raise answers.pop()
        return io.BytesIO(json.dumps(body).encode())

    server = serve(monkeypatch, flaky)
    try:
        status, page = get(server, "django")
    finally:
        server.shutdown()
    assert status == 200
    assert "Django-3.2.3.tar.gz" in page and "Django-3.2.4" not in page  # the cutoff holds
    assert "upstream error django (try 1 of 3): HTTPError" in capsys.readouterr().err


@pytest.mark.parametrize("code", [404])
def test_an_unknown_project_is_not_an_error(monkeypatch, capsys, code) -> None:
    def missing(url):
        raise urllib.error.HTTPError(url, code, "Not Found", {}, None)

    server = serve(monkeypatch, missing)
    try:
        status, _ = get(server, "no-such-project")
    finally:
        server.shutdown()
    assert status == 404
    assert "upstream error" not in capsys.readouterr().err


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))
