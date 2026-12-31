# /// script
# requires-python = ">=3.12"
# dependencies = ["markdown-it-py==3.0.0", "docutils==0.21.2"]
# ///
"""Criterion 2 of SELECTION.md: is a candidate an application? This script is the definition.

    uv run scripts/classify_application.py --name OWNER/REPO --description TEXT --root CHECKOUT

CHECKOUT is the repository at the chosen commit. Prints one JSON object: decision (included |
excluded), step, reason, what matched (words, or the deployment files found) and the lead
paragraph it read. The README is parsed, never rendered or executed: raw HTML is
ignored, and reStructuredText is read with file insertion and raw output turned off.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

# Words in the description or README lead that mark a non-application, whatever the tree holds.
NOT_APPLICATION = {
    "template", "boilerplate", "starter", "cookiecutter", "skeleton", "scaffold", "tutorial",
    "workshop", "vulnerable", "demo", "demonstration", "example", "sample", "showcase",
}
NOT_APPLICATION_PHRASES = [("companion", "code"), ("this", "course")]
IGNORED_AFTER = {"example": {"for"}}  # "for example" is not a self-description
# Platform deployment manifests: their only use is running a service. Dockerfiles and compose
# files don't count, because libraries keep them for development and tests.
DEPLOY_FILES = {"procfile", "app.json", "fly.toml", "render.yaml", "app.yaml"}
# An entry point: a module-level `app = <call>(` or `application = <call>(` whose call, or an
# argument of it, builds a web application (WEB_CALL). Libraries define functions that build
# these; they don't assign them at module level.
ENTRY_POINT = re.compile(r"^(?:app|application)\s*(?::[^=]+)?=\s*[A-Za-z_][\w.]*\(", re.M)
# Django's get_wsgi_application() and get_asgi_application(); a class whose name ends in Flask,
# FastAPI or Starlette (FastAPI's base); or a factory such as create_app(). Command-line, task
# queue and desktop objects (typer.Typer(), Celery(), QApplication()) match none of these.
WEB_CALL = re.compile(
    r"(?<!\w)(?:get_[wa]sgi_application|\w*(?:Flask|FastAPI|Starlette)"
    r"|(?:create|make|build|get|init)_(?:\w+_)?(?:app|application))\s*\(")
ENTRY_DEPTH = 3  # Python files at the root or up to three folders down
# A folder whose name starts with one of these isn't the application itself.
SKIP_PREFIXES = ("test", "example", "sample", "demo", "doc", "sandbox", "bench",
                 "script", "tutorial", "node_modules", "venv", ".")
# A folder with one of these words in its name holds files to copy into a new project
# (project_template, app-templates), or shows or tests something else (ai-notebooks, api_demo.py), so an
# entry point there isn't this repository's own. The same words count in a Python file's name.
SKIP_WORDS = {"template", "templates", "templated", "cookiecutter", "demo", "demos", "example",
              "examples", "sample", "samples", "tutorial", "tutorials", "notebook", "notebooks",
              "test", "tests"}
MIN_LETTERS = 20  # a shorter paragraph is a badge row or a tagline fragment, not the lead
README_NAMES = ["readme.md", "readme.markdown", "readme.rst", "readme.txt", "readme"]


def tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+", text.lower())


def forms(word: str) -> set[str]:
    out = {word, word + "s", word + "es"}
    if word.endswith("y"):
        out.add(word[:-1] + "ies")
    return out


def find(words: list[str], vocab: set[str]) -> list[str]:
    index = {f: w for w in vocab for f in forms(w)}
    hits = []
    for i, t in enumerate(words):
        w = index.get(t)
        if w and not (i > 0 and words[i - 1] in IGNORED_AFTER.get(w, set())):
            hits.append(w)
    return hits


def letters(text: str) -> int:
    return sum(c.isalpha() for c in text)


def read_markdown(source: str) -> tuple[str, list[str]]:
    from markdown_it import MarkdownIt

    toks = MarkdownIt("commonmark").enable("table").parse(source)
    headings: list[str] = []
    lead = ""
    seen_heading = not any(t.type == "heading_open" for t in toks)
    for i, t in enumerate(toks):
        if t.type == "heading_open":
            headings.append(toks[i + 1].content)
            seen_heading = True
        elif t.type == "paragraph_open" and t.level == 0 and seen_heading and not lead:
            inline = toks[i + 1]
            parts = []
            for child in inline.children or []:
                if child.type in {"text", "code_inline"}:
                    parts.append(child.content)
                elif child.type in {"softbreak", "hardbreak"}:
                    parts.append(" ")
                # images (badges) and raw HTML are dropped; link text arrives as text children
            text = " ".join("".join(parts).split())
            if letters(text) >= MIN_LETTERS:
                lead = text
    return lead, headings


def read_rst(source: str) -> tuple[str, list[str]]:
    from docutils import nodes
    from docutils.core import publish_doctree

    doc = publish_doctree(source, settings_overrides={
        "report_level": 5, "halt_level": 5, "file_insertion_enabled": False,
        "raw_enabled": False, "_disable_config": True,
    })
    headings = [n.astext() for n in doc.findall(nodes.title)]
    lead = ""
    for p in doc.findall(nodes.paragraph):
        if not isinstance(p.parent, (nodes.document, nodes.section)):
            continue
        text = " ".join(
            n.astext() for n in p.findall(nodes.Text)
            if not isinstance(n.parent, nodes.substitution_reference)
        )
        text = " ".join(text.split())
        if letters(text) >= MIN_LETTERS:
            lead = text
            break
    return lead, headings


def read_text(source: str) -> tuple[str, list[str]]:
    paragraphs = [" ".join(p.split()) for p in re.split(r"\n\s*\n", source)]
    body = [p for p in paragraphs[1:] if letters(p) >= MIN_LETTERS]
    return (body[0] if body else ""), []


def read_readme(path: Path) -> tuple[str, list[str]]:
    source = path.read_text(encoding="utf-8", errors="replace")
    suffix = path.name.lower()
    if suffix.endswith((".md", ".markdown")):
        return read_markdown(source)
    if suffix.endswith(".rst"):
        return read_rst(source)
    return read_text(source)


def pip_installs_itself(readme: str, repo_name: str) -> bool:
    # The README is lowercased below, so the pattern is lowercase too (-u matches -U).
    name = "[-_.]".join(re.escape(part) for part in re.split(r"[-_.]+", repo_name.lower()))
    pattern = (
        r"(?:(?:pip3?|pipx|uv\s+tool)\s+install|(?:uv|poetry|pdm)\s+add)"
        r"\s+(?:-u\s+|--upgrade\s+)?['\"]?"
        + name
        + r"(?:\[[^\]]*\])?(?:[=<>~!]|['\"]|\s|$)"
    )
    return re.search(pattern, readme.lower()) is not None


def web_entry_point(text: str) -> bool:
    """Is a module-level app or application assigned from a call that builds a web application?"""
    for m in ENTRY_POINT.finditer(text):
        depth, end = 1, m.end()
        while depth and end < len(text):
            depth += {"(": 1, ")": -1}.get(text[end], 0)
            end += 1
        call = text[m.start():end].split("=", 1)[1]
        if WEB_CALL.search(re.sub(r"#.*", "", call)):
            return True
    return False


def has_skip_word(name: str) -> bool:
    return bool(SKIP_WORDS & set(re.split(r"[^a-z0-9]+", name.lower())))


def skipped(folder: str) -> bool:
    return folder.lower().startswith(SKIP_PREFIXES) or has_skip_word(folder)


def deployment_evidence(root: Path) -> list[str]:
    found = [p.name for p in sorted(root.iterdir())
             if p.is_file() and p.name.lower() in DEPLOY_FILES]

    def walk(folder: Path, depth: int) -> None:
        for p in sorted(folder.iterdir()):
            if p.is_symlink():
                continue
            if p.is_file() and p.suffix == ".py" and not has_skip_word(p.stem):
                text = p.read_text(encoding="utf-8", errors="replace")
                if web_entry_point(text):
                    found.append(str(p.relative_to(root)))
            elif p.is_dir() and depth < ENTRY_DEPTH and not skipped(p.name):
                walk(p, depth + 1)

    walk(root, 0)
    return found


def classify(full_name: str, description: str, root: Path) -> dict[str, object]:
    readme = find_readme(root)
    lead, headings = read_readme(readme) if readme else ("", [])
    words = tokens(description) + tokens(lead)

    name = tokens(full_name.split("/")[-1])
    hits = [*find(name, NOT_APPLICATION), *find(words, NOT_APPLICATION),
            *(" ".join(p) for p in NOT_APPLICATION_PHRASES if contains(words, p))]
    if hits:
        return result("excluded", "2.1", "not an application", hits, lead)

    raw = readme.read_text(encoding="utf-8", errors="replace") if readme else ""
    if pip_installs_itself(raw, full_name.split("/")[-1]):
        return result("excluded", "2.2", "not an application", ["installs its own name"], lead)
    if "INSTALLED_APPS" in raw:
        return result("excluded", "2.2", "not an application", ["INSTALLED_APPS"], lead)

    evidence = deployment_evidence(root)
    if evidence:
        return result("included", "2.3", None, evidence, lead)
    return result("excluded", "2.4", "ambiguous application status", [], lead)


def contains(words: list[str], phrase: tuple[str, ...]) -> bool:
    n = len(phrase)
    return any(tuple(words[i:i + n]) == phrase for i in range(len(words) - n + 1))


def result(decision: str, step: str, reason: str | None, matched: list[str],
           lead: str) -> dict[str, object]:
    return {"decision": decision, "step": step, "reason": reason, "matched": matched,
            "lead": lead}


def find_readme(folder: Path) -> Path | None:
    files = {p.name.lower(): p for p in folder.iterdir() if p.is_file()}
    return next((files[n] for n in README_NAMES if n in files), None)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--name", required=True, help="OWNER/REPO")
    parser.add_argument("--description", default="", help="GitHub description, from the search")
    parser.add_argument("--root", type=Path, required=True, help="checkout at the chosen commit")
    args = parser.parse_args()
    print(json.dumps(classify(args.name, args.description or "", args.root), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
