"""Film assets made from the project's own synthetic data:
clean.png      calib-0027 rendered again by the generator's template, before the blur was added
blurred.png    the blurred image Patram was given
sheet.jpg      thumbnails of all 300 calibration invoices, 25 across; sheet.json says what is unusual about each
sheet400.jpg   the same wall for the 400 invoices of the second certification"""
import json, sys
from datetime import date
from decimal import Decimal
from pathlib import Path
import cv2, numpy as np
from playwright.sync_api import sync_playwright
ROOT = Path(__file__).resolve().parents[2]; sys.path[:0] = [str(ROOT / "src")]
from satyapan.datagen.invoice import Invoice, LineItem
from satyapan.datagen.templates import render_html
out = ROOT / "demo" / "assets"; out.mkdir(exist_ok=True)
recs = [json.loads(l) for l in open(ROOT / "data/manifests/calib.jsonl")]
r = next(x for x in recs if x["doc_id"] == "calib-0027")
items = [LineItem(i["description"], i["hsn"], Decimal(i["qty"]), i["unit"], Decimal(i["rate"]), Decimal(i["gst_rate"])) for i in r["items"]]
keep = {k: r[k] for k in Invoice.__dataclass_fields__ if k in r and k not in ("items", "invoice_date", "printed")}
inv = Invoice(**keep, items=items, invoice_date=date.fromisoformat(r["invoice_date"]), printed={k: Decimal(v) if k != "amount_in_words" else v for k, v in r["printed"].items()})
with sync_playwright() as pw:
    b = pw.chromium.launch(); pg = b.new_page(device_scale_factor=4.8, viewport={"width": 860, "height": 600})
    pg.set_content(render_html(inv), wait_until="load"); pg.locator("body").screenshot(path=str(out / "clean.png")); b.close()
blur = cv2.imread(str(ROOT / r["image"])); cv2.imwrite(str(out / "blurred.png"), blur)
print("clean", cv2.imread(str(out / "clean.png")).shape, "blurred", blur.shape)
W, H, C = 150, 104, 25
for name, wall in (("sheet", recs), ("sheet400", [json.loads(l) for l in open(ROOT / "data/manifests/certify2.jsonl")])):
    sheet = np.full((H * (len(wall) // C), W * C, 3), 14, np.uint8)
    for n, x in enumerate(wall):
        im = cv2.imread(str(ROOT / x["image"])); h, w = im.shape[:2]; s = (W - 8) / w; im = cv2.resize(im, (W - 8, max(1, round(h * s))), interpolation=cv2.INTER_AREA)[:H - 8]
        y0, x0 = n // C * H + 4, n % C * W + 4; sheet[y0:y0 + H - 8, x0:x0 + W - 8] = 255; sheet[y0:y0 + im.shape[0], x0:x0 + im.shape[1]] = im
    cv2.imwrite(str(out / f"{name}.jpg"), sheet, [cv2.IMWRITE_JPEG_QUALITY, 88])
(out / "sheet.json").write_text(json.dumps([[x["scenario"], x["degradation"]["kind"]] for x in recs]))
