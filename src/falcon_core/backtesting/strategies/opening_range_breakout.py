"""Opening range breakout: long a close above the opening range high."""

import pandas as pd

from falcon_core.backtesting.strategies.base import BaseStrategy, Signal, SignalType


class OpeningRangeBreakoutStrategy(BaseStrategy):
    name = "opening_range_breakout"
    description = "Long the first close above the first-15-minutes range high; exit below the range midpoint."
    trading_style = "intraday_breakout"

    RANGE_MINUTES = 15

    def generate_signals(self, data: pd.DataFrame) -> list[Signal]:
        signals: list[Signal] = []
        if len(data) < 2 or not isinstance(data.index, pd.DatetimeIndex):
            return signals

        start = data.index[0]
        range_end = start + pd.Timedelta(minutes=self.RANGE_MINUTES)
        opening = data[data.index < range_end]
        if opening.empty:
            return signals

        high = float(opening["high"].max())
        low = float(opening["low"].min())
        midpoint = (high + low) / 2
        in_position = False

        for ts, row in data[data.index >= range_end].iterrows():
            price = float(row["close"])
            if in_position:
                if price < midpoint:
                    signals.append(Signal(
                        timestamp=ts, signal_type=SignalType.EXIT_LONG,
                        price=price, symbol="", confidence=0.6,
                        reason="close below opening range midpoint",
                    ))
                    in_position = False
                continue

            if price > high:
                signals.append(Signal(
                    timestamp=ts, signal_type=SignalType.LONG,
                    price=price, symbol="", confidence=0.65,
                    stop_loss=low,
                    take_profit=price + (high - low) * self.params.risk_reward_ratio,
                    reason="close above opening range high",
                ))
                in_position = True

        return signals
