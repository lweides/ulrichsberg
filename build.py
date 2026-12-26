"""Build monitor.html, index.html and druck.html in dist/ from data/ and results/.

Used by the GitHub Action and, on the laptop, by input.py after every save.
"""

import json
import sys
import time
from datetime import date
from pathlib import Path

from tournament import DataError, load_all, read_json, write_text

ROOT = Path(__file__).resolve().parent


def build(root=ROOT):
    """Write all pages and return the warnings. Raises DataError before writing anything."""
    root = Path(root)
    site = read_json(root / "data" / "site.json", root)
    if not isinstance(site, dict) or not isinstance(site.get("title"), str):
        raise DataError('data/site.json: "title" muss ein Text sein.')
    notes = site.get("court_notes", {})
    if not isinstance(notes, dict) or not all(
            key.isdigit() and isinstance(note, str) for key, note in notes.items()):
        raise DataError('data/site.json: "court_notes" muss so aussehen: {"4": "andere Halle"}.')
    try:
        day = site.get("date") and date.fromisoformat(site["date"]).isoformat()
    except (TypeError, ValueError):
        raise DataError('data/site.json: "date" muss so aussehen: "2027-06-19".')
    competitions = load_all(root)
    page = {
        "title": site["title"], "date": day, "court_notes": notes, "updated": int(time.time() * 1000),
        "rules": {c.key: c.rules for c in competitions}, "competitions": [c.to_page() for c in competitions],
    }
    # "<" is escaped so that no team name can end the script block.
    data = json.dumps(page, ensure_ascii=False).replace("<", "\\u003c")
    css = (root / "assets" / "style.css").read_text(encoding="utf-8")
    common = (root / "templates" / "common.js").read_text(encoding="utf-8")
    qr = (root / "assets" / "qr.svg").read_text(encoding="utf-8")
    for name in ("monitor.html", "index.html", "druck.html"):
        html = (root / "templates" / name).read_text(encoding="utf-8")
        for marker, value in (("/*CSS*/", css), ("/*COMMON*/", common), ("<!--QR-->", qr),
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
    print("Seiten gebaut: dist/monitor.html, dist/index.html und dist/druck.html")
    return 0


if __name__ == "__main__":
    sys.exit(main())
