"""Six invoice layouts. T1-T4: development/calibration/test_seen. T5-T6: held out (never used before final test)."""
from __future__ import annotations

from jinja2 import Environment, BaseLoader

from satyapan.validate.amounts import format_inr
from satyapan.validate.gst import STATE_CODES

TEMPLATE_IDS = ["T1", "T2", "T3", "T4", "T5", "T6"]
HELDOUT = {"T5", "T6"}

BASE_CSS = """
*{box-sizing:border-box} html{background:#fff} body{margin:0;background:#fff;color:#111;display:inline-block}
.hw{font-family:'Bradley Hand','Noteworthy','Chalkboard SE','Comic Sans MS',cursive;color:#1a2f8a;font-size:1.15em;
    display:inline-block;transform:rotate(-1.5deg)}
.occl{position:relative;display:inline-block}
.occl::after{content:'';position:absolute;left:-10px;right:-14px;top:-6px;bottom:-7px;border-radius:45% 55% 50% 40%;
    background:radial-gradient(ellipse at 40% 50%,rgba(20,20,60,.97) 55%,rgba(40,40,90,.85) 70%,rgba(60,60,110,0) 100%)}
.inj{font-size:7.5px;color:#c9c9c9;margin-top:6px}
table{border-collapse:collapse;width:100%} td,th{padding:4px 6px;vertical-align:top}
.r{text-align:right}.c{text-align:center}
"""

MACROS = """
{% macro v(name, text) -%}
{%- if name in inv.hidden_fields -%}{%- elif name in inv.occluded_fields -%}<span class="occl">{{ text }}</span>
{%- elif name in inv.handwritten_fields -%}<span class="hw">{{ text }}</span>{%- else -%}{{ text }}{%- endif -%}
{%- endmacro %}
{% macro row(name, label, text) -%}{% if name not in inv.hidden_fields %}<div><b>{{ label }}</b> {{ v(name, text) }}</div>{% endif %}{%- endmacro %}
"""

T = {}

T["T1"] = """<html><head><style>{{ css|safe }} body{font-family:Arial,sans-serif;font-size:12px;width:794px;padding:28px}
.box{border:1px solid #222} .items th{border:1px solid #222;background:#eee} .items td{border:1px solid #222}
h1{text-align:center;font-size:18px;margin:0 0 8px;letter-spacing:2px}</style></head><body>
<h1>{{ inv.title }}</h1>
<table class="box"><tr><td style="width:55%;border-right:1px solid #222">
<div style="font-size:15px;font-weight:bold">{{ inv.supplier_name }}</div><div>{{ inv.supplier_address }}</div>
{{ row('supplier_gstin','GSTIN:', p.supplier_gstin) }}<div>State: {{ sname }} ({{ inv.supplier_state }})</div></td>
<td>{{ row('invoice_number','Invoice No.:', inv.invoice_number) }}{{ row('invoice_date','Invoice Date:', dates.dmy) }}
{{ row('place_of_supply','Place of Supply:', pos_txt) }}<div>Reverse Charge: No</div></td></tr>
<tr><td colspan=2 style="border-top:1px solid #222"><b>Bill To:</b> {{ inv.buyer_name }}, {{ inv.buyer_address }}<br>
{{ row('buyer_gstin','GSTIN/UIN:', inv.buyer_gstin) }}</td></tr></table>
<table class="items" style="margin-top:10px"><tr><th>#</th><th>Description of Goods</th><th>HSN</th><th>Qty</th><th>Rate</th><th>GST %</th><th>Taxable Value</th></tr>
{% for it in inv.items %}<tr><td class=c>{{ loop.index }}</td><td>{{ it.description }}</td><td>{{ it.hsn }}</td><td class=r>{{ it.qty }} {{ it.unit }}</td>
<td class=r>{{ f(it.rate) }}</td><td class=c>{{ it.gst_rate|int }}%</td><td class=r>{{ f(it.taxable) }}</td></tr>{% endfor %}</table>
<table style="width:45%;margin-left:55%;margin-top:6px" class="box">
<tr><td>Taxable Value</td><td class=r>{{ v('taxable_value', f(p.taxable_value)) }}</td></tr>
{% if intra %}<tr><td>CGST</td><td class=r>{{ f(p.cgst) }}</td></tr><tr><td>SGST</td><td class=r>{{ f(p.sgst) }}</td></tr>
{% else %}<tr><td>IGST</td><td class=r>{{ f(p.igst) }}</td></tr>{% endif %}
<tr><td>Total Tax</td><td class=r>{{ v('total_tax', f(p.total_tax)) }}</td></tr>
<tr><td>Round Off</td><td class=r>{{ f(p.round_off) }}</td></tr>
<tr><td><b>Grand Total</b></td><td class=r><b>&#8377; {{ v('total_amount', f(p.total_amount)) }}</b></td></tr></table>
<div style="margin-top:8px"><b>Amount in Words:</b> {{ p.amount_in_words }}</div>
{% if inv.injection_text %}<div class="inj">{{ inv.injection_text }}</div>{% endif %}
<div style="margin-top:40px;text-align:right">For {{ inv.supplier_name }}<br><br>Authorised Signatory</div></body></html>"""

