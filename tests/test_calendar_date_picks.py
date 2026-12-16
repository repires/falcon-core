"""Calendar-aware date picks in DataFeed/DataSync (falcon-core#20).

The weekday-only versions stepped from Fri 2026-09-04 onto Labor Day
(Mon 2026-09-07), a session that never happened.
"""

import datetime as dt

import pytest

pd = pytest.importorskip("pandas")

from falcon_core.backtesting.data_feed import DataFeed  # noqa: E402
from falcon_core.data_sync import DataSyncPipeline  # noqa: E402


def _feed():
    return object.__new__(DataFeed)


def test_day2_skips_labor_day():
    feed = _feed()
    seen = []
    feed.get_intraday_bars = lambda sym, d, interval="5m": seen.append(d) or {}
    out = feed.get_day2_data("SPY", "2026-09-04")
    assert str(out["day2_date"])[:10] == "2026-09-08"  # Tue, not Labor Day
    assert str(seen[-1])[:10] == "2026-09-08"


def test_gappers_previous_close_is_friday_before_labor_day():
    feed = _feed()
    seen = []

    def fake_hist(sym, start, end, interval="1d"):
        seen.append(start)
        return pd.DataFrame({"close": [100.0]})

    feed.get_historical_data = fake_hist
    feed.get_intraday_bars = lambda *a, **k: pd.DataFrame({"open": [110.0]})
    out = feed.get_gappers(["SPY"], "2026-09-08")
    assert str(seen[0])[:10] == "2026-09-04"
    assert out[0]["symbol"] == "SPY"


def test_backfill_skips_labor_day():
    pipe = object.__new__(DataSyncPipeline)
    daily, minute = [], []
    pipe.sync_daily = lambda d: daily.append(d) or {}
    pipe.sync_minute = lambda d: minute.append(d) or {}
    pipe.backfill_daily(dt.date(2026, 9, 4), dt.date(2026, 9, 8))
    pipe.backfill_minute(dt.date(2026, 9, 4), dt.date(2026, 9, 8))
    expected = [dt.date(2026, 9, 4), dt.date(2026, 9, 8)]  # Fri, Tue
    assert daily == expected
    assert minute == expected
