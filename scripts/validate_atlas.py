#!/usr/bin/env python3
"""Offline safeguards for the Music Archives Italia fourteen-artist hub."""
import json
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, unquote

ROOT = Path(__file__).resolve().parents[1]
ARTISTS = 14

class Hrefs(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
    def handle_starttag(self, tag, attrs):
        if tag in ("a", "link", "script"):
            att = dict(attrs)
            ref = att.get("href") or att.get("src")
            if ref:
                self.links.append(ref)

def check_links(page):
    parser = Hrefs()
    parser.feed(page.read_text(encoding="utf-8"))
    missing = []
    for ref in parser.links:
        parsed = urlsplit(ref)
        if parsed.scheme or parsed.netloc or ref.startswith(("#", "mailto:", "tel:")):
            continue
        link_path = unquote(parsed.path)
        if link_path.startswith("/music-archives-italia/"):
            link_path = "/" + link_path.removeprefix("/music-archives-italia/")
        dest = ((ROOT / link_path.lstrip("/")) if link_path.startswith("/") else (page.parent / link_path)).resolve()
        if not dest.is_relative_to(ROOT.resolve()):
            missing.append(f"outside repository: {ref}")
            continue
        if dest.is_dir() or ref.endswith("/"):
            dest /= "index.html"
        if not dest.is_file():
            missing.append(f"missing target {ref}")
    return missing

def main():
    data = json.loads((ROOT / "data/ecosistema-v20.json").read_text(encoding="utf-8"))
    projects = data["projects"]
    assert len(projects) == ARTISTS, "Unexpected artist count"
    assert len({a["portal_directory"] for a in projects}) == ARTISTS, "Duplicate directory"
    assert sum(a["independent_repository"] is not None for a in projects) == 7
    assert all(a["asset_migration_permitted"] is False for a in projects)
    missing = []
    for p in projects:
        if not (ROOT / p["portal_directory"] / "index.html").is_file():
            missing.append(f"missing portal: {p['portal_directory']}")
    for path in ("atlante/index.html", "index.html", "archivi/index.html"):
        missing.extend(f"{path}: {msg}" for msg in check_links(ROOT / path))
    home = (ROOT / "index.html").read_text(encoding="utf-8")
    assert 'href="atlante/"' in home, "Homepage has no atlas navigation"
    app = (ROOT / "assets/site.js").read_text(encoding="utf-8")
    styles = (ROOT / "assets/editorial.css").read_text(encoding="utf-8")
    assert "assets/home.css" in home and ".archive-visual img" in home, "Homepage is missing dedicated styles or image fallback"
    assert "/music-archives-italia/assets/site.js" in (ROOT / "atlante/index.html").read_text(encoding="utf-8"), "Atlas has no shared interactions"
    assert "mai-theme" in app and "archive-search" in app and "metaKey" in app, "Shared interactions are incomplete"
    assert 'data-theme="light"' in styles and "prefers-reduced-motion" in styles, "Theme or motion accessibility styles are missing"
    atlas = (ROOT / "atlante/index.html").read_text(encoding="utf-8")
    assert atlas.count('class="artist-card"') == ARTISTS
    stream_data = json.loads((ROOT / "data/streaming.json").read_text(encoding="utf-8"))
    assert len(stream_data["artists"]) == 10, "Expected ten existing embedded-player profiles"
    for slug in ("laura-branigan-italia", "sarah-brightman-italia", "informatik-italia"):
        for page in (ROOT / slug).rglob("*.html"):
            # catalogo.html is generated only in the deployment artifact.
            missing.extend(f"{slug}/{page.name}: {msg}" for msg in check_links(page) if msg != "missing target catalogo.html")
    assert all((ROOT / slug / "favicon.svg").is_file() for slug in stream_data["artists"]), "Missing artist favicon"
    for slug in stream_data["artists"]:
        page = (ROOT / slug / "index.html").read_text(encoding="utf-8")
        assert page.count("class=\"load-player\"") == 2, f"Expected artist and album players in {slug}"
        assert "site.js" in page, f"Missing shared interactions in {slug}"
    workflow = (ROOT / ".github/workflows/deploy-pages.yml").read_text(encoding="utf-8")
    for dirname in [p["portal_directory"] for p in projects] + ["atlante", "data"]:
        if f"'{dirname}'" not in workflow and f"'{dirname}/**'" not in workflow:
            missing.append(f"workflow does not include {dirname}")
    if missing:
        raise SystemExit("\n".join(missing))
    print("PASS: fourteen archive directories, links, manifest, homepage and deploy overlay.")

if __name__ == "__main__":
    main()