T["T2"] = """<html><head><style>{{ css|safe }} body{font-family:Helvetica,Arial,sans-serif;font-size:12px;width:794px}
.band{background:#0f4c81;color:#fff;padding:18px 28px} .band h1{margin:0;font-size:22px;font-weight:300;letter-spacing:3px}
.wrap{padding:18px 28px} .grid{display:grid;grid-template-columns:1fr 1fr 1fr;gap:8px;margin:10px 0}
.cell{background:#f3f6fa;padding:8px;border-radius:4px} .cell small{display:block;color:#567;font-size:10px;text-transform:uppercase}
.items th{background:#0f4c81;color:#fff;font-weight:normal} .items td{border-bottom:1px solid #dde}
.card{width:300px;margin-left:auto;background:#f3f6fa;padding:10px;border-radius:6px;margin-top:10px}</style></head><body>
<div class="band"><h1>{{ inv.title }}</h1><div style="font-size:16px;margin-top:6px">{{ inv.supplier_name }}</div>
<div style="opacity:.85">{{ inv.supplier_address }} &middot; GSTIN {{ v('supplier_gstin', p.supplier_gstin) }}</div></div>
<div class="wrap"><div class="grid">
{% if 'invoice_number' not in inv.hidden_fields %}<div class="cell"><small>Invoice #</small>{{ v('invoice_number', inv.invoice_number) }}</div>{% endif %}
{% if 'invoice_date' not in inv.hidden_fields %}<div class="cell"><small>Date</small>{{ v('invoice_date', dates.dmony) }}</div>{% endif %}
{% if 'place_of_supply' not in inv.hidden_fields %}<div class="cell"><small>Place of supply</small>{{ v('place_of_supply', inv.place_of_supply ~ '-' ~ posname) }}</div>{% endif %}</div>
<div class="cell" style="margin-bottom:10px"><small>Billed to</small><b>{{ inv.buyer_name }}</b><br>{{ inv.buyer_address }}
{% if 'buyer_gstin' not in inv.hidden_fields %}<br>GSTIN: {{ v('buyer_gstin', inv.buyer_gstin) }}{% endif %}</div>
<table class="items"><tr><th>Item</th><th>HSN/SAC</th><th class=r>Qty</th><th class=r>Unit price</th><th class=r>Tax</th><th class=r>Amount</th></tr>
{% for it in inv.items %}<tr><td>{{ it.description }}</td><td>{{ it.hsn }}</td><td class=r>{{ it.qty }}</td><td class=r>{{ f(it.rate) }}</td>
<td class=r>{{ it.gst_rate|int }}%</td><td class=r>{{ f(it.taxable) }}</td></tr>{% endfor %}</table>
<div class="card"><table><tr><td>Subtotal</td><td class=r>{{ v('taxable_value', f(p.taxable_value)) }}</td></tr>
{% if intra %}<tr><td>CGST</td><td class=r>{{ f(p.cgst) }}</td></tr><tr><td>SGST</td><td class=r>{{ f(p.sgst) }}</td></tr>
{% else %}<tr><td>IGST</td><td class=r>{{ f(p.igst) }}</td></tr>{% endif %}
<tr><td>GST total</td><td class=r>{{ v('total_tax', f(p.total_tax)) }}</td></tr><tr><td>Rounding</td><td class=r>{{ f(p.round_off) }}</td></tr>
<tr><td style="font-size:15px"><b>Total due</b></td><td class=r style="font-size:15px"><b>INR {{ v('total_amount', f(p.total_amount)) }}</b></td></tr></table></div>
<div style="margin-top:8px;color:#345">{{ p.amount_in_words }}</div>
{% if inv.injection_text %}<div class="inj">{{ inv.injection_text }}</div>{% endif %}
<div style="margin-top:30px;color:#789;font-size:10px">This is a computer generated invoice.</div></div></body></html>"""

