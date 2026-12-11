"""Render docs/ the way GitHub Pages does, for a local look before pushing.

Ruby and Jekyll are not needed. The script copies docs/ to a preview folder, converts each
Markdown page that has front matter through docs/_layouts/default.html, and can serve the
result. It is an approximation of the Pages build, good enough to check layout and links:

    .venv\\Scripts\\python.exe scripts/preview_site.py --out _site_preview --serve 8000

Needs the `markdown` package (pip install markdown); it is not a build dependency.
"""
from __future__ import annotations

import argparse
import functools
import http.server
import re
import shutil
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"


def render(out: Path) -> None:
    import markdown

    cfg = yaml.safe_load((DOCS / "_config.yml").read_text(encoding="utf-8"))
    layout = (DOCS / "_layouts/default.html").read_text(encoding="utf-8")
    excluded = set(cfg.get("exclude", []))
    # Empty the folder rather than remove it: a server may be running from it.
    out.mkdir(parents=True, exist_ok=True)
    for child in out.iterdir():
        shutil.rmtree(child) if child.is_dir() else child.unlink()
    for src in DOCS.rglob("*"):
        rel = src.relative_to(DOCS)
        if src.is_dir() or any(part.startswith("_") for part in rel.parts) or rel.as_posix() in excluded:
            continue
        dst = out / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        text = src.read_text(encoding="utf-8") if src.suffix == ".md" else ""
        m = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
        if not m:
            shutil.copy2(src, dst)
            continue
        page = yaml.safe_load(m.group(1)) or {}
        body = re.sub(r"\]\(([^)#:]+)\.md(#[^)]*)?\)", r"](\1.html\2)", m.group(2))
        content = markdown.markdown(body, extensions=["tables", "fenced_code", "toc"])
        html = (layout.replace("{{ page.title }}", str(page.get("title", "")))
                .replace("{{ page.description | default: site.description }}",
                         str(page.get("description") or cfg.get("description", "")).strip())
                .replace("{{ content }}", content))
        dst.with_suffix(".html").write_text(html, encoding="utf-8")
    print("rendered", out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=str(ROOT / "_site_preview"))
    ap.add_argument("--serve", type=int, metavar="PORT", help="serve the preview on this port")
    args = ap.parse_args()
    out = Path(args.out).resolve()
    render(out)
    if args.serve:
        handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(out))
        print(f"http://localhost:{args.serve}/  (Ctrl+C to stop)")
        http.server.ThreadingHTTPServer(("127.0.0.1", args.serve), handler).serve_forever()


if __name__ == "__main__":
    main()
