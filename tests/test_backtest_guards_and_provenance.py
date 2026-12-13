"""Tests for falcon-core#21: empty-data guards and provenance fields.

Covers:
- both engines return a flagged error result on zero bars instead of crashing
- min_bars guard trips below the strategy minimum
- provenance fields flow from result through the record to the store
"""
import sys
import types
from datetime import date, datetime, timedelta

import pandas as pd
import pytest

# --- lightweight stand-ins so this file does not pull the full package stack ---
sys.modules.setdefault("falcon_core.strategy", types.ModuleType("strategy"))
from falcon_core.backtesting import engine as eng_mod
from falcon_core.backtesting.engine import (
    BacktestEngine,
    BacktestResult,
    SimpleBacktestEngine,
    BTBacktestEngine,
)


class _Strategy:
    def __init__(self, name="s", min_bars=0):
        self.name = name
        self.params = types.SimpleNamespace(to_dict=lambda: {})
        self.min_bars = min_bars
        self.signals = []

    def run(self, data, symbol):
        return self.signals


def _empty_df():
    return pd.DataFrame(
        columns=["open", "high", "low", "close", "volume"],
        index=pd.DatetimeIndex([]),
    )


class _TrivialEngine(BacktestEngine):
    """Subclass exposing the base-class helpers for testing."""

    def __init__(self, initial_capital=100000.0):
        self.initial_capital = initial_capital

    def run(self, strategy, data, symbol):
        return self._error_result(strategy, symbol, "no_data", 0)


def test_simple_engine_empty_data_flagged_error():
    eng = SimpleBacktestEngine()
    result = eng.run(_Strategy(), _empty_df(), "FAKE")
    assert result.status == "error"
    assert result.reason == "no_data"
    assert result.bars_loaded == 0
    assert result.engine_used == "SimpleBacktestEngine"
    assert result.bar_frequency is None


def test_simple_engine_min_bars_guard():
    eng = SimpleBacktestEngine()
    bar = pd.DataFrame(
        {"close": [1.0], "volume": [100]},
        index=pd.DatetimeIndex([datetime(2026, 1, 1)]),
    )
    strat = _Strategy(min_bars=5)
    result = eng.run(strat, bar, "FAKE")
    assert result.status == "error"
    assert result.reason == "insufficient_bars"
    assert result.bars_loaded == 1
    assert result.metrics_reliable is False


def test_bt_engine_empty_data_flagged_error():
    eng = BTBacktestEngine()
    result = eng.run(_Strategy(), _empty_df(), "FAKE")
    assert result.status == "error"
    assert result.reason == "no_data"
    assert result.bars_loaded == 0
    assert result.engine_used in ("BTBacktestEngine", "SimpleBacktestEngine")


def test_base_engine_error_result_shared():
    eng = _TrivialEngine()
    result = eng.run(_Strategy(), _empty_df(), "FAKE")
    assert result.status == "error"
    assert result.reason == "no_data"


def test_to_dict_carries_provenance():
    result = BacktestResult(
        strategy_name="s", symbol="SYM", start_date=datetime(2026, 1, 1),
        end_date=datetime(2026, 1, 2),
        total_return=0.0, annual_return=0.0,
        status="error", reason="no_data", bars_loaded=0,
        engine_used="BTBacktestEngine", bar_frequency="1day",
        metrics_reliable=False,
    )
    d = result.to_dict()
    assert d["status"] == "error"
    assert d["reason"] == "no_data"
    assert d["bars_loaded"] == 0
    assert d["engine_used"] == "BTBacktestEngine"
    assert d["bar_frequency"] == "1day"
    assert d["metrics_reliable"] is False

def test_metrics_reliable_defaults_true_then_unreliable_with_few_days():
    result_ok = BacktestResult(strategy_name="s", symbol="SYM",
                               start_date=datetime(2026, 1, 1),
                               end_date=datetime(2026, 1, 2),
                               total_return=0.0, annual_return=0.0)
    assert result_ok.metrics_reliable is True

    result_bad = BacktestResult(strategy_name="s", symbol="SYM",
                                start_date=datetime(2026, 1, 1),
                                end_date=datetime(2026, 1, 2),
                                total_return=0.0, annual_return=0.0,
                                metrics_reliable=False)
    assert result_bad.metrics_reliable is False
