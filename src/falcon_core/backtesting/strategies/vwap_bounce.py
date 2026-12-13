"""VWAP bounce: long when price dips below VWAP and reclaims it."""

import pandas as pd

from falcon_core.backtesting.strategies.base import BaseStrategy, Signal, SignalType


class VwapBounceStrategy(BaseStrategy):
    name = "vwap_bounce"
    description = "Long a reclaim of session VWAP after a dip below it; exit on a close back below VWAP."
    trading_style = "mean_reversion"

    def generate_signals(self, data: pd.DataFrame) -> list[Signal]:
        signals: list[Signal] = []
        if len(data) < 15:
            return signals

        typical = (data["high"] + data["low"] + data["close"]) / 3
        if isinstance(data.index, pd.DatetimeIndex):
            day = data.index.normalize()
            cum_vol = data["volume"].groupby(day).cumsum()
            cum_pv = (typical * data["volume"]).groupby(day).cumsum()
        else:
            cum_vol = data["volume"].cumsum()
            cum_pv = (typical * data["volume"]).cumsum()
        vwap = cum_pv / cum_vol.replace(0, pd.NA)

        in_position = False
        was_below = False

        for i in range(len(data)):
            if pd.isna(vwap.iloc[i]):
                continue
            price = float(data["close"].iloc[i])
            level = float(vwap.iloc[i])

            if in_position:
                if price < level:
                    signals.append(Signal(
                        timestamp=data.index[i], signal_type=SignalType.EXIT_LONG,
                        price=price, symbol="", confidence=0.6,
                        reason="close back below VWAP",
                    ))
                    in_position = False
                    was_below = False
                continue

            if price < level:
                was_below = True
            elif was_below and price > level:
                signals.append(Signal(
                    timestamp=data.index[i], signal_type=SignalType.LONG,
                    price=price, symbol="", confidence=0.6,
                    stop_loss=price * (1 - self.params.default_stop_loss_pct),
                    take_profit=price * (1 + self.params.default_stop_loss_pct * self.params.risk_reward_ratio),
                    reason="price reclaimed VWAP after dipping below it",
                ))
                in_position = True
                was_below = False

        return signals
