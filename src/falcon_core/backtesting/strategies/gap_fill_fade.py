"""Gap fill fade: fade an opening gap and target the prior close."""

import pandas as pd

from falcon_core.backtesting.strategies.base import BaseStrategy, Signal, SignalType


class GapFillFadeStrategy(BaseStrategy):
    name = "gap_fill_fade"
    description = "Long a down gap that retraces toward the prior close; short an up gap doing the same."
    trading_style = "mean_reversion"

    GAP_MIN_PCT = 0.01        # gap must be at least 1% of prior close
    FILL_FRACTION = 0.5       # exit once half the gap is retraced

    def generate_signals(self, data: pd.DataFrame) -> list[Signal]:
        signals: list[Signal] = []
        if len(data) < 2:
            return signals

        prev_close = float(data["close"].iloc[0])
        active_direction = 0   # +1 long fade (down gap), -1 short fade (up gap)
        entry_price = None

        for i in range(1, len(data)):
            row = data.iloc[i]
            open_price = float(row["open"])
            close_price = float(row["close"])
            price = close_price
            gap_pct = (open_price - prev_close) / prev_close if prev_close else 0.0

            if active_direction == 0:
                if abs(gap_pct) >= self.GAP_MIN_PCT:
                    if gap_pct < 0:
                        # Down gap: long fade targeting prev_close
                        signals.append(Signal(
                            timestamp=data.index[i], signal_type=SignalType.LONG,
                            price=price, symbol="", confidence=0.6,
                            stop_loss=price * (1 - self.params.default_stop_loss_pct),
                            take_profit=price * (1 + self.params.default_stop_loss_pct * self.params.risk_reward_ratio),
                            reason=f"down gap {gap_pct:.2%}, fading toward prior close",
                        ))
                        active_direction = 1
                        entry_price = price
                    else:
                        # Up gap: short fade targeting prev_close
                        signals.append(Signal(
                            timestamp=data.index[i], signal_type=SignalType.SHORT,
                            price=price, symbol="", confidence=0.6,
                            stop_loss=price * (1 + self.params.default_stop_loss_pct),
                            take_profit=price * (1 - self.params.default_stop_loss_pct * self.params.risk_reward_ratio),
                            reason=f"up gap {gap_pct:.2%}, fading toward prior close",
                        ))
                        active_direction = -1
                        entry_price = price
            else:
                exit_price = prev_close
                if active_direction == 1 and price >= exit_price:
                    signals.append(Signal(
                        timestamp=data.index[i], signal_type=SignalType.EXIT_LONG,
                        price=price, symbol="", confidence=0.6,
                        reason="gap filled toward prior close",
                    ))
                    active_direction = 0
                    entry_price = None
                elif active_direction == -1 and price <= exit_price:
                    signals.append(Signal(
                        timestamp=data.index[i], signal_type=SignalType.EXIT_SHORT,
                        price=price, symbol="", confidence=0.6,
                        reason="gap filled toward prior close",
                    ))
                    active_direction = 0
                    entry_price = None

            prev_close = close_price

        return signals
