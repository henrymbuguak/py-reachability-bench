"""A package index that shows PyPI as it stood at a cutoff time.

trace.py starts it inside the install container, next to pip, so that every package the project
does not pin (sub-dependencies, and the build tools pip fetches for source distributions)
resolves to what was on PyPI when the project's commit was made, not to today's releases. The
same commit then installs the same versions whenever the harness runs.

    python pypi_asof.py 2021-05-31T23:59:59Z 8765 &
    pip install --index-url http://127.0.0.1:8765/simple/ -r requirements.txt

Files uploaded after the cutoff are hidden; everything else is passed through with its hash,
Requires-Python and yanked flag. A project whose every file is newer than the cutoff was
re-uploaded, so all its files are served and a fallback line is printed. When PyPI cannot be
reached, or answers with an error other than 404, a `pypi_asof: upstream error` line says so
(trace.py retries the install on it), and pip gets a 502. Standard library only, Python 3.5+, so it runs on any image.
"""

import html
import json
import sys
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer

UPSTREAM = "https://pypi.org/simple/"
ACCEPT = "application/vnd.pypi.simple.v1+json"


def log(message):
    """One line on stderr, which trace.py keeps in the install log."""
    sys.stderr.write("pypi_asof: {}\n".format(message))
    sys.stderr.flush()


def fetch(project, tries=3):
    """PyPI's JSON page for a project. A 404 (no such project) is raised as is, silently. Any
    other failure is logged, as `pypi_asof: upstream error ...`, and retried; the last one is
    raised. Without the log, pip reports a page it could not get as "from versions: none",
    which reads as a project with no release before the cutoff."""
    request = urllib.request.Request(UPSTREAM + project + "/", headers={"Accept": ACCEPT})
    for attempt in range(1, tries + 1):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                raise
            error = exc
        except Exception as exc:  # network, timeout, a truncated or bad body
            error = exc
        log("upstream error {} (try {} of {}): {}: {}".format(
            project, attempt, tries, type(error).__name__, error))
        if attempt < tries:
            time.sleep(attempt)
    raise error


def page(project, cutoff):
    data = fetch(project)
    files = data.get("files", [])
    kept = [f for f in files if (f.get("upload-time") or "9")[:19] <= cutoff[:19]]  # ISO UTC
    if files and not kept:
        # Every file is newer than the cutoff: the project was deleted and uploaded again
        # (atomicwrites, July 2022), so upload times say nothing about when versions existed.
        # Serve them all and say so; trace.py records each fallback in the observation.
        log("fallback {}: no file before the cutoff".format(project))
        kept = files
    links = []
    for f in kept:
        url = f["url"]
        if "sha256" in f.get("hashes", {}):
            url += "#sha256=" + f["hashes"]["sha256"]
        attrs = ' href="{}"'.format(html.escape(url))
        if f.get("requires-python"):
            attrs += ' data-requires-python="{}"'.format(html.escape(f["requires-python"]))
        if f.get("yanked"):
            reason = f["yanked"] if isinstance(f["yanked"], str) else ""
            attrs += ' data-yanked="{}"'.format(html.escape(reason))
        links.append("<a{}>{}</a><br>".format(attrs, html.escape(f["filename"])))
    return "<!DOCTYPE html><html><body>\n{}\n</body></html>\n".format("\n".join(links))


class Handler(BaseHTTPRequestHandler):
    cutoff = ""

    def do_GET(self):
        parts = [p for p in self.path.split("?")[0].split("/") if p]
        if len(parts) != 2 or parts[0] != "simple":
            self.send_error(404)
            return
        try:
            body = page(parts[1], self.cutoff).encode("utf-8")
        except urllib.error.HTTPError as exc:
            self.send_error(exc.code)
            return
        except Exception as exc:  # a network error upstream: let pip retry
            self.send_error(502, str(exc)[:200])
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


def main():
    Handler.cutoff = sys.argv[1]
    HTTPServer(("127.0.0.1", int(sys.argv[2])), Handler).serve_forever()


if __name__ == "__main__":
    main()
