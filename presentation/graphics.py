"""Crops of the project's own synthetic invoices, icons and the Devanagari wordmark. Nothing is retouched.
usage: .venv/bin/python presentation/graphics.py <folder with node_modules/lucide-static>"""
import re, sys
from pathlib import Path
import cv2
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
G, D = ROOT / "presentation/assets/graphics", ROOT / "presentation/assets/diagrams"
IMG = ROOT / "data/generated"


def crop(split, doc, name, x0, y0, x1, y1, scale=2):
    im = cv2.imread(str(IMG / split / "images" / f"{doc}.png"))
    cv2.imwrite(str(G / f"{name}.png"), cv2.resize(im[y0:y1, x0:x1], None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC))


crop("dev", "dev-0000", "cover_invoice", 0, 20, 1270, 720, 1.6)
crop("calib", "calib-0022", "contradiction", 30, 790, 1250, 1130, 1.8)
# (invoice, left edge, top edge) of a 560-pixel-wide window on what is wrong
for name, (doc, x, y) in {"blur": ("calib-0027", 20, 60), "skew": ("calib-0099", 60, 30), "shadow": ("calib-0052", 700, 250), "covered": ("calib-0026", 700, 520),
                          "handwritten": ("calib-0007", 660, 15), "wrong_document": ("calib-0047", 20, 40)}.items():
    im = cv2.imread(str(IMG / "calib/images" / f"{doc}.png")); y = min(y, im.shape[0] - 347); x = min(x, im.shape[1] - 560)
    cv2.imwrite(str(G / f"hard_{name}.png"), im[y:y + 347, x:x + 560])

icons = Path(sys.argv[1]) / "node_modules/lucide-static/icons"
want = {"file-text": "scan", "scan-text": "read", "list-checks": "check", "signpost": "decide", "circle-check": "accept", "user-round-search": "review",
        "circle-slash": "abstain", "clock": "later", "x": "fail", "check": "pass"}
with sync_playwright() as pw:
    b = pw.chromium.launch(); p = b.new_page(viewport={"width": 200, "height": 200}, device_scale_factor=2)
    for src, name in want.items():
        for tone, col in {"dark": "#101815", "green": "#57CB8F", "amber": "#F0B95B", "coral": "#FF9D90", "deep": "#0F5A3C", "red": "#B3261A", "brown": "#8A4B00"}.items():
            svg = re.sub(r'(width|height)="24"', r'\1="200"', (icons / f"{src}.svg").read_text(), count=2)
            p.set_content(f"<style>*{{margin:0}}svg{{display:block;color:{col}}}</style>{svg}"); p.screenshot(path=str(D / f"{name}_{tone}.png"), omit_background=True)
    p.set_content((ROOT / "app/static/site/icon.svg").read_text().replace("<svg ", '<svg width="200" height="200" ').join(["<style>*{margin:0}svg{display:block}</style>", ""]))
    p.screenshot(path=str(G / "logo.png"), omit_background=True)
    font = (ROOT / "app/static/fonts/anek-devanagari.woff2").read_bytes(); import base64
    p = b.new_page(viewport={"width": 500, "height": 160}, device_scale_factor=3)
    p.set_content(f"<style>@font-face{{font-family:A;src:url(data:font/woff2;base64,{base64.b64encode(font).decode()})}}*{{margin:0}}span{{font:500 90px/150px A;color:#9BA8A1}}</style><span>सत्यापन</span>")
    p.evaluate("document.fonts.ready"); p.locator("span").screenshot(path=str(G / "wordmark_hindi.png"), omit_background=True); b.close()
for f in sorted(G.glob("*.png")): print(f.name, cv2.imread(str(f)).shape)
