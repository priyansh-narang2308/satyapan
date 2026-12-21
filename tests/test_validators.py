import random
import pytest
from satyapan.validate.gst import (make_gstin, validate_gstin, gstin_ok, gstin_check_char, state_from_text,
                                   tax_regime_ok, parse_date, rate_valid)
from satyapan.validate.amounts import parse_figure, parse_words, amount_to_words, format_inr


def test_gstin_roundtrip_and_single_char_errors_detected():
    rng = random.Random(0)
    L = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    detected = total = 0
    for _ in range(300):
        pan = "".join(rng.choice(L) for _ in range(3)) + "P" + rng.choice(L) + f"{rng.randint(0,9999):04d}" + rng.choice(L)
        g = make_gstin(rng.choice(["27", "29", "07", "33"]), pan)
        assert gstin_ok(g), g
        # every single-character substitution in the first 14 chars must break the checksum
        i = rng.randrange(14)
        c = rng.choice([x for x in "0123456789" + L if x != g[i]])
        bad = g[:i] + c + g[i+1:]
        total += 1
        detected += not validate_gstin(bad)["checksum"]
    assert detected == total


def test_gstin_ocr_confusions_detected():
    g = make_gstin("27", "AAPFU0939F")
    for a, b in [("0", "O"), ("9", "8")]:
        if a in g[:14]:
            bad = g[:14].replace(a, b, 1) + g[14]
            assert not gstin_ok(bad)


def test_gstin_normalisation():
    g = make_gstin("29", "ABCPK1234L")
    assert gstin_ok(" " + g[:5] + " " + g[5:].lower())


def test_state_and_regime():
    assert state_from_text("Maharashtra (27)") == "27"
    assert state_from_text("karnataka") == "29"
    g = make_gstin("27", "ABCPK1234L")
    assert tax_regime_ok(g, "27", 90, 90, 0) is True
    assert tax_regime_ok(g, "29", 0, 0, 180) is True
    assert tax_regime_ok(g, "29", 90, 90, 0) is False


@pytest.mark.parametrize("x", [0.5, 7, 99, 100, 101, 1999.5, 12345.67, 100000, 123456.5, 9999999, 12345678.9])
def test_words_roundtrip(x):
    assert abs(parse_words(amount_to_words(x)) - x) < 1e-6


def test_words_variants():
    assert parse_words("Indian Rupee Forty Two Thousand Five Hundred Only") == 42500
    assert parse_words("Rupees Two Lakh Fifty Thousand only") == 250000
    assert parse_words("gibberish words") is None


def test_figures():
    assert parse_figure("₹ 1,23,456.50") == 123456.5
    assert parse_figure("Rs.2,500/-") == 2500
    assert parse_figure("1.5 lakh") == 150000
    assert parse_figure(None) is None and parse_figure("N/A") is None
    assert format_inr(12345678.9) == "1,23,45,678.90"


def test_dates_and_rates():
    assert str(parse_date("05/11/2026")) == "2026-11-05"
    assert str(parse_date("5-Nov-2026")) == "2026-11-05"
    assert parse_date("31/02/2026") is None
    assert rate_valid(18) and not rate_valid(17)
