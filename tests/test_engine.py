"""Tests for SimpleBacktestEngine money-handling (#22)."""
import os, sys
from datetime import datetime, timedelta, date as date_type

import numpy as np
import pandas as pd
import pytest

from falcon_core.backtesting.engine import SimpleBacktestEngine
from falcon_core.backtesting.strategies.base import BaseStrategy, Signal, SignalType, StrategyParams
from falcon_core.metrics import daily_equity_curve, simple_returns, sharpe_ratio, max_drawdown


def make_price_data(n=5, start=100.0, seed=0):
    """Build OHLCV DataFrame with DatetimeIndex for n daily bars."""
    rng = np.random.default_rng(seed)
    dates = pd.date_range("2024-01-01", periods=n, freq="D")  # Mon-Fri
    close = start + np.arange(n, dtype=float)  # 100,101,...
    o = close - rng.uniform(0.5, 1.5, n)
    h = close + rng.uniform(0.5, 1.5, n)
    l = close - rng.uniform(0.5, 1.5, n)
    vol = rng.integers(1000, 5000, n)
    df = pd.DataFrame(
        {"open": o, "high": h, "low": l, "close": close, "volume": vol},
        index=dates,
    )
    return df


class FakeStrategy(BaseStrategy):
    """Minimal concrete subclass of BaseStrategy for test scaffolding."""

    def __init__(self, signals, params=None):
        self._signals = signals
        self._params = params if params is not None else StrategyParams()


    @property
    def name(self):
        return "fake"

    @property
    def params(self):
        return self._params
    def generate_signals(self, data):
        return list(self._signals)


    def run(self, data, symbol="TEST"):
        return list(self._signals)


# ── Helpers ──────────────────────────────────────────────────────────
def make_signals(timestamp, side="long", price=100.0, size=10000.0):
    """Return a Signal matching BaseStrategy.run() expectations."""
    if side == "long":
        st = SignalType.LONG
    else:
        st = SignalType.SHORT
    return Signal(
        signal_type=st,
        price=price,
        timestamp=timestamp,
        position_size=size,
        stop_loss=None,
        take_profit=None,
        confidence=1.0,
        symbol="TEST",
    )


def make_exit_signal(timestamp, side="long", price=100.0, size=10000.0):
    """Return an EXIT signal matching BaseStrategy.run() expectations."""
    if side == "long":
        st = SignalType.EXIT_LONG
    else:
        st = SignalType.EXIT_SHORT
    return Signal(
        signal_type=st,
        price=price,
        timestamp=timestamp,
        position_size=size,
        stop_loss=None,
        take_profit=None,
        confidence=1.0,
        symbol="TEST",
    )


# ── Test cases ──────────────────────────────────────────────────────
def test_engine_long_win_pnl_accounts_for_commission_and_slippage():
    """Single long trade: verify entry/exit prices, PnL and total_return."""
    data = make_price_data()
    strat = FakeStrategy(
        [
            make_signals(datetime(2024, 1, 1, 10, 0), "long", 100.0, 10000.0),
            make_exit_signal(datetime(2024, 1, 2, 10, 0), "long", 102.0, 10000.0),
        ]
    )
    engine = SimpleBacktestEngine(
        initial_capital=100000.0, commission=0.001, slippage=0.001
    )
    result = engine.run(strat, data, symbol="TEST")
    assert result.total_trades == 1
    t = result.trades.iloc[0]
    # entry = price*(1+slippage)+price*commission  => 100*1.001+100*0.001 = 100.2
    assert t.entry_price == pytest.approx(100.2)
    # exit = price*(1-slippage)-price*commission => 102*0.999-102*0.001 = 101.796
    assert t.exit_price == pytest.approx(101.796)
    assert t["size"] == pytest.approx(10000.0)
    assert t.pnl_pct == pytest.approx(0.015928143712574887)
    assert t.pnl_dollar == pytest.approx(159.28143712574888)
    assert t.direction == "long"
    # Actually total_return = pnl_dollar / initial_capital = 159.28/100000
    assert result.total_return == pytest.approx(159.28143712574888 / 100000.0)


