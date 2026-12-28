"""Turn docs/writeup.html into docs/WRITEUP.pdf (A4). Fails if it is not exactly two pages or if anything overflows.

docs/WRITEUP.md holds the longer text version.
usage: .venv/bin/python scripts/build_writeup.py
"""
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

DOCS = Path(__file__).resolve().parents[1] / "docs"


def main() -> None:
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={"width": 794, "height": 1123})
        page.goto((DOCS / "writeup.html").as_uri())
        page.evaluate("document.fonts.ready")
        # free space above the footer of each page, in pixels
        spare = page.evaluate("""[...document.querySelectorAll('.page')].map(s => {const f = s.querySelector('.foot');
            return Math.round(f.getBoundingClientRect().top - f.previousElementSibling.getBoundingClientRect().bottom)})""")
        over = page.evaluate("[...document.querySelectorAll('.page')].filter(s => s.scrollHeight > s.clientHeight + 1).length")
        page.pdf(path=str(DOCS / "WRITEUP.pdf"), prefer_css_page_size=True, print_background=True, tagged=True)
        b.close()
    print("space above the footers:", spare, "pages overflowing:", over)
    sys.exit(bool(over) or len(spare) != 2)


if __name__ == "__main__":
    main()
