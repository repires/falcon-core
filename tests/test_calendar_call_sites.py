"""The call sites that still picked dates by weekday alone.

The 2026-09-10 review (falcon-core#20) swept ``scheduler``, the flat-files
clients, ``exec_api`` and the flat-file sentinels onto ``market_calendar``.
These are the ones that were left: a weekday test cannot tell Labor Day from
any other Monday, so a holiday still read as "the market is open and the feed
is empty" -- a false FAIL/WARN, or a probe date on a closed session.
"""

import datetime as dt
from types import SimpleNamespace

import pandas as pd
import pytest

from falcon_core.backtesting.data_feed import DataFeed
from falcon_core.sentinel import base as sentinel_base
from falcon_core.sentinel import check_backtest_engine as engine_check
from falcon_core.sentinel import check_data_feed as feed_check
from falcon_core.sentinel import check_market_page as page_check
from falcon_core.sentinel.base import SentinelStatus

LABOR_DAY = dt.date(2026, 9, 7)


class _Resp:
    """Stand-in for a requests response."""

    def __init__(self, payload, status_code=200):
        self.status_code = status_code
        self._payload = payload

    def json(self):
        return self._payload


def _pin_date(monkeypatch, module, day):
    """Pin ``module.date.today()`` to `day`.

    These checks only ever call ``date.today()``; subclassing keeps every other
    ``date`` behaviour intact.
    """
    pinned = type("PinnedDate", (dt.date,), {"today": classmethod(lambda cls: day)})
    monkeypatch.setattr(module, "date", pinned)
    return pinned


def _pin_base_today(monkeypatch, day):
    """Pin ``probe_session``'s notion of today, which lives in sentinel.base."""
    class _FakeDate(dt.date):
        @classmethod
        def today(cls):
            return day

    class _FakeDateTime:
        date = _FakeDate
        datetime = dt.datetime
        timedelta = dt.timedelta

    monkeypatch.setattr(sentinel_base, "_dt", _FakeDateTime())


# --------------------------------------------------------------------------
# DataFeed date picks
# --------------------------------------------------------------------------

def test_get_day2_data_uses_the_next_session():
    """Day 2 of a move is the next session; 2026-09-07 must not be it."""
    feed = DataFeed.__new__(DataFeed)   # __init__ walks the environment
    asked = []

    def fake_intraday(symbol, trading_date, interval="5m", **kwargs):
        asked.append(trading_date)
        return pd.DataFrame()

    feed.get_intraday_bars = fake_intraday
    out = feed.get_day2_data("SPY", "2026-09-04")

    assert out["day1_date"].date() == dt.date(2026, 9, 4)
    assert out["day2_date"] == dt.date(2026, 9, 8)
    assert LABOR_DAY not in asked, "probed the closed session"


def test_get_gappers_uses_the_previous_session():
    """The previous close comes from the session before, not the day before."""
    feed = DataFeed.__new__(DataFeed)
    asked = []

    def fake_historical(symbol, start, end, interval="1d", **kwargs):
        asked.append(start)
        return pd.DataFrame()

    feed.get_historical_data = fake_historical
    feed.get_gappers(["SPY"], "2026-09-08")

    asked_prev = asked[0]
    if isinstance(asked_prev, dt.datetime):
        asked_prev = asked_prev.date()
    assert asked_prev == dt.date(2026, 9, 4)


# --------------------------------------------------------------------------
# Data sync
# --------------------------------------------------------------------------

def test_backfill_skips_the_holiday_between_two_sessions():
    """Backfilling 09-04..09-09 fetched Labor Day's empty key and still does."""
    from falcon_core.data_sync import DataSyncPipeline

    pipeline = DataSyncPipeline.__new__(DataSyncPipeline)   # __init__ needs a DB
    asked = []
    pipeline.sync_daily = lambda d: asked.append(d) or {"date": d}

    pipeline.backfill_daily(dt.date(2026, 9, 4), dt.date(2026, 9, 9))

    assert asked == [
        dt.date(2026, 9, 4), dt.date(2026, 9, 8), dt.date(2026, 9, 9),
    ], asked


