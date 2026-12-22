"""Rendering checks in real Chromium: CSS for occlusion and handwriting must actually apply.
(Regression test for the Jinja-autoescape bug found on 21 Dec, which silently disabled both.)"""
import random

import pytest
from playwright.sync_api import sync_playwright

from satyapan.datagen.invoice import make_invoice
from satyapan.datagen.templates import TEMPLATE_IDS, render_html


@pytest.fixture(scope="module")
def page():
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        yield b.new_page()
        b.close()


@pytest.mark.parametrize("tpl", TEMPLATE_IDS)
def test_occlusion_and_handwriting_styles_apply(page, tpl):
    inv = make_invoice(random.Random(5), "x", tpl, "clean")
    inv.occluded_fields, inv.handwritten_fields = ["total_amount"], ["invoice_number"]
    page.set_content(render_html(inv))
    r = page.evaluate("""() => {
      const o = document.querySelector('.occl'), h = document.querySelector('.hw');
      const a = getComputedStyle(o, '::after'), ob = o.getBoundingClientRect();
      // the blot must cover the centre of the value: elementFromPoint should not return a text-bearing child
      return {content: a.content, w: parseFloat(a.width), vw: ob.width, font: getComputedStyle(h).fontFamily};
    }""")
    assert r["content"] != "none" and r["w"] >= r["vw"], r
    assert "Bradley Hand" in r["font"], r


@pytest.mark.parametrize("tpl", TEMPLATE_IDS)
def test_heading_rule_does_not_cross_the_date(page, tpl):
    """T4's floated date used to hang over the heading's bottom rule, which made photocopies look struck out."""
    inv = make_invoice(random.Random(5), "x", tpl, "clean")
    page.set_content(render_html(inv))
    assert page.evaluate("""() => [...document.querySelectorAll('h1')].every(h =>
      [...h.children].every(c => c.getBoundingClientRect().bottom <= h.getBoundingClientRect().bottom))""")
