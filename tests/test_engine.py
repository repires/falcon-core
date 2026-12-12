"""Tests for SimpleBacktestEngine money handling in falcon_core.backtesting.engine.

Focus: commission, slippage, entry/exit price, P&L dollar and percent for
long and short positions.  See engine.py lines 306-382 (_simulate_trades) and
384-527 (_calculate_metrics).
"""

import pytest
import pandas as pd
from datetime import datetime, timedelta

from falcon_core.backtesting.engine import SimpleBacktestEngine
from falcon_core.backtesting.strategies.base import (
    BaseStrategy,
    Signal,
    SignalType,
    StrategyParams,
)


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def make_data(prices, start="2024-01-01"):
    """Build an OHLCV DataFrame with DatetimeIndex from a list of close prices."""
    idx = pd.date_range(start=start, periods=len(prices), freq="D")
    df = pd.DataFrame({
        "open": prices,
        "high": prices,
        "low": prices,
        "close": prices,
        "volume": [1000] * len(prices),
    }, index=idx)
    return df


class StubStrategy(BaseStrategy):
    """Minimal strategy that replays a fixed list of signals."""

    name = "stub"

    def __init__(self, signals, params=None):
        super().__init__(params or StrategyParams())
        self._fixed_signals = signals

    def generate_signals(self, data):
        return list(self._fixed_signals)
    def run(self, data, symbol="UNKNOWN"):
        return list(self._fixed_signals)


def make_signal(timestamp, signal_type, price, position_size=None, confidence=1.0):
    return Signal(
        timestamp=timestamp,
        signal_type=signal_type,
        price=price,
        symbol="TEST",
        position_size=position_size,
        confidence=confidence,
    )


# ---------------------------------------------------------------------------
# long round-trip with commission + slippage
# ---------------------------------------------------------------------------

def test_long_entry_exit_prices_include_costs():
    """Long entry: price*(1+slippage)+price*commission; exit: opposite."""
    engine = SimpleBacktestEngine(initial_capital=100000.0, commission=0.001, slippage=0.001)
    t0 = datetime(2024, 1, 1)
    t1 = datetime(2024, 1, 2)
    signals = [
        make_signal(t0, SignalType.LONG, 100.0, position_size=10000.0),
        make_signal(t1, SignalType.EXIT_LONG, 100.0),
    ]
    data = make_data([100.0, 100.0], start="2024-01-01")
    strategy = StubStrategy(signals)
    result = engine.run(strategy, data, symbol="TEST")

    assert result.status == "ok"
    assert result.total_trades == 1
    trade = result.trades.iloc[0]
    # entry = 100*(1.001) + 100*0.001 = 100.2 ; exit = 100*0.999 - 100*0.001 = 99.8
    assert trade["entry_price"] == pytest.approx(100.2, abs=1e-9)
    assert trade["exit_price"] == pytest.approx(99.8, abs=1e-9)
    # pnl% = (99.8-100.2)/100.2 ≈ -0.399%
    assert trade["pnl_pct"] == pytest.approx((99.8 - 100.2) / 100.2, abs=1e-9)
    assert trade["pnl_dollar"] == pytest.approx(10000.0 * (99.8 - 100.2) / 100.2, abs=1e-6)


def test_long_profitable_trade_after_costs():
    """Price move must exceed round-trip cost to be profitable."""
    engine = SimpleBacktestEngine(initial_capital=100000.0, commission=0.001, slippage=0.001)
    t0 = datetime(2024, 1, 1)
    t1 = datetime(2024, 1, 5)
    # Buy at 100, sell at 110 → raw +10%; after costs still profitable
    signals = [
        make_signal(t0, SignalType.LONG, 100.0, position_size=10000.0),
        make_signal(t1, SignalType.EXIT_LONG, 110.0),
    ]
    data = make_data([100.0, 103.0, 106.0, 110.0], start="2024-01-01")
    strategy = StubStrategy(signals)
    result = engine.run(strategy, data, symbol="TEST")

    # total dollar pnl == total_return * capital (no total_pnl field on BacktestResult)
    trade0 = result.trades.iloc[0]
    assert trade0["pnl_dollar"] == pytest.approx(result.total_return * 100000.0, abs=1e-6)
    entry = 100.0 * 1.001 + 100.0 * 0.001  # 100.2
    exit_p = 110.0 * 0.999 - 110.0 * 0.001  # 109.78
    expected_pnl = (exit_p - entry) / entry
    assert trade0["pnl_pct"] == pytest.approx(expected_pnl, abs=1e-9)
    assert trade0["pnl_dollar"] > 0


