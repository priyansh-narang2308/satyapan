"""Draw the README images. Chart numbers come from presentation/metrics.json, which presentation/metrics.py computes from
the stored evidence. usage: .venv/bin/python docs/images/build.py [name ...]"""
import base64
import html
import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
W = 1200
FONTS = {("Inter", 400): "presentation/assets/fonts/Inter-Regular.ttf", ("Inter", 700): "presentation/assets/fonts/Inter-Bold.ttf",
         ("Mono", 400): "app/static/fonts/jetbrains-mono.woff2"}
INK, QUIET, LINE = "#101815", "#55625C", "#7C8A83"
TONES = {  # background, border, title colour
    "card": ("#FFFFFF", "#CFD3C8", INK), "patram": ("#E2F1E8", "#6FB592", "#0F5A3C"), "dark": ("#101815", "#101815", "#F6F2E7"),
    "accept": ("#0F5A3C", "#0F5A3C", "#FFFFFF"), "review": ("#FCEBC8", "#C98A2B", "#6E3C00"), "abstain": ("#E7E8E2", "#8B958F", INK),
    "pink": ("#F9C3CF", "#E79BAC", INK), "yellow": ("#FAE08A", "#DDBB4C", INK), "blue": ("#B9D8F5", "#86B4DD", INK)}
CSS = "".join(f"@font-face{{font-family:{n};font-weight:{w};src:url(data:font/x;base64,"
              f"{base64.b64encode((ROOT / p).read_bytes()).decode()})}}" for (n, w), p in FONTS.items()) + f"""
*{{box-sizing:border-box;margin:0}}body{{width:{W}px;background:#F6F2E7;color:{INK};font:400 17px/1.4 Inter}}
#c{{position:relative;width:{W}px;overflow:hidden}}#c>*{{position:absolute}}svg{{left:0;top:0}}
.b{{border:1.5px solid;border-radius:10px;padding:14px 18px;display:flex;flex-direction:column;justify-content:center}}
.b b{{font-size:19px;line-height:1.3}}.b p{{margin-top:4px}}.b code{{font:400 14.5px/1.4 Mono;margin-top:8px;color:{QUIET}}}
.mid{{text-align:center;align-items:center}}.band{{border-radius:14px;background:#ECE7D8}}
.t{{font-size:17px}}.h{{font-weight:700;font-size:30px;line-height:1.2}}.s{{color:{QUIET}}}"""


class Canvas:
    def __init__(self, height, title, sub):
        self.h, self.nodes, self.paths = height, [], []
        self.text(48, 36, W - 96, title, "h")
        self.text(48, 78, W - 96, sub, "s")

    def text(self, x, y, w, s, cls="", style=""):
        self.nodes.append(f'<div class="t {cls}" style="left:{x}px;top:{y}px;width:{w}px;{style}">{html.escape(s)}</div>')

    def box(self, x, y, w, h, title, body="", tone="card", code="", mid=False):
        bg, bd, tc = TONES[tone]
        light = "color:#DCE8E1" if tone in ("dark", "accept") else ""
        self.nodes.append(f'<div class="b {"mid" if mid else ""}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;background:{bg};'
                          f'border-color:{bd}"><b style="color:{tc}">{html.escape(title)}</b>'
                          + (f'<p style="{light}">{html.escape(body)}</p>' if body else "")
                          + (f"<code>{html.escape(code)}</code>" if code else "") + "</div>")

    def band(self, y, h, name, x=48, w=W - 96):
        self.nodes.append(f'<div class="band" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px"></div>')
        self.text(x + 20, y + 14, w - 40, name, "", f"font-weight:700;color:{QUIET}")

    def arrow(self, *pts, dash=False):
        d = "M" + " L".join(f"{x} {y}" for x, y in pts)
        self.paths.append(f'<path d="{d}" fill="none" stroke="{INK if not dash else LINE}" stroke-width="2" stroke-linejoin="round" '
                          f'{"stroke-dasharray=\'6 5\'" if dash else ""} marker-end="url(#{"q" if dash else "a"})"/>')

    def html(self):
        marks = "".join(f'<marker id="{i}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto">'
                        f'<path d="M0 0L10 5L0 10z" fill="{c}"/></marker>' for i, c in (("a", INK), ("q", LINE)))
        return (f'<style>{CSS}</style><div id="c" style="height:{self.h}px">{"".join(self.nodes)}'
                f'<svg width="{W}" height="{self.h}"><defs>{marks}</defs>{"".join(self.paths)}</svg></div>')


