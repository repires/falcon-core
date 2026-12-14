"""Seeded roster: all 9 bundled strategies resolve and emit signals.

main shipped only base.py, so every seeded name failed resolution and
backtests ran zero strategies. Each strategy is exercised through run()
(process -> indicators -> generate -> validate) on synthetic data.
"""

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("pandas")
import pytz  # noqa: E402

ET = pytz.timezone("US/Eastern")

SEEDED = [
    "one_candle_rule",
    "atr_breakout",
    "market_memory",
    "vwap_bounce",
    "opening_range_breakout",
    "red_to_green",
    "volatility_squeeze",
    "microstructure_momentum",
    "gap_fill_fade",
]

GENERIC = [n for n in SEEDED if n not in ("microstructure_momentum", "gap_fill_fade")]


def _resolve(name):
    from falcon_core.backtesting.strategy_loader import get_all_strategies

    return get_all_strategies().get(name)


@pytest.fixture(scope="module")
def generic_bars():
    n = 120
    idx = pd.date_range("2024-01-02 09:35", periods=n, freq="5min", tz=ET)
    closes = 100 + np.cumsum(np.random.RandomState(42).normal(0.15, 0.3, n))
    opens = np.concatenate([[closes[0]], closes[:-1]])
    vol = np.full(n, 1000.0)
    vol[[30, 31, 60]] = 5000.0
    return pd.DataFrame(
        {
            "open": opens,
            "high": np.maximum(opens, closes) + 0.2,
            "low": np.minimum(opens, closes) - 0.2,
            "close": closes,
            "volume": vol,
        },
        index=idx,
    )


@pytest.fixture(scope="module")
def gap_bars():
    idx = pd.date_range("2024-01-02 09:35", periods=40, freq="5min", tz=ET)
    opens = np.full(40, 100.0)
    closes = np.full(40, 100.0)
    opens[30], closes[30] = 98.0, 98.5  # -2% gap down: fade long
    opens[31], closes[31] = 98.6, 100.5
    return pd.DataFrame(
        {
            "open": opens,
            "high": np.maximum(opens, closes) + 0.1,
            "low": np.minimum(opens, closes) - 0.1,
            "close": closes,
            "volume": np.full(40, 1000.0),
        },
        index=idx,
    )


@pytest.fixture(scope="module")
def tight_bars():
    idx = pd.date_range("2024-01-02 09:35", periods=40, freq="5min", tz=ET)
    opens = np.full(40, 100.0)
    closes = np.full(40, 100.0)
    opens[25], closes[25] = 100.0, 100.08
    vol = np.full(40, 1000.0)
    vol[25] = 3000.0
    highs = closes + 0.02
    lows = opens - 0.02
    highs[25], lows[25] = 100.10, 100.0
    return pd.DataFrame(
        {
            "open": opens,
            "high": highs,
            "low": lows,
            "close": closes,
            "volume": vol,
        },
        index=idx,
    )


@pytest.mark.parametrize("name", SEEDED)
def test_seeded_strategy_resolves(name):
    assert _resolve(name) is not None


@pytest.mark.parametrize("name", GENERIC)
def test_generic_data_emits_signals(name, generic_bars):
    cls = _resolve(name)
    signals = cls().run(generic_bars.copy(), symbol="TEST")
    assert len(signals) >= 1, f"{name} emitted no signals"


def test_gap_fill_fade_emits_on_gap(gap_bars):
    from falcon_core.backtesting.strategies.gap_fill_fade import GapFillFadeStrategy

    signals = GapFillFadeStrategy().run(gap_bars.copy(), symbol="TEST")
    assert len(signals) >= 1


def test_microstructure_emits_on_tight_spread(tight_bars):
    from falcon_core.backtesting.strategies.microstructure_momentum import (
        MicrostructureMomentumStrategy,
    )

    signals = MicrostructureMomentumStrategy().run(tight_bars.copy(), symbol="TEST")
    assert len(signals) >= 1
