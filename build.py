"""Build dist/monitor.html and dist/index.html from data/ and results/.

Used by the GitHub Action and, on the laptop, by input.py after every save.
"""

import json
import sys
import time
from pathlib import Path

from tournament import DataError, load_all, read_json, write_text

ROOT = Path(__file__).resolve().parent


def build(root=ROOT):
    """Write both pages and return the warnings. Raises DataError before writing anything."""
    root = Path(root)
    site = read_json(root / "data" / "site.json", root)
    if not isinstance(site, dict) or not isinstance(site.get("title"), str):
        raise DataError('data/site.json: "title" muss ein Text sein.')
    competitions = load_all(root)
    page = {
        "title": site["title"], "updated": int(time.time() * 1000),
        "competitions": [c.to_page() for c in competitions],
    }
    # "<" is escaped so that no team name can end the script block.
    data = json.dumps(page, ensure_ascii=False).replace("<", "\\u003c")
    css = (root / "assets" / "style.css").read_text(encoding="utf-8")
    common = (root / "templates" / "common.js").read_text(encoding="utf-8")
    for name in ("monitor.html", "index.html"):
        html = (root / "templates" / name).read_text(encoding="utf-8")
        for marker, value in (("/*CSS*/", css), ("/*COMMON*/", common),
                              ("/*DATA*/", data)):
            html = html.replace(marker, value)
        write_text(root / "dist" / name, html)
    return [warning for c in competitions for warning in c.warnings]


def use_utf8():
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8", errors="replace")


def main():
    use_utf8()
    try:
        warnings = build()
    except DataError as error:
        print("Fehler in den Dateien, die Seiten wurden nicht neu gebaut:")
        for problem in error.problems:
            print(f"  - {problem}")
        return 1
    for warning in warnings:
        print(f"Warnung: {warning}")
    print("Seiten gebaut: dist/monitor.html und dist/index.html")
    return 0


if __name__ == "__main__":
    sys.exit(main())