def test_long_losing_trade_after_costs():
    """Small price gain eaten by costs becomes a loss."""
    engine = SimpleBacktestEngine(initial_capital=100000.0, commission=0.005, slippage=0.005)
    t0 = datetime(2024, 1, 1)
    t1 = datetime(2024, 1, 2)
    # Price rises 0.5% but costs are 1% round-trip → loss
    signals = [
        make_signal(t0, SignalType.LONG, 100.0, position_size=10000.0),
        make_signal(t1, SignalType.EXIT_LONG, 100.5),
    ]
    data = make_data([100.0, 100.5], start="2024-01-01")
    strategy = StubStrategy(signals)
    result = engine.run(strategy, data, symbol="TEST")

    trade = result.trades.iloc[0]
    assert trade["pnl_dollar"] < 0


# ---------------------------------------------------------------------------
# short round-trip
# ---------------------------------------------------------------------------

def test_short_entry_exit_prices_include_costs():
    """Short entry: price*(1-slippage)-price*commission; exit: opposite."""
    engine = SimpleBacktestEngine(initial_capital=100000.0, commission=0.001, slippage=0.001)
    t0 = datetime(2024, 1, 1)
    t1 = datetime(2024, 1, 2)
    signals = [
        make_signal(t0, SignalType.SHORT, 100.0, position_size=10000.0),
        make_signal(t1, SignalType.EXIT_SHORT, 100.0),
    ]
    data = make_data([100.0, 100.0], start="2024-01-01")
    strategy = StubStrategy(signals)
    result = engine.run(strategy, data, symbol="TEST")

    assert result.total_trades == 1
    trade = result.trades.iloc[0]
    # entry = 100*0.999 - 0.1 = 99.8 ; exit = 100*1.001 + 0.1 = 100.2
    assert trade["entry_price"] == pytest.approx(99.8, abs=1e-9)
    assert trade["exit_price"] == pytest.approx(100.2, abs=1e-9)
    # pnl = (entry-exit)/entry
    expected = (99.8 - 100.2) / 99.8
    assert trade["pnl_pct"] == pytest.approx(expected, abs=1e-9)
    assert trade["pnl_dollar"] == pytest.approx(10000.0 * expected, abs=1e-6)


def test_short_profitable_when_price_falls():
    engine = SimpleBacktestEngine(initial_capital=100000.0, commission=0.001, slippage=0.001)
    t0 = datetime(2024, 1, 1)
    t1 = datetime(2024, 1, 5)
    signals = [
        make_signal(t0, SignalType.SHORT, 100.0, position_size=10000.0),
        make_signal(t1, SignalType.EXIT_SHORT, 90.0),
    ]
    data = make_data([100.0, 97.0, 94.0, 90.0], start="2024-01-01")
    strategy = StubStrategy(signals)
    result = engine.run(strategy, data, symbol="TEST")

    assert result.trades.iloc[0]["pnl_dollar"] > 0
    assert result.winning_trades == 1


# ---------------------------------------------------------------------------
# default position size
# ---------------------------------------------------------------------------

def test_default_position_size_is_ten_percent_of_capital():
    """When signal.position_size is None, engine uses initial_capital*0.1."""
    engine = SimpleBacktestEngine(initial_capital=50000.0, commission=0.0, slippage=0.0)
    t0 = datetime(2024, 1, 1)
    t1 = datetime(2024, 1, 2)
    signals = [
        make_signal(t0, SignalType.LONG, 100.0, position_size=None),
        make_signal(t1, SignalType.EXIT_LONG, 110.0),
    ]
    data = make_data([100.0, 110.0], start="2024-01-01")
    strategy = StubStrategy(signals)
    result = engine.run(strategy, data, symbol="TEST")

    trade = result.trades.iloc[0]
    # size = 5000 (10% of 50000); pnl = 10% → pnl_dollar = 500
    assert trade["pnl_dollar"] == pytest.approx(500.0, abs=1e-6)


