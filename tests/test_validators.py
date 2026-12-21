import random
from decimal import Decimal

import pytest
from stdnum import luhn
from stdnum.in_ import gstin as stdnum_gstin

from satyapan.validate.amounts import parse_figure, parse_words, amount_to_words, format_inr
from satyapan.validate.gst import (CHARSET, check_gstin, gstin_check_char, gstin_ok, make_gstin, parse_date,
                                   rate_is_common, state_from_text, tax_regime_consistent)

D = Decimal


def test_checksum_matches_stdnum():
    """Differential test against an independent implementation (python-stdnum, Luhn mod 36)."""
    rng = random.Random(1)
    for _ in range(5000):
        s = "".join(rng.choice(CHARSET) for _ in range(14))
        assert luhn.is_valid(s + gstin_check_char(s), alphabet=CHARSET)


@pytest.mark.parametrize("g", ["06AAGCH6000C1Z9", "27AAPFU0939F1ZV"])  # published worked examples
def test_documented_examples(g):
    assert gstin_ok(g) and stdnum_gstin.is_valid(g)


def test_every_single_substitution_detected():
    rng = random.Random(0)
    for _ in range(300):
        pan = "".join(rng.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ") for _ in range(3)) + "P" + "K" + f"{rng.randint(1, 9999):04d}" + "Z"
        g = make_gstin(rng.choice(["27", "29", "07", "33"]), pan)
        assert gstin_ok(g)
        i = rng.randrange(14)
        c = rng.choice([x for x in CHARSET if x != g[i]])
        assert not check_gstin(g[:i] + c + g[i + 1:]).checksum_ok


def test_kinds_and_separation_of_structure_from_registry():
    reg = check_gstin(make_gstin("27", "ABCPK1234L"))
    assert reg.kind == "regular" and reg.structurally_valid and reg.registry_verified is None
    tds14 = "07ABCD12345E1D"
    tds = check_gstin(tds14 + gstin_check_char(tds14))
    assert tds.kind == "tds" and tds.checksum_ok and tds.pan_shape_ok is None and tds.structurally_valid
    assert not gstin_ok(tds14 + gstin_check_char(tds14))  # not a regular registration
    legacy = check_gstin(make_gstin("28", "ABCPK1234L"))
    assert legacy.state_legacy and legacy.structurally_valid
    assert not check_gstin("27ABC").length_ok and not check_gstin(None).checksum_ok


def test_normalisation():
    g = make_gstin("29", "ABCPK1234L")
    assert gstin_ok(" " + g[:5] + " - " + g[5:].lower())


def test_state_and_regime():
    assert state_from_text("Maharashtra (27)") == "27" and state_from_text("karnataka") == "29"
    assert state_from_text("27-Maharashtra") == "27" and state_from_text("") is None
    g = make_gstin("27", "ABCPK1234L")
    assert tax_regime_consistent(g, "27", D("90"), D("90"), D("0")) is True
    assert tax_regime_consistent(g, "29", D("0"), D("0"), D("180")) is True
    assert tax_regime_consistent(g, "29", D("90"), D("90"), D("0")) is False
    assert tax_regime_consistent(g, None, D("1"), D("1"), D("0")) is None


@pytest.mark.parametrize("x", ["0.50", "7", "99", "100", "101", "1999.50", "12345.67", "100000", "123456.05",
                               "9999999", "12345678.90"])
def test_words_roundtrip_exact(x):
    assert parse_words(amount_to_words(D(x))) == D(x)


def test_words_variants():
    assert parse_words("Indian Rupee Forty Two Thousand Five Hundred Only") == 42500
    assert parse_words("Rupees Two Lakh Fifty Thousand only") == 250000
    assert parse_words("Rupees Ten and Five Paise Only") == D("10.05")
    assert parse_words("gibberish words") is None


def test_figures_are_decimal():
    assert parse_figure("₹ 1,23,456.50") == D("123456.50") and isinstance(parse_figure("1.10"), Decimal)
    assert parse_figure("Rs.2,500/-") == 2500 and parse_figure("1.5 lakh") == 150000
    assert parse_figure(None) is None and parse_figure("N/A") is None and parse_figure(True) is None
    assert format_inr(D("12345678.9")) == "1,23,45,678.90"
    assert parse_figure("0.1") + parse_figure("0.2") == D("0.3")


def test_dates_and_rates():
    assert str(parse_date("05/11/2026")) == "2026-11-05" and str(parse_date("5-Nov-2026")) == "2026-11-05"
    assert str(parse_date("2026-11-05")) == "2026-11-05" and str(parse_date("Nov 5, 2026")) == "2026-11-05"
    assert parse_date("31/02/2026") is None
    assert rate_is_common(18) and rate_is_common("0.25") and not rate_is_common(17)