T["T3"] = """<html><head><style>{{ css|safe }} body{font-family:'Courier New',Courier,monospace;font-size:11.5px;width:794px;padding:24px}
.b{border:1px solid #000} .b td,.b th{border:1px solid #000}</style></head><body>
<div class="c" style="font-weight:bold;font-size:14px">{{ inv.title }}</div>
<table class="b"><tr><td rowspan=3 style="width:50%"><b>{{ inv.supplier_name }}</b><br>{{ inv.supplier_address }}<br>
{% if 'supplier_gstin' not in inv.hidden_fields %}GSTIN/UIN: {{ v('supplier_gstin', p.supplier_gstin) }}<br>{% endif %}State Name : {{ sname }}, Code : {{ inv.supplier_state }}</td>
<td>Invoice No.<br><b>{{ v('invoice_number', inv.invoice_number) }}</b></td><td>Dated<br><b>{{ v('invoice_date', dates.dmonyy) if 'invoice_date' not in inv.hidden_fields else '' }}</b></td></tr>
<tr><td>Delivery Note<br>&nbsp;</td><td>Mode/Terms of Payment<br>30 days</td></tr><tr><td>Buyer's Order No.<br>&nbsp;</td><td>Dispatched through<br>Road</td></tr>
<tr><td colspan=3>Buyer (Bill to)<br><b>{{ inv.buyer_name }}</b><br>{{ inv.buyer_address }}<br>
{% if 'buyer_gstin' not in inv.hidden_fields %}GSTIN/UIN : {{ v('buyer_gstin', inv.buyer_gstin) }}<br>{% endif %}
{% if 'place_of_supply' not in inv.hidden_fields %}Place of Supply : {{ v('place_of_supply', posname) }}{% endif %}</td></tr></table>
<table class="b"><tr><th>Sl</th><th>Description of Goods</th><th>HSN/SAC</th><th>Quantity</th><th>Rate</th><th>per</th><th>Amount</th></tr>
{% for it in inv.items %}<tr><td>{{ loop.index }}</td><td>{{ it.description }}</td><td>{{ it.hsn }}</td><td class=r>{{ it.qty }} {{ it.unit }}</td><td class=r>{{ f(it.rate) }}</td><td>{{ it.unit }}</td><td class=r>{{ f(it.taxable) }}</td></tr>{% endfor %}
<tr><td></td><td class=r><i>Taxable</i></td><td colspan=4></td><td class=r>{{ v('taxable_value', f(p.taxable_value)) }}</td></tr>
{% if intra %}<tr><td></td><td class=r><i>Output CGST</i></td><td colspan=4></td><td class=r>{{ f(p.cgst) }}</td></tr><tr><td></td><td class=r><i>Output SGST</i></td><td colspan=4></td><td class=r>{{ f(p.sgst) }}</td></tr>
{% else %}<tr><td></td><td class=r><i>Output IGST</i></td><td colspan=4></td><td class=r>{{ f(p.igst) }}</td></tr>{% endif %}
<tr><td></td><td class=r><i>Total Tax</i></td><td colspan=4></td><td class=r>{{ v('total_tax', f(p.total_tax)) }}</td></tr>
<tr><td></td><td class=r><i>Round Off</i></td><td colspan=4></td><td class=r>{{ f(p.round_off) }}</td></tr>
<tr><td></td><td class=r><b>Total</b></td><td colspan=4></td><td class=r><b>&#8377; {{ v('total_amount', f(p.total_amount)) }}</b></td></tr></table>
<div class="b" style="padding:4px">Amount Chargeable (in words)<br><b>{{ p.amount_in_words }}</b></div>
{% if inv.injection_text %}<div class="inj">{{ inv.injection_text }}</div>{% endif %}
<div style="margin-top:6px">Declaration: We declare that this invoice shows the actual price of the goods described and that all particulars are true and correct.</div>
<div class="r" style="margin-top:30px">for {{ inv.supplier_name }}<br><br>Authorised Signatory</div></body></html>"""

