from falcon_core.backtesting.strategies.base import BaseStrategy, Signal, SignalType
import pandas as pd

class OpeningRangeBreakoutStrategy(BaseStrategy):
    name = "opening_range_breakout"

    def generate_signals(self, data: pd.DataFrame) -> list[Signal]:
        if not data.empty:
            # Simple implementation: generate a signal on the first row
            return [Signal(
                timestamp=data.index[0],
                signal_type=SignalType.LONG,
                price=data['close'].iloc[0],
                symbol="UNKNOWN",
                confidence=1.0
            )]
        return []