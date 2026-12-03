#!/usr/bin/env python3
"""Render the repository's bilingual guides without a runtime network dependency."""
from __future__ import annotations

import argparse
import base64
import hashlib
import html
import json
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit, urlunsplit


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def guide_sources(root):
    root = Path(root)
    paths = [root / "README.md", root / "README.de.md", root / "AGENTS.md", root / "AGENTS.de.md"]
    paths += sorted((root / "docs").rglob("*.md"))
    paths += sorted((root / "catalogs").rglob("*.md"))
    output, used = [], set()
    for path in paths:
        if not path.is_file() or path.is_symlink():
            continue
        relative = path.relative_to(root).as_posix()
        name = path.name[:-3] + ".html"
        if relative.startswith("catalogs/"):
            name = "CONTENT" + (".de" if path.name.endswith(".de.md") else "") + ".html"
        if relative.startswith("docs/maintainers/"):
            name = ("COMPONENT_ADMIN" + (".de" if path.name.endswith(".de.md") else "") + ".html"
                    if path.name.startswith("COMPONENT_UPDATES") else "MAINTAINER_" + name)
        if name in used:
            raise ValueError(f"Duplicate offline guide filename: {relative}")
        used.add(name)
        output.append((relative, name, "de" if path.name.endswith(".de.md") else "en"))
    return output


def page(body, *, title, language="en", download=False):
    suffix = ".de" if language == "de" else ""
    home = ("<a href=\"../index" + suffix + ".html\">Download</a> · ") if download else ""
    return ("<!doctype html><html lang=\"" + language + "\"><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
            "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; img-src data:; style-src 'unsafe-inline'; base-uri 'none'\">"
            "<title>" + html.escape(title) + " · OfflineWerk</title><style>"
            "body{max-width:70rem;margin:2rem auto;padding:0 1.4rem;font:18px/1.6 system-ui,sans-serif;color:#142d32;background:#f7faf9}"
            "a{color:#006d71}nav{border-bottom:1px solid #aac5c5;padding-bottom:1rem}pre{overflow:auto;padding:1rem;background:#e6eeee}"
            "code{font-size:.9em}table{border-collapse:collapse;display:block;overflow:auto}td,th{padding:.5rem;border:1px solid #aac5c5}"
            "img{max-width:100%;height:auto}h1,h2,h3{line-height:1.25}h2{margin-top:2rem}footer{margin-top:3rem;font-size:.85em}"
            "</style><nav>" + home + "<a href=\"README" + suffix + ".html\">OfflineWerk</a> · "
            "<a href=\"INSTALL" + suffix + ".html\">" + ("Installation" if language == "de" else "Install") + "</a> · "
            "<a href=\"CONTENT" + suffix + ".html\">" + ("Inhalte" if language == "de" else "Content") + "</a></nav><main>"
            + body + "</main></html>\n")


def field_book(root, language):
    """Build the disk-independent reading copy from the exact four shipped packs."""
    escape = html.escape
    def text(value):
        return escape(value[language])

    pictures = root / "src/offlinewerk/static/field"
    art = json.loads((root / "src/offlinewerk/field-scenes.json").read_bytes())
    def figure(path, caption):
        data = base64.b64encode(path.read_bytes()).decode("ascii")
        return f'<figure><img loading="lazy" src="data:image/jpeg;base64,{data}" alt="{escape(caption, quote=True)}"><figcaption>{escape(caption)}</figcaption></figure>'

    output = []
    for stem in ("preparedness-basics", "outdoors-basics", "repair-basics", "nature-europe"):
        pack = json.loads((root / "catalogs/instructions" / (stem + ".json")).read_bytes())
        if pack["safety_class"] != "nonclinical":
            raise ValueError("Only nonclinical bundled editions belong in the static fieldbook.")
        output.append("<h2>" + text(pack["title"]) + "</h2><p>" + text(pack["summary"]) + "</p>")
        output.append("<ul>" + "".join(f'<li><a href="#{escape(item["id"], quote=True)}">{text(item["title"])}</a></li>' for item in pack["lessons"]) + "</ul>")
        refs = {item["id"]: item for item in pack["references"]}
        for lesson in pack["lessons"]:
            output.append(f'<section id="{escape(lesson["id"], quote=True)}"><h3>{text(lesson["title"])}</h3>')
            output.append("<p>" + text(lesson["summary"]) + "</p><p><strong>" + text(lesson["safety"]) + "</strong></p>")
            items = lesson["supplies"]
            if items:
                output.append("<ul>" + "".join("<li>" + text(i["text"]) + "</li>" for i in items) + "</ul>")
            identity = lesson["illustration_id"]
            output.append(figure(pictures / (identity + ".jpg"), lesson["title"][language]))
            plate = art[identity].get("plate")
            if plate:
                output.append(figure(pictures / ("plate-" + plate["id"] + ".jpg"), plate["caption"][language] + " · Edward Step (1895)"))
            output.append("<ol>" + "".join("<li><strong>" + text(row["title"]) + "</strong><p>" + text(row["text"]) + "</p></li>" for row in lesson["steps"]) + "</ol>")
            for item in lesson["checklist"]:
                output.append("<p>☐ " + text(item["text"]) + "</p>")
            for question in lesson["questions"]:
                answer = next(option for option in question["options"] if option["id"] == question["answer"])
                output.append("<details><summary>" + text(question["prompt"]) + "</summary><p>" + text(answer["text"]) + " " + text(question["explanation"]) + "</p></details>")
            output.append("<p>" + escape(pack["version"]) + " · " + text(pack["review"]["note"]) + "</p>")
            output.append("<ul>" + "".join('<li><a href="' + escape(refs[key]["url"], quote=True) + '">' + text(refs[key]["title"]) + "</a> · " + escape(refs[key]["checked_at"]) + "</li>" for key in lesson["references"]) + "</ul></section>")
    return "".join(output)