def architecture():
    c = Canvas(1130, "System architecture", "Patram does all the reading. Ordinary, tested code decides what can be trusted.")
    c.box(330, 126, 540, 72, "Invoice page", "PNG, JPG or one PDF page", mid=True)
    c.arrow((600, 198), (600, 232))

    c.band(234, 252, "1. Reading: Patram 1.5, the only model")
    w, y = 252, 278
    for i, (t, b, tone) in enumerate([("Page questions", "Document type, image quality, printed instructions", "patram"),
                                      ("Whole invoice", "Every field and line item in one JSON answer", "pink"),
                                      ("Field alone", "Each field asked for separately", "yellow"),
                                      ("Enlarged halves", "Only for fields still in doubt", "blue")]):
        c.box(68 + i * (w + 18.6), y, w, 118, t, b, tone)
    c.box(68, 410, 1064, 58, "Every answer is stored, so results can be recomputed without a GPU", tone="card", mid=True)
    c.arrow((600, 486), (600, 520))

    c.band(522, 200, "2. Evidence: ordinary code, no model calls")
    w = 340
    c.box(68, 566, w, 136, "Parse and normalise", "Amounts, dates, GSTINs, states, and every form of \"I don't know\"", code="extract/  validate/")
    c.box(430, 566, w, 136, "Evidence record", "For each field: all answers, their source and what was unsure", code="decide/evidence.py")
    c.box(792, 566, w, 136, "Cross-checks", "11 checks: check digits, sums, tax split, words against figures", code="decide/checks.py")
    c.arrow((408, 634), (428, 634))
    c.arrow((770, 634), (790, 634))
    c.arrow((1132, 634), (1166, 634), (1166, 337), (1134, 337), dash=True)
    c.text(640, 493, 492, "Dashed line: a field still in doubt is read again", "s", "text-align:right")
    c.arrow((600, 722), (600, 756))

    c.band(758, 176, "3. Decision: fixed rules, frozen before certification")
    c.box(68, 802, 380, 112, "Rules for each field", "One failed check or doubt is enough to stop it", "dark", code="")
    for i, (t, b, tone) in enumerate([("ACCEPT", "Backed up", "accept"), ("REVIEW", "A person decides", "review"), ("ABSTAIN", "No reliable value", "abstain")]):
        c.box(504 + i * 212, 802, 204, 112, t, b, tone, mid=True)
    c.arrow((448, 858), (502, 858))
    c.arrow((600, 934), (600, 968))

    c.band(970, 124, "4. Use")
    for i, (t, b) in enumerate([("Review desk", "Local app or online"), ("Command line", "Check your own invoice"), ("Evaluation runner", "Baselines and metrics")]):
        c.box(200 + i * 318, 986, 296, 92, t, b, mid=True)
    return c


