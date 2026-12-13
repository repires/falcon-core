"""Provenance fields must survive engine -> record -> store -> API read.

Regression class: scheduler/seeder built BacktestRunRecord with provenance
only inside `parameters`, so the columns silently held defaults
(status='ok', metrics_reliable=1, bars_loaded=0) for failed/short runs.
"""

from datetime import date

import pandas as pd

from falcon_core.backtesting.engine import SimpleBacktestEngine
from falcon_core.backtesting.results_api import BacktestResultsStore, BacktestRunRecord


class _Params:
    def to_dict(self):
        return {}


class _StubStrategy:
    name = "stub"
    min_bars = 0
    params = _Params()

    def run(self, data, symbol):
        return []


def test_engine_no_data_carries_provenance():
    result = SimpleBacktestEngine().run(_StubStrategy(), pd.DataFrame(), symbol="AAPL")
    assert result.status == "error"
    assert result.reason == "no_data"
    assert result.bars_loaded == 0
    assert result.engine_used == "SimpleBacktestEngine"


def test_provenance_round_trips_through_store(tmp_path):
    store = BacktestResultsStore(db_path=str(tmp_path / "results.db"))
    store.store_backtest_run(BacktestRunRecord(
        strategy_name="stub", symbol="AAPL", trading_date=date.today(),
        status="error", reason="insufficient_bars", metrics_reliable=False,
        bars_loaded=3, engine_used="SimpleBacktestEngine", bar_frequency="5min",
    ))
    rows = store.get_recent_backtests(strategy_name="stub")
    assert len(rows) == 1
    row = rows[0]
    assert row["status"] == "error"
    assert row["reason"] == "insufficient_bars"
    assert row["metrics_reliable"] in (0, False)
    assert row["bars_loaded"] == 3
    assert row["engine_used"] == "SimpleBacktestEngine"
    assert row["bar_frequency"] == "5min"