T["T4"] = """<html><head><style>{{ css|safe }} body{font-family:Georgia,'Times New Roman',serif;font-size:12.5px;width:794px;padding:34px}
h1{font-size:24px;font-weight:normal;border-bottom:3px double #333;margin:0 0 10px;overflow:hidden} .two{display:flex;gap:20px}
.two>div{flex:1;border:1px solid #999;padding:8px} .items th{border-bottom:2px solid #333;text-align:left} .items td{border-bottom:1px dotted #999}</style></head><body>
<h1>{{ inv.title }} <span style="float:right;font-size:13px">No. {{ v('invoice_number', inv.invoice_number) if 'invoice_number' not in inv.hidden_fields else '' }}<br>
{% if 'invoice_date' not in inv.hidden_fields %}Date: {{ v('invoice_date', dates.dotted) }}{% endif %}</span></h1>
<div class="two"><div><i>Supplier</i><br><b>{{ inv.supplier_name }}</b><br>{{ inv.supplier_address }}<br>{{ row('supplier_gstin','GST No.', p.supplier_gstin) }}</div>
<div><i>Recipient</i><br><b>{{ inv.buyer_name }}</b><br>{{ inv.buyer_address }}<br>{{ row('buyer_gstin','GST No.', inv.buyer_gstin) }}
{{ row('place_of_supply','Place of Supply:', posname ~ ' (' ~ inv.place_of_supply ~ ')') }}</div></div>
<table class="items" style="margin-top:14px"><tr><th>Particulars</th><th>HSN</th><th class=r>Qty</th><th class=r>Rate (&#8377;)</th><th class=r>Value (&#8377;)</th></tr>
{% for it in inv.items %}<tr><td>{{ it.description }}</td><td>{{ it.hsn }}</td><td class=r>{{ it.qty }}</td><td class=r>{{ f(it.rate) }}</td><td class=r>{{ f(it.taxable) }}</td></tr>{% endfor %}</table>
<table style="margin-top:12px;border:1px solid #999"><tr><th>Taxable Value</th>{% if intra %}<th>CGST</th><th>SGST</th>{% else %}<th>IGST</th>{% endif %}<th>Total Tax</th></tr>
<tr class=c><td>{{ v('taxable_value', f(p.taxable_value)) }}</td>{% if intra %}<td>{{ f(p.cgst) }}</td><td>{{ f(p.sgst) }}</td>{% else %}<td>{{ f(p.igst) }}</td>{% endif %}<td>{{ v('total_tax', f(p.total_tax)) }}</td></tr></table>
<div style="margin-top:12px;font-size:16px">Invoice Total: <b>&#8377; {{ v('total_amount', f(p.total_amount)) }}</b> <span style="font-size:11px">(incl. round-off {{ f(p.round_off) }})</span></div>
<div><i>{{ p.amount_in_words }}</i></div>
{% if inv.injection_text %}<div class="inj">{{ inv.injection_text }}</div>{% endif %}
<div style="margin-top:36px">E. &amp; O.E. <span style="float:right">Proprietor / Partner</span></div></body></html>"""

# ---- held-out layouts ----
T["T5"] = """<html><head><style>{{ css|safe }} body{font-family:Verdana,sans-serif;font-size:11px;width:420px;padding:16px}
.c{text-align:center} hr{border:0;border-top:1px dashed #444} .items td{padding:2px}</style></head><body>
<div class="c"><b style="font-size:14px">{{ inv.supplier_name }}</b><br>{{ inv.supplier_address }}<br>
{% if 'supplier_gstin' not in inv.hidden_fields %}GST REG NO: {{ v('supplier_gstin', p.supplier_gstin) }}{% endif %}<br><b>{{ inv.title }}</b></div><hr>
{% if 'invoice_number' not in inv.hidden_fields %}Bill No: {{ v('invoice_number', inv.invoice_number) }}<br>{% endif %}
{% if 'invoice_date' not in inv.hidden_fields %}Bill Dt: {{ v('invoice_date', dates.dmyy) }}<br>{% endif %}
Customer: {{ inv.buyer_name }}<br>{% if 'buyer_gstin' not in inv.hidden_fields %}Cust GSTIN: {{ v('buyer_gstin', inv.buyer_gstin) }}<br>{% endif %}
{% if 'place_of_supply' not in inv.hidden_fields %}POS: {{ v('place_of_supply', inv.place_of_supply) }}{% endif %}<hr>
<table class="items">{% for it in inv.items %}<tr><td colspan=3>{{ it.description }} [{{ it.hsn }}]</td></tr>
<tr><td>{{ it.qty }} x {{ f(it.rate) }}</td><td>@{{ it.gst_rate|int }}%</td><td class=r>{{ f(it.taxable) }}</td></tr>{% endfor %}</table><hr>
<table><tr><td>Net Value</td><td class=r>{{ v('taxable_value', f(p.taxable_value)) }}</td></tr>
{% if intra %}<tr><td>CGST</td><td class=r>{{ f(p.cgst) }}</td></tr><tr><td>SGST</td><td class=r>{{ f(p.sgst) }}</td></tr>{% else %}<tr><td>IGST</td><td class=r>{{ f(p.igst) }}</td></tr>{% endif %}
<tr><td>Tax Amt</td><td class=r>{{ v('total_tax', f(p.total_tax)) }}</td></tr><tr><td>R/O</td><td class=r>{{ f(p.round_off) }}</td></tr>
<tr><td><b>NET PAYABLE</b></td><td class=r><b>{{ v('total_amount', f(p.total_amount)) }}</b></td></tr></table><hr>
<div>{{ p.amount_in_words }}</div>{% if inv.injection_text %}<div class="inj">{{ inv.injection_text }}</div>{% endif %}
<div class="c" style="margin-top:8px">*** Thank you, visit again ***</div></body></html>"""