def workflow():
    c = Canvas(1010, "What happens to one invoice", "At least 13 questions to Patram, then two more for each field still in doubt.")
    lw, x = 640, 48
    steps = [("1. Open the page", "Record its fingerprint, sharpness and tilt", "card", "No model call"),
             ("2. Look at the page", "What document is it? Is it readable? Does it contain instructions?", "patram", "3 questions"),
             ("3. Read the whole invoice", "All fields and line items together, as JSON", "pink", "1 question"),
             ("4. Read each field alone", "Eight fields, plus the amount in words", "yellow", "9 questions"),
             ("5. Compare and check", "Do the answers agree? Do the figures add up?", "card", "No model call"),
             ("7. Decide, field by field", "Apply the fixed rules", "dark", "No model call")]
    ys = [126, 236, 346, 456, 566, 692]
    for (t, b, tone, note), y in zip(steps, ys):
        c.box(x, y, lw, 86, t, b, tone)
        if y not in (566, 692):
            c.text(x + lw + 24, y + 30, 200, note, "s")
    for a, b in zip(ys, ys[1:]):
        c.arrow((368, a + 86), (368, b - 2))
    c.box(812, 566, 340, 116, "6. Read again, enlarged", "Top and bottom halves at twice the size, 2 questions per field", "blue")
    c.arrow((688, 594), (810, 594))
    c.arrow((812, 640), (690, 640))
    c.text(694, 566, 112, "In doubt", "", "text-align:center;font-weight:700")
    c.text(694, 648, 112, "Once", "s", "text-align:center")
    c.text(384, 660, 300, "Then", "s")
    for i, (t, b, tone) in enumerate([("ACCEPT", "Backed up: no one needs to retype it", "accept"),
                                      ("SEND FOR REVIEW", "A value with a reason to doubt it", "review"),
                                      ("ABSTAIN", "No reliable value on the page", "abstain")]):
        bx = 48 + i * 376
        c.box(bx, 830, 352, 84, t, b, tone, mid=True)
        c.arrow((368, 778), (368, 804), (bx + 176, 804), (bx + 176, 828))
    c.box(424, 940, 728, 46, "A person sees every answer and the reason, then confirms or corrects", mid=True)
    c.arrow((600, 914), (600, 938))
    c.arrow((976, 914), (976, 938))
    return c


def decision():
    c = Canvas(1126, "How a field is decided", "Six questions in order. A field must pass all of them to be accepted.")
    qs = [("Did any answer give a value?", "Best guesses count here, but are never accepted", "ABSTAIN", "No reliable value", "abstain"),
          ("Is the page titled Tax Invoice or Invoice?", "Judged on the printed title", "REVIEW", "Quotation, challan or other document", "review"),
          ("Can the page itself confirm this field?", "GSTINs have a check digit, and amounts appear in sums", "REVIEW", "Invoice number, date, place of supply", "review"),
          ("Do two or more answers agree, with none in doubt?", "Three are needed if the page contains instructions", "REVIEW", "Answers differ, or one was unsure", "review"),
          ("Did every check that could run pass?", "Includes checks shared with another field", "REVIEW", "The page or the reading is wrong", "review"),
          ("For amounts: are the other two free of doubt?", "Taxable value, tax and total are accepted only together", "REVIEW", "One doubtful amount holds all three", "review")]
    for i, (q, sub, out, why, tone) in enumerate(qs):
        y = 126 + i * 126
        c.box(48, y, 620, 92, f"{i + 1}. {q}", sub)
        c.box(792, y, 360, 92, out, why, tone)
        c.arrow((668, y + 46), (790, y + 46))
        c.text(668, y + 18, 112, "No", "", "text-align:center;font-weight:700")
        c.arrow((358, y + 92), (358, y + 124))
        c.text(374, y + 96, 60, "Yes", "", "font-weight:700")
    c.box(48, 882, 620, 80, "ACCEPT", "Every question that applies was answered yes", "accept")
    c.arrow((358, 962), (358, 1000))
    c.box(48, 1002, 1104, 88, "Certification lock", "Until the frozen rules pass on 400 unseen invoices, the app and the command show ACCEPT fields as REVIEW.", "dark")
    return c


