"""One-candle rule: a single strong candle breaking the prior candle's high."""

import pandas as pd

from falcon_core.backtesting.strategies.base import BaseStrategy, Signal, SignalType


class OneCandleRuleStrategy(BaseStrategy):
    name = "one_candle_rule"
    description = "Long when one strong green candle closes above the prior candle high on heavy volume."
    trading_style = "intraday_momentum"

    MIN_BODY_PCT = 0.5        # body must be >= 50% of the candle range
    VOLUME_MULT = 1.5         # volume must exceed 1.5x the 20-bar average

    def generate_signals(self, data: pd.DataFrame) -> list[Signal]:
        signals: list[Signal] = []
        if len(data) < 21:
            return signals

        volume_sma = data["volume"].rolling(20).mean()
        in_position = False

        for i in range(1, len(data)):
            row, prev = data.iloc[i], data.iloc[i - 1]
            price = float(row["close"])

            if in_position:
                if price < float(prev["open"]):
                    signals.append(Signal(
                        timestamp=data.index[i], signal_type=SignalType.EXIT_LONG,
                        price=price, symbol="", confidence=0.6,
                        reason="close below entry candle open",
                    ))
                    in_position = False
                continue

            rng = float(row["high"]) - float(row["low"])
            if rng <= 0:
                continue
            body = price - float(row["open"])
            if body <= 0 or body / rng < self.MIN_BODY_PCT:
                continue
            if price <= float(prev["high"]):
                continue
            vol_sma = volume_sma.iloc[i]
            if pd.isna(vol_sma) or float(row["volume"]) < self.VOLUME_MULT * float(vol_sma):
                continue

            signals.append(Signal(
                timestamp=data.index[i], signal_type=SignalType.LONG,
                price=price, symbol="", confidence=0.65,
                stop_loss=price * (1 - self.params.default_stop_loss_pct),
                take_profit=price * (1 + self.params.default_stop_loss_pct * self.params.risk_reward_ratio),
                reason="one strong candle broke prior high on heavy volume",
            ))
            in_position = True

        return signals
