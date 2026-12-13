"""Money-handling coverage: account init and prices.py edge cases.

test_prices.py covers the happy paths (mixed types, float noise, tick
sizes, round-trips, totals). This file pins the gaps: zero, negative and
string inputs, the $52 tick boundary in ``change``, a base price that
quantizes to zero mills, and fractional/negative quantities.
"""
import os
import tempfile
from decimal import Decimal, InvalidOperation

import pytest

from falcon_core import prices
from falcon_core.db_manager import get_db_manager


@pytest.fixture
def db():
    """Fresh sqlite database with schema initialized per test."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp:
        db_path = tmp.name
    manager = get_db_manager({'db_type': 'sqlite', 'db_path': db_path})
    manager.init_schema()  # init_account assumes tables exist; init_schema creates them
    try:
        yield manager
    finally:
        manager.close()
        os.unlink(db_path)


def _account_row(db):
    return db.execute(
        'SELECT cash, initial_balance, last_updated FROM account WHERE id = 1',
        params=(),
        fetch='one',
    )


# ── init_account ────────────────────────────────────────────────────────

def test_init_account_initializes_balance(db):
    assert db.execute('SELECT COUNT(*) FROM account', fetch='one')[0] == 0

    db.init_account(10000.0)

    cash, initial_balance, last_updated = _account_row(db)
    assert cash == 10000.0
    assert initial_balance == 10000.0
    assert last_updated is not None


@pytest.mark.parametrize("balance", [0.0, -5000.0, 0.01, 1_000_000.99])
def test_init_account_balance_values(db, balance):
    db.init_account(balance)

    cash, initial_balance, _ = _account_row(db)
    assert cash == balance
    assert initial_balance == balance


def test_init_account_idempotent(db):
    """Repeat calls keep the first balance and a single account row."""
    db.init_account(10000.0)
    db.init_account(20000.0)
    db.init_account(30000.0)

    assert db.execute('SELECT COUNT(*) FROM account', fetch='one')[0] == 1
    assert _account_row(db)[0] == 10000.0


def test_init_account_uses_id_1(db):
    db.init_account(5000.0)

    assert _account_row(db) is not None
    assert db.execute(
        'SELECT COUNT(*) FROM account WHERE id = 1', fetch='one'
    )[0] == 1


# ── as_decimal inputs ───────────────────────────────────────────────────

@pytest.mark.parametrize("value,expected", [
    (0, "0"),
    (7, "7"),
    (-3, "-3"),
    (0.1, "0.1"),
    ("12.34", "12.34"),
    (" 12.34 ", "12.34"),
    ("", "0"),
    ("   ", "0"),
    (True, "1"),
])
def test_as_decimal_inputs(value, expected):
    assert prices.as_decimal(value) == Decimal(expected)


def test_as_decimal_passes_decimal_through():
    value = Decimal("1.345")
    assert prices.as_decimal(value) is value


def test_as_decimal_rejects_garbage_string():
    with pytest.raises(InvalidOperation):
        prices.as_decimal("not-a-price")


# ── tick / quantize boundaries ──────────────────────────────────────────

@pytest.mark.parametrize("price,expected", [
    ("0", "0.001"),
    ("51.999", "0.001"),
    ("52", "0.01"),
    ("760.99", "0.01"),
    ("-10", "0.001"),
])
def test_tick(price, expected):
    assert prices.tick(price) == Decimal(expected)


@pytest.mark.parametrize("price,expected", [
    ("0", "0.000"),
    ("1.3454", "1.345"),
    ("1.3455", "1.346"),    # half up
    ("69.245", "69.25"),    # half up at coarse tick
    ("69.2449", "69.24"),
    ("-1.3455", "-1.346"),  # ROUND_HALF_UP is away from zero
    ("52.005", "52.01"),
])
def test_quantize_edges(price, expected):
    assert prices.quantize(price) == Decimal(expected)


# ── mills ───────────────────────────────────────────────────────────────

@pytest.mark.parametrize("price,mills", [
    ("0", 0),
    ("0.001", 1),
    ("1.345", 1345),
    ("51.999", 51999),
    ("52.00", 52000),
    ("52.005", 52010),   # coarse tick: rounds to 52.01 first
    ("-1.345", -1345),
])
def test_to_mills(price, mills):
    result = prices.to_mills(price)
    assert result == mills
    assert isinstance(result, int)


@pytest.mark.parametrize("mills,expected", [
    (0, "0.000"),
    (1, "0.001"),
    (1345, "1.345"),
    (52000, "52.00"),
    (-1345, "-1.345"),
])
def test_from_mills(mills, expected):
    assert prices.from_mills(mills) == Decimal(expected)


@pytest.mark.parametrize("price,expected", [
    ("0", 0.0),
    ("1.3454", 1.345),
    ("69.249", 69.25),
])
def test_to_float_quantized(price, expected):
    result = prices.to_float(price)
    assert result == expected
    assert isinstance(result, float)


# ── notional / pnl quantities ───────────────────────────────────────────

@pytest.mark.parametrize("price,qty,expected", [
    ("10.00", "0", "0.00"),
    ("10.00", "2.5", "25.00"),
    ("10.00", "-2", "-20.00"),     # short side
    ("1.345", "1", "1.35"),        # sub-cent total rounds half up
    ("1.345", "1588", "2135.86"),
    ("32.86", 45, "1478.70"),
])
def test_notional_quantities(price, qty, expected):
    assert prices.notional(price, qty) == Decimal(expected)


@pytest.mark.parametrize("entry,exit_price,qty,expected", [
    ("10.00", "12.50", "100", "250.00"),
    ("10.00", "7.50", "100", "-250.00"),
    ("10.00", "10.00", "100", "0.00"),
    ("10.00", "12.50", "2.5", "6.25"),
    ("10.00", "12.50", "-100", "-250.00"),
    ("3.03", "2.54", "808", "-395.92"),
])
def test_pnl_cases(entry, exit_price, qty, expected):
    assert prices.pnl(entry, exit_price, qty) == Decimal(expected)


# ── change / change_pct ─────────────────────────────────────────────────

@pytest.mark.parametrize("from_price,to_price,expected", [
    ("10.00", "10.00", "0.000"),
    ("10.00", "10.001", "0.001"),
    ("12.28", "10.93", "-1.350"),
    ("51.999", "52.00", "0.001"),  # finer tick wins across the boundary
    ("52.00", "52.01", "0.01"),
    ("52.00", "53.00", "1.00"),
])
def test_change_edges(from_price, to_price, expected):
    assert prices.change(from_price, to_price) == Decimal(expected)


@pytest.mark.parametrize("from_price,to_price,expected", [
    ("10.00", "11.00", 10.0),
    ("10.00", "9.00", -10.0),
    ("10.00", "10.00", 0.0),
])
def test_change_pct_values(from_price, to_price, expected):
    assert prices.change_pct(from_price, to_price) == pytest.approx(
        expected, abs=1e-9
    )


@pytest.mark.parametrize("base", [0, "0", "0.0004"])  # last quantizes to 0 mills
def test_change_pct_zero_base_is_none(base):
    assert prices.change_pct(base, 10.0) is None
