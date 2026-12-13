"""Volatility squeeze: long a close above the upper Bollinger band after a low-bandwidth squeeze."""

import pandas as pd
import numpy as np

from falcon_core.backtesting.strategies.base import BaseStrategy, Signal, SignalType


class VolatilitySqueezeStrategy(BaseStrategy):
    name = "volatility_squeeze"
    description = "Long a breakout above Bollinger upper band after a squeeze (narrow bands vs history)."
    trading_style = "breakout"

    BB_PERIOD = 20
    BB_STD = 2.0
    SQUEEZE_PERIOD = 20
    SQUEEZE_PCTILE = 20  # band width below 20th percentile counts as squeezed

    def calculate_indicators(self, data: pd.DataFrame):
        indicators = super().calculate_indicators(data)
        close = data["close"]
        sma = close.rolling(self.BB_PERIOD).mean()
        std = close.rolling(self.BB_PERIOD).std()
        indicators["bb_upper"] = sma + self.BB_STD * std
        indicators["bb_lower"] = sma - self.BB_STD * std
        indicators["band_width"] = (indicators["bb_upper"] - indicators["bb_lower"]) / sma
        return indicators

    def generate_signals(self, data: pd.DataFrame) -> list[Signal]:
        signals: list[Signal] = []
        if len(data) < self.BB_PERIOD + self.SQUEEZE_PERIOD:
            return signals

        indicators = self.calculate_indicators(data)
        upper = indicators["bb_upper"]
        width = indicators["band_width"]
        width_threshold = width.rolling(self.SQUEEZE_PERIOD).quantile(self.SQUEEZE_PCTILE / 100.0)

        in_position = False
        squeezed = False

        for i in range(len(data)):
            if pd.isna(width.iloc[i]) or pd.isna(width_threshold.iloc[i]):
                squeezed = False
                continue
            price = float(data["close"].iloc[i])
            level = float(upper.iloc[i])

            if in_position:
                if price < level:
                    signals.append(Signal(
                        timestamp=data.index[i], signal_type=SignalType.EXIT_LONG,
                        price=price, symbol="", confidence=0.6,
                        reason="close back below upper Bollinger band",
                    ))
                    in_position = False
                continue

            if width.iloc[i] <= float(width_threshold.iloc[i]):
                squeezed = True
            elif squeezed and price > level:
                signals.append(Signal(
                    timestamp=data.index[i], signal_type=SignalType.LONG,
                    price=price, symbol="", confidence=0.65,
                    stop_loss=price * (1 - self.params.default_stop_loss_pct),
                    take_profit=price * (1 + self.params.default_stop_loss_pct * self.params.risk_reward_ratio),
                    reason="breakout above upper band after volatility squeeze",
                ))
                in_position = True
                squeezed = False

        return signals