def test_zero_commission_and_slippage_gives_raw_return():
    """With zero costs, pnl equals raw price change."""
    engine = SimpleBacktestEngine(initial_capital=100000.0, commission=0.0, slippage=0.0)
    t0 = datetime(2024, 1, 1)
    t1 = datetime(2024, 1, 2)
    signals = [
        make_signal(t0, SignalType.LONG, 100.0, position_size=20000.0),
        make_signal(t1, SignalType.EXIT_LONG, 105.0),
    ]
    data = make_data([100.0, 105.0], start="2024-01-01")
    strategy = StubStrategy(signals)
    result = engine.run(strategy, data, symbol="TEST")

    trade = result.trades.iloc[0]
    assert trade["entry_price"] == 100.0
    assert trade["pnl_pct"] == pytest.approx(0.05, abs=1e-12)
    assert trade["pnl_dollar"] == pytest.approx(1000.0, abs=1e-6)
    assert result.total_return == pytest.approx(1000.0 / 100000.0, abs=1e-12)


# ---------------------------------------------------------------------------
# signal filtering / state machine
# ---------------------------------------------------------------------------

def test_exit_long_without_position_is_ignored():
    engine = SimpleBacktestEngine(initial_capital=100000.0)
    t0 = datetime(2024, 1, 1)
    signals = [make_signal(t0, SignalType.EXIT_LONG, 100.0)]
    data = make_data([100.0, 101.0], start="2024-01-01")
    strategy = StubStrategy(signals)
    result = engine.run(strategy, data, symbol="TEST")
    assert result.total_trades == 0


def test_exit_short_does_not_close_long():
    engine = SimpleBacktestEngine(initial_capital=100000.0, commission=0.0, slippage=0.0)
    t0 = datetime(2024, 1, 1)
    t1 = datetime(2024, 1, 2)
    t2 = datetime(2024, 1, 3)
    signals = [
        make_signal(t0, SignalType.LONG, 100.0, position_size=10000.0),
        make_signal(t1, SignalType.EXIT_SHORT, 105.0),  # wrong exit, ignored
        make_signal(t2, SignalType.EXIT_LONG, 110.0),
    ]
    data = make_data([100.0, 105.0, 110.0], start="2024-01-01")
    strategy = StubStrategy(signals)
    result = engine.run(strategy, data, symbol="TEST")
    assert result.total_trades == 1
    assert result.trades.iloc[0]["exit_price"] == 110.0


def test_second_entry_while_position_open_is_ignored():
    engine = SimpleBacktestEngine(initial_capital=100000.0, commission=0.0, slippage=0.0)
    t0 = datetime(2024, 1, 1)
    t1 = datetime(2024, 1, 2)
    t2 = datetime(2024, 1, 3)
    signals = [
        make_signal(t0, SignalType.LONG, 100.0, position_size=10000.0),
        make_signal(t1, SignalType.LONG, 999.0, position_size=10000.0),  # ignored
        make_signal(t2, SignalType.EXIT_LONG, 110.0),
    ]
    data = make_data([100.0, 999.0, 110.0], start="2024-01-01")
    strategy = StubStrategy(signals)
    result = engine.run(strategy, data, symbol="TEST")
    assert result.total_trades == 1
    assert result.trades.iloc[0]["entry_price"] == 100.0


def test_open_position_at_end_is_not_counted():
    """Unclosed position produces no trade row."""
    engine = SimpleBacktestEngine(initial_capital=100000.0)
    t0 = datetime(2024, 1, 1)
    signals = [make_signal(t0, SignalType.LONG, 100.0, position_size=10000.0)]
    data = make_data([100.0, 110.0], start="2024-01-01")
    strategy = StubStrategy(signals)
    result = engine.run(strategy, data, symbol="TEST")
    assert result.total_trades == 0


def test_hold_signals_are_ignored():
    engine = SimpleBacktestEngine(initial_capital=100000.0)
    t0 = datetime(2024, 1, 1)
    signals = [
        make_signal(t0, SignalType.HOLD, 100.0),
        make_signal(t0, SignalType.LONG, 100.0, position_size=10000.0),
        make_signal(t0 + timedelta(days=1), SignalType.HOLD, 105.0),
        make_signal(t0 + timedelta(days=2), SignalType.EXIT_LONG, 110.0),
    ]
    data = make_data([100.0, 105.0, 110.0], start="2024-01-01")
    strategy = StubStrategy(signals)
    result = engine.run(strategy, data, symbol="TEST")
    assert result.total_trades == 1


# ---------------------------------------------------------------------------
# aggregate metrics money math
# ---------------------------------------------------------------------------

