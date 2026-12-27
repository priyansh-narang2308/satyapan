"""Make the submission snapshots (2560x1440). The app screens are photographs of the running app: nothing in them is
changed or drawn, only a headline is added above. usage, with the app on port 8321:
  .venv/bin/python presentation/snapshots.py [name ...]"""
import base64
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "presentation/submission"
APP = "http://localhost:8321"
W, H, SCALE = 1440, 810, 16 / 9
VIEW = {"width": 1376, "height": 672}
font = lambda p: base64.b64encode((ROOT / "presentation/assets/fonts" / p).read_bytes()).decode()
CSS = "".join(f"@font-face{{font-family:Inter;font-weight:{w};src:url(data:font/ttf;base64,{font(p)})}}"
              for w, p in ((400, "Inter-Regular.ttf"), (700, "Inter-Bold.ttf"))) + f"""
*{{box-sizing:border-box;margin:0}}body{{width:{W}px;height:{H}px;background:#F6F2E7;color:#101815;font:400 18px/1.4 Inter;overflow:hidden}}
h1{{position:absolute;left:32px;top:20px;font-size:32px;line-height:1.2;letter-spacing:-.01em}}
p{{position:absolute;left:32px;top:62px;color:#46534D}}
.app{{position:absolute;left:32px;top:106px;width:{VIEW['width']}px;border-radius:12px;box-shadow:0 0 0 1px #0002,0 10px 30px #0002}}
.phone{{position:absolute;top:116px;height:676px;border-radius:26px;box-shadow:0 0 0 7px #101815,0 14px 34px #0003}}
.fig{{position:absolute;left:0;top:0;width:100%;height:100%;object-fit:contain}}"""
# name: (invoice, field to open, colour scheme, what to unfold, headline, line below)
DESK = {
    "01_blurred_scan": ("calib-0027", "total_amount", "light", "", "A blurred total, caught by the invoice itself",
        "Three Patram reads, none of them right. The sums and the amount in words both show it, so a person decides."),
    "02_figures_against_words": ("calib-0022", "total_amount", "light", "", "Read perfectly, and still not safe to accept",
        "Patram read the total correctly. But the figures say ₹6,39,712 and the words say ₹6,48,712."),
    "03_three_answers_agree": ("calib-0273", "buyer_gstin", "light", "", "Three answers agree. All three are wrong.",
        "Patram read the letter O as a zero every time. The GSTIN's own check digit catches it."),
    "04_planted_instruction": ("calib-0036", "total_amount", "light", "", "Text planted to fool an AI is reported, not obeyed",
        "The page tells software to record a total of ₹1.00. The printed total is kept, and the reviewer is warned."),
    "05_covered_value": ("calib-0222", "taxable_value", "light", "", "When a value is covered, Satyapan does not guess",
        "The taxable value is hidden on the page. The field is left empty, with the reason."),
    "06_not_a_tax_invoice": ("calib-0103", "supplier_gstin", "light", "", "A proforma invoice cannot slip through",
        "Every value looks fine, but the title says proforma. Nothing on it can be accepted."),
    "07_line_items": ("calib-0022", None, "dark", "items", "The line-item table, read by Patram",
        "Each row is stored and added up against the taxable value. Dark mode follows the system setting."),
    "16_accepted_by_itself": ("certify2-0070", "supplier_gstin", "light", "", "Five values accepted without a person",
        "An unseen certification invoice with a shadow across it. Patram's answers match, and every check on them passes."),
}


def chrome(p, scheme, view, scale=2, split="calib"):
    page = p.new_context(viewport=view, device_scale_factor=scale, color_scheme=scheme).new_page()
    page.goto(f"{APP}/review")
    page.wait_for_selector("#queue button")
    page.select_option("#split", split)
    page.wait_for_timeout(500)
    page.locator("#show-all").click()
    return page


