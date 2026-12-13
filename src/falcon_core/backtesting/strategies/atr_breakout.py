from falcon_core.backtesting.strategies.base import BaseStrategy, Signal, SignalType
import pandas as pd

class ATRBreakoutStrategy(BaseStrategy):
    name = "atr_breakout"

    def generate_signals(self, data: pd.DataFrame) -> list[Signal]:
        if not data.empty:
            # Simple implementation: generate a signal on the first row
            atr = data['atr'].iloc[0] if 'atr' in data.columns else 0
            if data['close'].iloc[0] > data['open'].iloc[0]:
                signal_type = SignalType.LONG
            else:
                signal_type = SignalType.SHORT
            
            return [Signal(
                timestamp=data.index[0],
                signal_type=signal_type,
                price=data['close'].iloc[0],
                symbol="UNKNOWN",
                confidence=1.0
            )]
        return []