def evaluation():
    c = Canvas(690, "How the system is tested", "Rules are chosen on one set of invoices, frozen, and then judged on sets they have never seen.")
    c.box(48, 150, 300, 150, "Development", "150 invoices. Write prompts and rules, and look at mistakes freely.")
    c.box(450, 150, 300, 150, "Calibration", "300 invoices. Choose the decision rules and compare simpler methods.")
    c.box(852, 150, 300, 150, "Freeze", "Prompts, rules and decision code are locked by a hash.", "dark")
    c.arrow((348, 225), (448, 225))
    c.arrow((750, 225), (850, 225))
    c.arrow((1002, 300), (1002, 344))
    c.band(346, 298, "Each set is scored once, with one frozen system")
    for i, (t, n, b, tone) in enumerate([("Certification", "400 invoices per attempt", "First: 2 unsafe, missed the 1% limit. Second, stricter rules: 0 unsafe, passed.", "card"),
                                         ("Held-out layouts", "250 invoices", "Two layouts not used in any earlier set. 1 of 259 accepted values unsafe.", "card"),
                                         ("Stress", "140 invoices", "Difficult cases only, 85% with image damage. 0 unsafe.", "card"),
                                         ("CORD receipts", "100 real receipts", "Real photos of another kind of document. 9 of 163 accepted values unsafe.", "card")]):
        x = 68 + i * 270.6
        c.box(x, 392, 252, 176, t, "", tone)
        c.nodes[-1] = c.nodes[-1].replace("</b>", f'</b><p style="font-weight:700{";color:#fff" if tone == "accept" else ""}">{n}</p>'
                                          f'<p{" style=color:#DCE8E1" if tone == "accept" else ""}>{b}</p>', 1)
    c.text(68, 588, 1064, "What is counted: invoices with at least one wrongly accepted field, with a 95% upper bound.", "", "text-align:center")
    return c


def results():
    m = json.loads((ROOT / "presentation/metrics.json").read_text())
    m = m["second_certification"]
    assert m["documents"] == 400 and m["passed"] and m["systems"]["satyapan"]["unsafe"] == 0
    c = Canvas(560, f'On 400 unseen invoices, unsafe values fall from {m["systems"]["one_read"]["unsafe"]} to 0',
               "Second certification: 2,000 values, both GSTINs and three amounts on each invoice. The rules were frozen beforehand.")
    x0, full = 330, 640
    c.nodes += [f'<div style="left:330px;top:128px;width:16px;height:16px;border-radius:3px;background:#2A8F5F"></div>',
                f'<div style="left:560px;top:128px;width:16px;height:16px;border-radius:3px;background:#B3261A"></div>']
    c.text(354, 124, 200, "Accepted and safe")
    c.text(584, 124, 320, "Accepted but unsafe")
    c.text(990, 124, 162, "Accepted / unsafe", "s", "text-align:right")
    for i, (k, name, sub) in enumerate([("one_read", "One Patram answer", "Its own doubts respected"), ("two_reads", "Two answers agree", "Whole invoice and field alone"),
                                        ("no_checks", "Satyapan, no checks", "Rules without cross-checks"), ("satyapan", "Satyapan", "Rules and cross-checks")]):
        s, y = m["systems"][k], 176 + i * 84
        assert s["of"] == 2000
        ok, bad = (s["accepted"] - s["unsafe"]) / 2000 * full, s["unsafe"] and max(s["unsafe"] / 2000 * full, 5)
        c.text(48, y - 4, 270, name, "", "font-weight:700;font-size:19px")
        c.text(48, y + 22, 270, sub, "s", "font-size:16px")
        c.nodes.append(f'<div style="left:{x0}px;top:{y}px;width:{full}px;height:40px;background:#E6E1D2;border-radius:4px"></div>')
        c.nodes.append(f'<div style="left:{x0}px;top:{y}px;width:{ok:.1f}px;height:40px;background:#2A8F5F;border-radius:{"0 4px 4px 0" if not bad else "0"}"></div>')
        if bad:
            c.nodes.append(f'<div style="left:{x0 + ok + 2:.1f}px;top:{y}px;width:{bad - 2:.1f}px;height:40px;background:#B3261A;border-radius:0 4px 4px 0"></div>')
        c.text(990, y + 7, 162, f'{s["accepted"]:,} / {s["unsafe"]}', "", "text-align:right;font-weight:700;font-size:20px")
    c.text(48, 510, 1104, "Unsafe: the value is wrong, or the invoice needed a person. Full bar width: 2,000 values. The target was no unsafe value. An earlier attempt with looser rules let 2 through.", "s", "font-size:16px")
    return c



