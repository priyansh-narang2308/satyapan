"""Pictures of the landing scene's first view, shown while the 3D scene loads, so that nothing jumps when it starts.

usage: python scripts/build_posters.py   (needs the app on port 8321; run again after changing app/web/scene.js)
"""
import io
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

OUT = Path(__file__).resolve().parents[1] / "app/static/site"
# The scene frames itself by the shape of the window, so there is one picture for each range of shapes in landing.html.
VIEWS = {"wide": (1470, 700), "desktop": (1440, 800), "laptop": (1400, 900), "square": (1200, 920), "tablet": (768, 1024), "phone": (390, 844)}
ALONE = "html,body{background:transparent!important}.bar,.steps,.still,main>:not(.story){visibility:hidden!important}"

if __name__ == "__main__":
    with sync_playwright() as p:
        b = p.chromium.launch(args=["--use-gl=angle"])
        for name, (w, h) in VIEWS.items():
            page = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=2, bypass_csp=True).new_page()
            page.goto("http://localhost:8321/")
            page.wait_for_selector(".live")
            page.add_style_tag(content=ALONE)
            page.wait_for_timeout(1200)
            im = Image.open(io.BytesIO(page.screenshot(omit_background=True)))
            im.resize((round(w * 1.5), round(h * 1.5)), Image.LANCZOS).save(OUT / f"poster-{name}.webp", quality=82, method=6)
            print(name, (OUT / f"poster-{name}.webp").stat().st_size // 1000, "KB")
        b.close()
