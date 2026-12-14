"""Microstructure momentum: long on thin-spread, rising-volume ticks near the bar high."""

import pandas as pd

from falcon_core.backtesting.strategies.base import BaseStrategy, Signal, SignalType


class MicrostructureMomentumStrategy(BaseStrategy):
    name = "microstructure_momentum"
    description = "Long bars closing near their high on above-average volume with a tight spread."
    trading_style = "scalp"

    SPREAD_MAX_PCT = 0.002      # (high-low)/close must be < 0.2%
    VOLUME_MULT = 1.3           # volume must exceed 1.3x the 20-bar average

    def generate_signals(self, data: pd.DataFrame) -> list[Signal]:
        signals: list[Signal] = []
        if len(data) < 21:
            return signals

        volume_sma = data["volume"].rolling(20).mean()
        close = data["close"]

        in_position = False

        for i in range(len(data)):
            if pd.isna(volume_sma.iloc[i]):
                continue
            row = data.iloc[i]
            high = float(row["high"])
            low = float(row["low"])
            close_price = float(row["close"])
            price = close_price
            rng = high - low

            if in_position:
                if close_price < float(data["close"].iloc[i - 1]):
                    signals.append(Signal(
                        timestamp=data.index[i], signal_type=SignalType.EXIT_LONG,
                        price=price, symbol="", confidence=0.6,
                        reason="close fell below prior close",
                    ))
                    in_position = False
                continue

            vol_sma = float(volume_sma.iloc[i])
            spread_pct = rng / close_price if close_price else 0.0
            tight = spread_pct < self.SPREAD_MAX_PCT
            strong_vol = float(row["volume"]) > self.VOLUME_MULT * vol_sma
            near_high = close_price > low + 0.7 * rng if rng > 0 else False

            if tight and strong_vol and near_high and close_price > float(close.iloc[i - 1]):
                signals.append(Signal(
                    timestamp=data.index[i], signal_type=SignalType.LONG,
                    price=price, symbol="", confidence=0.6,
                    stop_loss=price * (1 - self.params.default_stop_loss_pct),
                    take_profit=price * (1 + self.params.default_stop_loss_pct * self.params.risk_reward_ratio),
                    reason="tight spread, elevated volume, close near bar high",
                ))
                in_position = True

        return signals