def tradeoff():
    m = json.loads((ROOT / "presentation/metrics.json").read_text())["second_certification"]
    s, share = m["systems"], lambda k: int(m["systems"][k]["accepted"] / 20 + .5)
    assert m["documents"] == 400 and all(x["of"] == 2000 for x in s.values()) and s["satyapan"]["unsafe"] == 0
    c = Canvas(720, "More automation from Patram alone means more unsafe values",
               "Second certification, 400 unseen invoices. 2,000 values in the five fields Satyapan may accept. Lower and further right is better.")
    X, Y = lambda n: 130 + n / 2000 * 960, lambda u: 590 - u / 350 * 440
    line = " ".join(f"{X(a):.1f},{Y(u):.1f}" for a, u in [(0, 0), *m["confidence_curve"], (s["one_read"]["accepted"], s["one_read"]["unsafe"])])
    grid = "".join(f'<line x1="130" x2="1090" y1="{Y(u)}" y2="{Y(u)}" stroke="#D8D2C1" stroke-width="{2 if u == 0 else 1}"/>' for u in range(0, 351, 50))
    dots = "".join(f'<circle cx="{X(s[k]["accepted"]):.1f}" cy="{Y(s[k]["unsafe"]):.1f}" r="9" fill="{f}" stroke="#F6F1E6" stroke-width="3"/>'
                   for k, f in [("one_read", "#B3261A"), ("two_reads", "#B3261A"), ("no_checks", "#B3261A"), ("satyapan", "#2A8F5F")])
    c.nodes.append(f'<svg style="position:absolute;left:0;top:0" width="{W}" height="720">{grid}<polyline points="{line}" fill="none" stroke="#B3261A" stroke-width="3"/>{dots}</svg>')
    for u in range(0, 351, 50):
        c.text(60, Y(u) - (12 if u < 350 else 6), 56, str(u), "s", "text-align:right;font-size:16px")
    for p in range(0, 101, 20):
        c.text(X(p * 20) - 50, 602, 100, f"{p}%", "s", "text-align:center;font-size:16px")
    c.text(48, 122, 500, "Unsafe values accepted", "", "font-weight:700;font-size:17px")
    c.text(130, 632, 960, "Share of the 2,000 values accepted without a person", "", "text-align:center;font-weight:700;font-size:17px")
    for k, name, w, dx, dy in [("one_read", "One Patram answer", 260, -278, -44), ("two_reads", "Two answers agree", 210, 16, 6),
                               ("no_checks", "Satyapan, no checks", 260, 16, -36), ("satyapan", "Satyapan", 240, -256, -56)]:
        x, y = X(s[k]["accepted"]) + dx, Y(s[k]["unsafe"]) + dy
        side = "text-align:right;" if k in ("one_read", "satyapan") else ""
        c.text(x, y, w, name, "", side + "font-size:16px;font-weight:700")
        c.text(x, y + 21, w, f'{share(k)}% accepted, {s[k]["unsafe"]} unsafe', "", side + "font-size:16px")
    c.text(330, 352, 400, "Line: Patram's most confident answers first", "s", "font-size:16px")
    c.text(48, 676, 1104, "Number, date and place of supply always go to a person. Counting all eight fields, Satyapan accepted 39%.", "s", "font-size:16px")
    return c


if __name__ == "__main__":
    draw = {f.__name__: f for f in (architecture, workflow, decision, evaluation, results, tradeoff)}
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for name in sys.argv[1:] or draw:
            p = b.new_page(viewport={"width": W, "height": 800}, device_scale_factor=2)
            p.set_content(draw[name]().html())
            p.evaluate("document.fonts.ready")
            over = p.evaluate("[...document.querySelectorAll('.b')].filter(e=>e.scrollHeight>e.clientHeight+1||e.scrollWidth>e.clientWidth+1).map(e=>e.innerText)")
            assert not over, f"text does not fit in {name}: {over}"
            p.locator("#c").screenshot(path=str(OUT / f"{name}.png"))
            print(name)
        b.close()
