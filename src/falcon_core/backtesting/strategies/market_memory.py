"""Market memory: trade breaks of levels the opening session established."""

import pandas as pd

from falcon_core.backtesting.strategies.base import BaseStrategy, Signal, SignalType


class MarketMemoryStrategy(BaseStrategy):
    name = "market_memory"
    description = "Long the first break of the opening hour's high after that hour has printed."
    trading_style = "intraday_breakout"

    MEMORY_MINUTES = 60

    def generate_signals(self, data: pd.DataFrame) -> list[Signal]:
        signals: list[Signal] = []
        if len(data) < 2 or not isinstance(data.index, pd.DatetimeIndex):
            return signals

        start = data.index[0]
        memory_end = start + pd.Timedelta(minutes=self.MEMORY_MINUTES)
        opening = data[data.index < memory_end]
        if opening.empty:
            return signals

        level = float(opening["high"].max())
        in_position = False

        for ts, row in data[data.index >= memory_end].iterrows():
            price = float(row["close"])
            if in_position:
                if price < level:
                    signals.append(Signal(
                        timestamp=ts, signal_type=SignalType.EXIT_LONG,
                        price=price, symbol="", confidence=0.6,
                        reason="close back below remembered opening high",
                    ))
                    in_position = False
                continue

            if price > level:
                signals.append(Signal(
                    timestamp=ts, signal_type=SignalType.LONG,
                    price=price, symbol="", confidence=0.6,
                    stop_loss=level - (level - float(row["low"])),
                    take_profit=price * (1 + self.params.default_stop_loss_pct * self.params.risk_reward_ratio),
                    reason="first close above opening-hour high (market memory level)",
                ))
                in_position = True

        return signals
