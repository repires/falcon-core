"""ATR breakout: close above the prior N-bar high by an ATR-scaled margin."""

import pandas as pd

from falcon_core.backtesting.strategies.base import BaseStrategy, Signal, SignalType


class AtrBreakoutStrategy(BaseStrategy):
    name = "atr_breakout"
    description = "Long when price closes above the prior 20-bar high; exit on a close 1 ATR below the high."
    trading_style = "trend_breakout"

    LOOKBACK = 20

    def calculate_indicators(self, data: pd.DataFrame):
        indicators = super().calculate_indicators(data)
        indicators["prior_high"] = data["high"].rolling(self.LOOKBACK).max().shift(1)
        return indicators

    def generate_signals(self, data: pd.DataFrame) -> list[Signal]:
        signals: list[Signal] = []
        if len(data) < self.LOOKBACK + 1:
            return signals

        prior_high = data["high"].rolling(self.LOOKBACK).max().shift(1)
        atr = self.get_indicator("atr")
        in_position = False

        for i in range(len(data)):
            price = float(data["close"].iloc[i])
            level = prior_high.iloc[i]
            if pd.isna(level):
                continue

            if in_position:
                cutoff = float(level) - (float(atr.iloc[i]) if atr is not None and not pd.isna(atr.iloc[i]) else 0.0)
                if price < cutoff:
                    signals.append(Signal(
                        timestamp=data.index[i], signal_type=SignalType.EXIT_LONG,
                        price=price, symbol="", confidence=0.6,
                        reason="close below prior high minus 1 ATR",
                    ))
                    in_position = False
                continue

            if price > float(level):
                signals.append(Signal(
                    timestamp=data.index[i], signal_type=SignalType.LONG,
                    price=price, symbol="", confidence=0.65,
                    stop_loss=price * (1 - self.params.default_stop_loss_pct),
                    take_profit=price * (1 + self.params.default_stop_loss_pct * self.params.risk_reward_ratio),
                    reason=f"close above prior {self.LOOKBACK}-bar high",
                ))
                in_position = True

        return signals