def desk(page, doc, field, unfold=""):
    page.locator(f'#queue button:has-text("{doc}")').click()
    page.wait_for_load_state("networkidle")
    page.wait_for_timeout(400)
    if field:
        row = page.locator(f'[data-f="{field}"]')
        if row.get_attribute("aria-expanded") != "true":
            row.click()
        page.wait_for_timeout(300)
        if doc == "calib-0036":     # here the warning at the top is the point
            page.evaluate("document.querySelector('.fields').scrollTop = 0")
        else:
            page.evaluate("""f => { const e = document.querySelector(`[data-f="${f}"]`), c = document.querySelector('.fields');
                c.scrollTop += e.getBoundingClientRect().top - c.getBoundingClientRect().top - 90; }""", field)
    if unfold:
        page.evaluate("""() => { const e = document.querySelector('#items'); e.open = true;
            const c = document.querySelector('.fields');
            c.scrollTop += e.getBoundingClientRect().top - c.getBoundingClientRect().top - 120; }""")
    page.evaluate("document.activeElement?.blur()")
    page.mouse.move(700, 4)
    page.wait_for_timeout(400)
    return page.screenshot()


def frame(b, name, body):
    page = b.new_context(viewport={"width": W, "height": H}, device_scale_factor=SCALE).new_page()
    page.set_content(f"<style>{CSS}</style>{body}")
    page.evaluate("document.fonts.ready.then(() => Promise.all([...document.images].map(i => i.decode())))")
    raw = page.screenshot()
    if len(raw) > 2_900_000:
        raise SystemExit(f"{name} is larger than the 3 MB limit")
    (OUT / f"{name}.png").write_bytes(raw)
    print(name, len(raw) // 1024, "KB")


img = lambda raw, cls, style="": f'<img class="{cls}" style="{style}" src="data:image/png;base64,{base64.b64encode(raw).decode()}">'


def main():
    want = set(sys.argv[1:])
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--hide-scrollbars", "--use-gl=angle"])
        name = "00_landing_page"
        if not want or name in want:
            page = b.new_context(viewport={"width": W, "height": H}, device_scale_factor=SCALE).new_page()
            page.goto(APP)
            page.wait_for_selector(".live .plot.ours")
            page.wait_for_timeout(1500)
            page.screenshot(path=OUT / f"{name}.png")
        for name, (doc, field, scheme, unfold, head, sub) in DESK.items():
            if not want or name in want:
                raw = desk(chrome(b, scheme, VIEW, split=doc.rsplit("-", 1)[0]), doc, field, unfold)
                frame(b, name, f"<h1>{head}</h1><p>{sub}</p>{img(raw, 'app')}")
        name = "08_on_a_phone"
        if not want or name in want:
            shots = []
            for doc, field in (("calib-0027", None), ("calib-0027", "total_amount"), ("calib-0273", "buyer_gstin")):
                page = chrome(b, "light", {"width": 390, "height": 844}, 2)
                desk(page, doc, field)
                if field:
                    page.evaluate("f => scrollTo(0, document.querySelector(`[data-f=\"${f}\"]`).getBoundingClientRect().top + scrollY - 130)", field)
                else:
                    page.evaluate("scrollTo(0, 0)")
                page.wait_for_timeout(300)
                shots.append(page.screenshot())
            frame(b, name, "<h1>The same evidence on a phone</h1><p>The invoice, every Patram answer and the failed checks, on a 390-pixel screen.</p>"
                  + "".join(img(s, "phone", f"left:{170 + i * 394}px") for i, s in enumerate(shots)))
        name = "09_what_patram_is_asked"
        if not want or name in want:
            import pypdfium2
            pdf = pypdfium2.PdfDocument(ROOT / "presentation/SATYAPAN_PITCH_DECK.pdf")[4]
            pdf.render(scale=2560 / pdf.get_width()).to_pil().save(OUT / f"{name}.png", optimize=True)
        for name, src in (("10_what_happens_to_one_invoice", "workflow"), ("11_system_architecture", "architecture"),
                          ("12_how_a_field_is_decided", "decision"), ("13_how_it_is_tested", "evaluation"),
                          ("14_results_400_unseen_invoices", "results"), ("15_safety_against_coverage", "tradeoff")):
            if not want or name in want:
                frame(b, name, img((ROOT / f"docs/images/{src}.png").read_bytes(), "fig"))
        b.close()


if __name__ == "__main__":
    main()
