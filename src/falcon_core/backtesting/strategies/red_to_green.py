"""Red to green: long on first green close after red session."""

import pandas as pd

from falcon_core.backtesting.strategies.base import BaseStrategy, Signal, SignalType


class RedToGreenStrategy(BaseStrategy):
    name = "red_to_green"
    description = "Long the first green candle that closes above the prior close after a red candle."
    trading_style = "mean_reversion"

    def generate_signals(self, data: pd.DataFrame) -> list[Signal]:
        signals: list[Signal] = []
        if len(data) < 2:
            return signals

        prev_close = None
        was_red = False
        in_position = False

        for i in range(len(data)):
            row = data.iloc[i]
            open_price = float(row["open"])
            close = float(row["close"])

            if in_position:
                if close < open_price:
                    signals.append(Signal(
                        timestamp=data.index[i], signal_type=SignalType.EXIT_LONG,
                        price=close, symbol="", confidence=0.6,
                        reason="turned red, exit long",
                    ))
                    in_position = False
            elif prev_close is not None and was_red and close > open_price and close > prev_close:
                signals.append(Signal(
                    timestamp=data.index[i], signal_type=SignalType.LONG,
                    price=close, symbol="", confidence=0.65,
                    stop_loss=close * (1 - self.params.default_stop_loss_pct),
                    take_profit=close * (1 + self.params.default_stop_loss_pct * self.params.risk_reward_ratio),
                    reason="first green close above prior close after red candle",
                ))
                in_position = True
                was_red = False
            elif close < open_price:
                was_red = True

            prev_close = close

        return signals
