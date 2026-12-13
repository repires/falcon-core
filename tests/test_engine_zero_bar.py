import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import pandas as pd

from falcon_core.backtesting.engine import SimpleBacktestEngine
from falcon_core.backtesting.strategies.base import BaseStrategy


class DummyStrategy(BaseStrategy):
    def __init__(self, name="dummy", min_bars=10):
        super().__init__()
        self.name = name
        self.min_bars = min_bars

    def generate_signals(self, data, symbol="UNKNOWN"):
        return []


def _ohlcv(n, start=100.0):
    prices = [start + i for i in range(n)]
    return pd.DataFrame(
        {
            "open": prices,
            "high": [p + 1 for p in prices],
            "low": [p - 1 for p in prices],
            "close": prices,
            "volume": [1000] * n,
        },
        index=pd.date_range("2023-01-01", periods=n, freq="D"),
    )


def test_engine_zero_bars():
    engine = SimpleBacktestEngine()
    strategy = DummyStrategy(name="test_strategy", min_bars=5)
    result = engine.run(strategy, pd.DataFrame(), "TEST")
    assert result.status == "error"
    assert result.reason == "no_data"
    assert result.bars_loaded == 0


def test_engine_insufficient_bars():
    engine = SimpleBacktestEngine()
    strategy = DummyStrategy(name="test_strategy", min_bars=5)
    result = engine.run(strategy, _ohlcv(3), "TEST")
    assert result.status == "error"
    assert result.reason == "insufficient_bars"
    assert result.bars_loaded == 3


def test_engine_normal_run_no_signals():
    engine = SimpleBacktestEngine()
    strategy = DummyStrategy(name="test_strategy", min_bars=5)
    result = engine.run(strategy, _ohlcv(6), "TEST")
    assert result.status == "ok"
    assert result.reason == "no_signals"
    assert result.bars_loaded == 6
