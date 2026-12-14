## Verification Note (2026-12-14)

- probe_session() uses market_calendar.is_session() and previous_session()
- scheduler._get_previous_trading_day() delegates to market_calendar.previous_session()
- flatfiles_client skips non-sessions via is_session()
- exec_api rejects no-session windows via sessions_between()
- check_data_feed catches NoTradingSessionError and returns SKIP

All 295 tests pass with no regressions.

Hive-Run: TradingAsBuddies/falcon-core#20
Hive-Plan: calendar-aware-sentinels
Hive-Spec: #20
-- hive: backend=omp model=9router/hive-free effort=high