def test_engine_long_loss_pnl():
    """Single long trade with price decline: loss PnL and metrics."""
    data = make_price_data()
    strat = FakeStrategy(
        [
            make_signals(datetime(2024, 1, 1, 10, 0), "long", 103.0, 10000.0),
            make_exit_signal(datetime(2024, 1, 2, 10, 0), "long", 100.0, 10000.0),
        ]
    )
    engine = SimpleBacktestEngine(
        initial_capital=100000.0, commission=0.001, slippage=0.001
    )
    result = engine.run(strat, data, symbol="TEST")
    assert result.total_trades == 1
    t = result.trades.iloc[0]
    # entry = 103*1.002 = 103.206; exit = 100*0.998 = 99.8
    assert t.entry_price == pytest.approx(103.206)
    assert t.exit_price == pytest.approx(99.8)
    assert t.pnl_pct == pytest.approx(-0.033001957250547234)
    assert t.pnl_dollar == pytest.approx(-330.01957250547235)


def test_engine_short_win_pnl():
    """Single short trade capturing a price decline: win PnL."""
    data = make_price_data()
    strat = FakeStrategy(
        [
            make_signals(datetime(2024, 1, 1, 10, 0), "short", 90.0, 10000.0),
            make_exit_signal(datetime(2024, 1, 2, 10, 0), "short", 85.0, 10000.0),
        ]
    )
    engine = SimpleBacktestEngine(
        initial_capital=100000.0, commission=0.001, slippage=0.001
    )
    result = engine.run(strat, data, symbol="TEST")
    assert result.total_trades == 1
    t = result.trades.iloc[0]
    # short entry = price*(1-slippage)-price*commission = 90*0.998 = 89.82
    # short exit = price*(1+slippage)+price*commission = 85*1.002 = 85.17
    assert t.entry_price == pytest.approx(89.82)
    assert t.exit_price == pytest.approx(85.17)
    assert t.pnl_pct == pytest.approx(0.05177020708082839)
    assert t.pnl_dollar == pytest.approx(517.7020708082839)
    assert t.direction == "short"


def test_engine_short_loss_pnl():
    """Single short trade with price increase: loss PnL."""
    data = make_price_data()
    strat = FakeStrategy(
        [
            make_signals(datetime(2024, 1, 1, 10, 0), "short", 90.0, 10000.0),
            make_exit_signal(datetime(2024, 1, 2, 10, 0), "short", 95.0, 10000.0),
        ]
    )
    engine = SimpleBacktestEngine(
        initial_capital=100000.0, commission=0.001, slippage=0.001
    )
    result = engine.run(strat, data, symbol="TEST")
    assert result.total_trades == 1
    t = result.trades.iloc[0]
    # exit = 95*1.002 = 95.19; pnl = (89.82-95.19)/89.82 = -0.059786239144956475
    assert t.entry_price == pytest.approx(89.82)
    assert t.exit_price == pytest.approx(95.19)
    assert t.pnl_pct == pytest.approx(-0.059786239144956475)
    assert t.pnl_dollar == pytest.approx(-597.8623914495647)
    assert t.direction == "short"


