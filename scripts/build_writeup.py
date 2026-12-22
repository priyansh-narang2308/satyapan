"""Turn docs/WRITEUP.md into docs/WRITEUP.pdf (A4) and fail if it is longer than two pages.

usage: uv run --no-project --with markdown --with playwright==1.66.1 --with pypdfium2 python scripts/build_writeup.py
"""
import sys
from pathlib import Path

import markdown
import pypdfium2
from playwright.sync_api import sync_playwright

DOCS = Path(__file__).resolve().parents[1] / "docs"
CSS = """
@page { size: A4; margin: 14mm 16mm }
body { font: 9.4pt/1.36 "Helvetica Neue", Arial, sans-serif; color: #1a1d21; margin: 0 }
h1 { font-size: 17pt; line-height: 1.15; margin: 0 0 3pt }
h2 { font-size: 11.5pt; margin: 9pt 0 3pt; break-after: avoid }
p { margin: 0 0 5pt } ol, ul { margin: 0 0 5pt; padding-left: 15pt } li { margin-bottom: 2pt }
blockquote { margin: 5pt 0; padding: 5pt 8pt; background: #fbf0d5; border-radius: 3pt } blockquote p { margin: 0 }
p:has(+ table) { break-after: avoid }
table { border-collapse: collapse; width: 100%; margin: 4pt 0 6pt; font-size: 8.8pt; break-inside: avoid }
th, td { text-align: left; padding: 2.4pt 6pt; border-bottom: .6pt solid #c9ced6 } th { border-bottom-color: #1a1d21 }
code { font: 8.6pt Menlo, monospace }
"""


def main() -> None:
    body = markdown.markdown((DOCS / "WRITEUP.md").read_text(), extensions=["tables"])
    out = DOCS / "WRITEUP.pdf"
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page()
        page.set_content(f"<!doctype html><html lang=en><title>Satyapan write-up</title><style>{CSS}</style>{body}")
        page.pdf(path=str(out), prefer_css_page_size=True, print_background=True)
        b.close()
    n = len(pypdfium2.PdfDocument(out))
    print(f"{out.name}: {n} pages")
    sys.exit(n > 2)


if __name__ == "__main__":
    main()