def test_backfill_minute_skips_the_holiday_between_two_sessions():
    from falcon_core.data_sync import DataSyncPipeline

    pipeline = DataSyncPipeline.__new__(DataSyncPipeline)
    asked = []
    pipeline.sync_minute = lambda d: asked.append(d) or {"date": d}

    pipeline.backfill_minute(dt.date(2026, 9, 4), dt.date(2026, 9, 9))

    assert asked == [
        dt.date(2026, 9, 4), dt.date(2026, 9, 8), dt.date(2026, 9, 9),
    ], asked


# --------------------------------------------------------------------------
# Sentinels
# --------------------------------------------------------------------------

def _fake_feed_and_db(monkeypatch, seen):
    class FakeDb:
        def execute(self, *args, **kwargs):
            return {"strategy_name": "probe", "strategy_code": "class Probe: pass"}

    class FakeFeed:
        def __init__(self, *args, **kwargs):
            pass

        def get_historical_data(self, symbol, start, end, interval="1d"):
            seen["start"], seen["end"] = start, end
            return pd.DataFrame({
                "open": [1.0], "high": [1.0], "low": [1.0],
                "close": [1.0], "volume": [100],
            })

    class FakeEngine:
        def run(self, strategy, data, symbol):
            return SimpleNamespace(total_return=0.0, total_trades=0)

    monkeypatch.setattr("falcon_core.backtesting.data_feed.DataFeed", FakeFeed)
    monkeypatch.setattr("falcon_core.get_db_manager", lambda *a, **kw: FakeDb())
    monkeypatch.setattr(
        "falcon_core.backtesting.strategy_loader.load_strategy_from_code",
        lambda code, name: type("Probe", (), {}),
    )
    monkeypatch.setattr("falcon_core.backtesting.engine.create_engine", FakeEngine)


def test_backtest_engine_probe_window_skips_labor_day(monkeypatch):
    """Three days back from 2026-09-10 is Labor Day; the probe was on it."""
    _pin_base_today(monkeypatch, dt.date(2026, 9, 10))
    seen = {}
    _fake_feed_and_db(monkeypatch, seen)

    result = engine_check.BacktestEngineSentinel().check()

    assert seen == {"start": "2026-08-28", "end": "2026-09-04"}, seen
    assert result.status == SentinelStatus.PASS


def test_polygon_minute_sentinel_skips_a_holiday(monkeypatch):
    """No minute bars on a session-less day is SKIP, not a WARN."""
    _pin_date(monkeypatch, feed_check, LABOR_DAY)
    monkeypatch.setenv("MASSIVE_API_KEY", "test")
    monkeypatch.setattr("requests.get", lambda *a, **kw: _Resp({"results": []}))

    result = feed_check.PolygonMinuteSentinel().check()

    assert result.status == SentinelStatus.SKIP
    assert "not a trading session" in result.reason


def test_polygon_minute_stale_bars_on_a_holiday_are_expected(monkeypatch):
    """A session-less day's newest bar is the previous close; that is not WARN."""
    _pin_date(monkeypatch, feed_check, LABOR_DAY)
    monkeypatch.setenv("MASSIVE_API_KEY", "test")
    stale = int((dt.datetime.utcnow() - dt.timedelta(hours=3)).timestamp() * 1000)
    monkeypatch.setattr(
        "requests.get",
        lambda *a, **kw: _Resp({"results": [{"t": stale, "c": 100.0, "v": 10}]}),
    )

    result = feed_check.PolygonMinuteSentinel().check()

    assert result.status == SentinelStatus.PASS
    assert "market closed" in result.reason


def test_market_page_does_not_call_a_holiday_a_data_failure(monkeypatch):
    """Four symbols with no bars on Labor Day read as FAIL; that is a holiday."""
    _pin_date(monkeypatch, page_check, LABOR_DAY)
    monkeypatch.setenv("MASSIVE_API_KEY", "test")
    monkeypatch.setenv("FALCON_API_TOKEN", "test")

    indicators = {
        sym: {"current": 100.0, "prev_close": 99.0}
        for sym in page_check.SYMBOLS
    }

    def fake_get(url, *args, **kwargs):
        if "/api/market" in url:
            return _Resp({"indicators": indicators})
        return _Resp({"results": []})          # the market was shut

    monkeypatch.setattr("requests.get", fake_get)

    result = page_check.MarketPageSentinel().check()

    assert result.status == SentinelStatus.PASS
    assert all("market closed" in c for c in result.details["checked"])
    assert len(result.details["checked"]) == len(page_check.SYMBOLS)