def test_engine_multiple_trades_total_return_cross_checks():
    """Four trades (2 long win/loss + 2 short win/loss) — full metrics cross-check."""
    data = make_price_data()
    signals = [
        make_signals(datetime(2024, 1, 1, 10, 0), "long", 100.0, 10000.0),  # win
        make_exit_signal(datetime(2024, 1, 2, 10, 0), "long", 102.0, 10000.0),
        make_signals(datetime(2024, 1, 2, 10, 0), "long", 103.0, 10000.0),  # loss
        make_exit_signal(datetime(2024, 1, 3, 10, 0), "long", 100.0, 10000.0),
        make_signals(datetime(2024, 1, 3, 10, 0), "short", 90.0, 10000.0),  # win
        make_exit_signal(datetime(2024, 1, 4, 10, 0), "short", 85.0, 10000.0),
        make_signals(datetime(2024, 1, 4, 10, 0), "short", 90.0, 10000.0),  # loss
        make_exit_signal(datetime(2024, 1, 5, 10, 0), "short", 95.0, 10000.0),
    ]
    strat = FakeStrategy(signals)
    engine = SimpleBacktestEngine(
        initial_capital=100000.0, commission=0.001, slippage=0.001
    )
    result = engine.run(strat, data, symbol="TEST")
    assert result.total_trades == 4

    # total_return = sum(pnl_dollar)/initial_capital
    expected_total = (159.28143712574888
                      - 330.01957250547235
                      + 517.7020708082839
                      - 597.8623914495647) / 100000.0
    assert result.total_return == pytest.approx(expected_total)

    # win_rate
    assert result.win_rate == pytest.approx(0.5)

    # profit_factor = gross_profit/gross_loss
    assert result.profit_factor == pytest.approx(0.7296008913121171)

    # expectancy = win_rate*avg_win - (1-win-rate)*avg_loss
    assert result.expectancy == pytest.approx(-0.006272461400525106)

    # annual_return with days=4
    days = 4
    years = days / 365.25
    expected_annual = ((1 + expected_total) ** (1 / years)) - 1
    assert result.annual_return == pytest.approx(expected_annual)

    # benchmark_return = close[-1]/close[0] - 1
    assert result.benchmark_return == pytest.approx(0.04)

    # Sharpe cross-check: daily_equity_curve from realized exits,
    # simple_returns, sharpe_ratio -> (value, reliable)
    realized = [
        (datetime(2024, 1, 2, 10, 0), 159.28143712574888),
        (datetime(2024, 1, 3, 10, 0), -330.01957250547235),
        (datetime(2024, 1, 4, 10, 0), 517.7020708082839),
        (datetime(2024, 1, 5, 10, 0), -597.8623914495648),
    ]
    session_dates = [date_type(2024, 1, 1),
                     date_type(2024, 1, 2),
                     date_type(2024, 1, 3),
                     date_type(2024, 1, 4),
                     date_type(2024, 1, 5)]
    curve = daily_equity_curve(100000.0, realized, session_dates)
    eq_vals = [v for _, v in curve]
    daily_ret = simple_returns(eq_vals)
    sharpe, _ = sharpe_ratio(daily_ret)
    assert result.sharpe_ratio == pytest.approx(sharpe)

    # Max drawdown from equity curve expanding max (trade-indexed)
    equity = [100000.0]
    for _, pnl in realized:
        equity.append(equity[-1] + pnl)
    rolling_max = equity[0]
    worst = 0.0
    for v in equity:
        if v > rolling_max:
            rolling_max = v
        dd = (rolling_max - v) / rolling_max if rolling_max else 0
        if dd > worst:
            worst = dd
    assert result.max_drawdown == pytest.approx(abs(worst))


def test_engine_empty_signals_zero_return():
    """No signals → total_return 0.0 and no trades."""
    data = make_price_data()
    strat = FakeStrategy([])
    engine = SimpleBacktestEngine(
        initial_capital=100000.0, commission=0.001, slippage=0.001
    )
    result = engine.run(strat, data, symbol="TEST")
    assert result.total_trades == 0
    assert result.total_return == pytest.approx(0.0)
    assert result.win_rate == pytest.approx(0.0)


def test_engine_insufficient_bars():
    """Fewer than min_bars bars → error with reason insufficient_bars."""
    data = make_price_data(n=3)
    strat = FakeStrategy([])
    strat.min_bars = 10
    engine = SimpleBacktestEngine(
        initial_capital=100000.0, commission=0.001, slippage=0.001
    )
    result = engine.run(strat, data, symbol="TEST")
    assert result.status == "error"
    assert result.reason == "insufficient_bars"