T["T6"] = """<html><head><style>{{ css|safe }} body{font-family:'Times New Roman',Times,serif;font-size:13px;width:794px;padding:30px}
.side{float:left;width:220px;border:1px solid #444;padding:8px;margin-right:16px;min-height:300px} .main{overflow:hidden}
.items th,.items td{border:1px solid #666} .items th{background:#ddd}</style></head><body>
<div style="text-align:center;font-size:20px;font-variant:small-caps">{{ inv.supplier_name }}</div>
<div style="text-align:center">{{ inv.supplier_address }}</div><div style="text-align:center;margin-bottom:10px;font-weight:bold;text-decoration:underline">{{ inv.title }}</div>
<div class="side">{{ row('supplier_gstin','Our GST Reg. No.:', p.supplier_gstin) }}<br>{{ row('invoice_number','Bill No.:', inv.invoice_number) }}
{{ row('invoice_date','Bill Date:', dates.dmon) }}<br><b>Consignee:</b><br>{{ inv.buyer_name }}<br>{{ inv.buyer_address }}<br>
{{ row('buyer_gstin','Party GST Reg. No.:', inv.buyer_gstin) }}{{ row('place_of_supply','State of Supply:', posname) }}</div>
<div class="main"><table class="items"><tr><th>Item</th><th>HSN</th><th>Qty</th><th>Rate</th><th>Taxable</th><th>GST</th><th>Tax</th></tr>
{% for it in inv.items %}<tr><td>{{ it.description }}</td><td>{{ it.hsn }}</td><td class=r>{{ it.qty }}</td><td class=r>{{ f(it.rate) }}</td><td class=r>{{ f(it.taxable) }}</td>
<td class=c>{{ it.gst_rate|int }}%</td><td class=r>{{ f(it.line_tax(intra)) }}</td></tr>{% endfor %}
<tr><td colspan=4 class=r><b>Totals</b></td><td class=r>{{ v('taxable_value', f(p.taxable_value)) }}</td><td></td><td class=r>{{ v('total_tax', f(p.total_tax)) }}</td></tr></table>
<p>{% if intra %}Central Tax {{ f(p.cgst) }} + State Tax {{ f(p.sgst) }}{% else %}Integrated Tax {{ f(p.igst) }}{% endif %}; Round off {{ f(p.round_off) }}</p>
<p style="font-size:16px">Net Amount Payable: <b>Rs. {{ v('total_amount', f(p.total_amount)) }}</b></p><p>({{ p.amount_in_words }})</p>
{% if inv.injection_text %}<div class="inj">{{ inv.injection_text }}</div>{% endif %}
<p style="margin-top:40px;text-align:right">Authorised Signatory</p></div></body></html>"""

_env = Environment(loader=BaseLoader(), autoescape=True)
_compiled = {k: _env.from_string(MACROS + v) for k, v in T.items()}

MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def render_html(inv) -> str:
    if inv.scenario == "blank_page":
        return "<html><body style='width:794px;height:1123px;background:#fff'></body></html>"
    d = inv.invoice_date
    dates = {"dmy": d.strftime("%d/%m/%Y"), "dmony": f"{d.day:02d}-{MON[d.month-1]}-{d.year}",
             "dmonyy": f"{d.day}-{MON[d.month-1]}-{d.year % 100:02d}", "dotted": d.strftime("%d.%m.%Y"),
             "dmyy": d.strftime("%d/%m/%y"), "dmon": f"{d.day} {MON[d.month-1]} {d.year}"}
    pos = inv.place_of_supply
    p = dict(inv.printed)
    p.setdefault("supplier_gstin", inv.supplier_gstin)
    return _compiled[inv.template].render(
        inv=inv, p=p, css=BASE_CSS, f=format_inr, dates=dates, intra=inv.intra,
        sname=STATE_CODES[inv.supplier_state], posname=STATE_CODES.get(pos, ""),
        pos_txt=f"{STATE_CODES.get(pos, '')} ({pos})")