def test_metrics_win_loss_and_profit_factor():
    """_calculate_metrics: gross_profit/loss, profit_factor, win_rate."""
    engine = SimpleBacktestEngine(initial_capital=100000.0, commission=0.0, slippage=0.0)
    base = datetime(2024, 1, 1)
    signals = [
        # win: +10% on 10k = +1000
        make_signal(base, SignalType.LONG, 100.0, position_size=10000.0),
        make_signal(base + timedelta(days=1), SignalType.EXIT_LONG, 110.0),
        # loss: -5% on 10k = -500
        make_signal(base + timedelta(days=2), SignalType.LONG, 100.0, position_size=10000.0),
        make_signal(base + timedelta(days=3), SignalType.EXIT_LONG, 95.0),
        # win: +2% on 10k = +200
        make_signal(base + timedelta(days=4), SignalType.LONG, 100.0, position_size=10000.0),
        make_signal(base + timedelta(days=5), SignalType.EXIT_LONG, 102.0),
    ]
    data = make_data([100.0] * 6, start="2024-01-01")
    strategy = StubStrategy(signals)
    result = engine.run(strategy, data, symbol="TEST")

    assert result.total_trades == 3
    assert result.winning_trades == 2
    assert result.losing_trades == 1
    assert result.win_rate == pytest.approx(2 / 3, abs=1e-9)
    assert result.gross_loss == pytest.approx(500.0, abs=1e-6)
    assert result.profit_factor == pytest.approx(1200.0 / 500.0, abs=1e-9)
    # total_pnl = 700; total_return = 700/100000
    assert result.total_return == pytest.approx(0.007, abs=1e-12)
    assert result.expectancy == pytest.approx((2 / 3) * 0.06 - (1 / 3) * 0.05, abs=1e-9)


def test_profit_factor_zero_when_no_losses():
    engine = SimpleBacktestEngine(initial_capital=100000.0, commission=0.0, slippage=0.0)
    base = datetime(2024, 1, 1)
    signals = [
        make_signal(base, SignalType.LONG, 100.0, position_size=10000.0),
        make_signal(base + timedelta(days=1), SignalType.EXIT_LONG, 110.0),
    ]
    data = make_data([100.0, 110.0], start="2024-01-01")
    strategy = StubStrategy(signals)
    result = engine.run(strategy, data, symbol="TEST")
    assert result.gross_loss == 0.0
    assert result.profit_factor == 0.0


def test_no_trades_zero_metrics():
    """No signals → empty result with zero money metrics (no div-by-zero)."""
    engine = SimpleBacktestEngine(initial_capital=100000.0)
    data = make_data([100.0, 101.0, 102.0], start="2024-01-01")
    strategy = StubStrategy([])
    result = engine.run(strategy, data, symbol="TEST")
    assert result.total_trades == 0
    assert result.total_return == 0.0
    assert result.gross_profit == 0.0
    assert result.gross_loss == 0.0
    assert result.profit_factor == 0.0


# ---------------------------------------------------------------------------
# error / empty paths
# ---------------------------------------------------------------------------

def test_no_data_returns_error_result():
    engine = SimpleBacktestEngine()
    strategy = StubStrategy([])
    result = engine.run(strategy, None, symbol="TEST")
    assert result.status == "error"
    assert result.reason == "no_data"
    assert result.bars_loaded == 0


def test_insufficient_bars_returns_error_result():
    engine = SimpleBacktestEngine()
    strategy = StubStrategy([])
    strategy.min_bars = 10
    data = make_data([100.0, 101.0], start="2024-01-01")
    result = engine.run(strategy, data, symbol="TEST")
    assert result.status == "error"
    assert result.reason == "insufficient_bars"
    assert result.bars_loaded == 2


def test_benchmark_return_from_close_prices():
    """benchmark_return = last_close/first_close - 1."""
    engine = SimpleBacktestEngine(initial_capital=100000.0, commission=0.0, slippage=0.0)
    base = datetime(2024, 1, 1)
    signals = [
        make_signal(base, SignalType.LONG, 100.0, position_size=10000.0),
        make_signal(base + timedelta(days=1), SignalType.EXIT_LONG, 110.0),
    ]
    data = make_data([100.0, 125.0], start="2024-01-01")  # +25% benchmark
    strategy = StubStrategy(signals)
    result = engine.run(strategy, data, symbol="TEST")
    assert result.benchmark_return == pytest.approx(0.25, abs=1e-12)