def render(root, output, *, download=False):
    import markdown
    root, output = Path(root).resolve(), Path(output)
    output.mkdir(parents=True, exist_ok=True)
    sources = guide_sources(root)
    destinations = {(root / relative).resolve(): name for relative, name, _ in sources}
    references = {}

    def reference(path, language):
        if path not in references:
            name = "SOURCE_" + re.sub(r"[^A-Za-z0-9._-]", "_", path.name) + "_" + hashlib.sha256(str(path.relative_to(root)).encode()).hexdigest()[:12] + ".html"
            references[path] = name
        return references[path].replace(".html", ".de.html") if language == "de" else references[path]

    for relative, name, language in sources:
        source = root / relative

        def rewrite_link(match):
            attribute, address = match.group(1), html.unescape(match.group(2))
            url = urlsplit(address)
            if url.scheme or url.netloc or not url.path:
                return match.group(0)
            candidate = source.parent / unquote(url.path)
            if any(path.is_symlink() for path in (candidate, *candidate.parents)):
                raise ValueError(f"Offline guide references a symbolic link: {relative}: {address}")
            destination = candidate.resolve()
            if not destination.is_relative_to(root) or not destination.exists():
                raise ValueError(f"Offline guide references missing content: {relative}: {address}")
            if attribute.strip().startswith("src"):
                mime = {".svg": "image/svg+xml", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}.get(destination.suffix)
                if mime is None or not destination.is_file() or destination.stat().st_size > 8 * 1024 * 1024:
                    raise ValueError(f"Unsupported offline guide image: {relative}: {address}")
                address = "data:" + mime + ";base64," + base64.b64encode(destination.read_bytes()).decode()
            else:
                address = urlunsplit(("", "", destinations.get(destination) or reference(destination, language), "", url.fragment))
            return attribute + html.escape(address, quote=True) + '"'

        body = markdown.markdown(source.read_text(encoding="utf-8"), extensions=["tables", "fenced_code", "toc"],
                                 extension_configs={"toc": {"slugify": lambda value, _: re.sub(r"[^\w -]", "", value.lower()).replace(" ", "-")}})
        body = re.sub(r'(\b(?:href|src)=")([^"]*)"', rewrite_link, body)
        if relative in ("docs/FIELD_GUIDES.md", "docs/FIELD_GUIDES.de.md"):
            body += field_book(root, language)
        (output / name).write_text(page(body, title=source.stem, language=language, download=download), encoding="utf-8")
    # Referenced build policies/scripts are displayed as escaped text, never
    # executable assets. This keeps local links usable through a HTML-only help
    # endpoint as well as file://, with no arbitrary source-file server route.
    for source, name in references.items():
        if source.is_dir():
            text = "\n".join(path.name + ("/" if path.is_dir() else "") for path in sorted(source.iterdir()) if not path.name.startswith("."))
        elif source.stat().st_size <= 16 * 1024 * 1024:
            text = source.read_text(encoding="utf-8", errors="replace")
        else:
            raise ValueError("Referenced guide source is too large.")
        for language in ("en", "de"):
            own_name = name.replace(".html", ".de.html") if language == "de" else name
            other = name if language == "de" else name.replace(".html", ".de.html")
            switch = ('<a href="' + other + '">English</a> | Deutsch' if language == "de" else
                      'English | <a href="' + other + '">Deutsch</a>')
            body = "<h1>" + html.escape(source.relative_to(root).as_posix()) + "</h1><p>" + switch + "</p><pre>" + html.escape(text) + "</pre>"
            (output / own_name).write_text(page(body, title=source.name, language=language, download=download), encoding="utf-8")
    inventory = {"schema_version": 1, "runtime_network_required": False,
                 "guides": [{"source": relative, "file": name, "language": language, "source_sha256": sha256(root / relative)} for relative, name, language in sources],
                 "html_files": [{"file": path.name, "sha256": sha256(path)} for path in sorted(output.glob("*.html"))]}
    (output / "guide-index.json").write_text(json.dumps(inventory, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return inventory


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args(argv)
    render(args.source_root, args.output, download=args.download)


if __name__ == "__main__":
    main()
