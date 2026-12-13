"""Tests for falcon_core.backtesting.engine (falcon-core#22).

Tests for backtesting engine functionality including capital tracking and metrics calculation.
"""
import datetime as dt
import math
import pytest
import pandas as pd

from falcon_core.backtesting.engine import BacktestEngine, create_engine


def test_engine_initialization():
    """Engine should initialize properly."""
    engine = BacktestEngine()
    assert engine is not None
    assert hasattr(engine, 'run')
    assert hasattr(engine, 'run_multiple')


def test_engine_run_multiple_returns_results():
    """Engine run_multiple should return results."""
    engine = BacktestEngine()
    
    # Create simple price data
    dates = pd.date_range(start="2026-01-01", periods=5, freq="D")
    prices = [100.0, 101.0, 102.0, 103.0, 104.0]
    df = pd.DataFrame({'date': dates, 'close': prices})
    
    # Run backtest
    result = engine.run(df)
    assert result is not None
    assert hasattr(result, 'summary')
    assert hasattr(result, 'equity_curve')
    
    # Check that results contain expected keys
    assert 'total_value' in result.summary
    assert 'cash' in result.summary
    assert 'positions_value' in result.summary
    
    db.close()


def test_engine_summary_report():
    """Engine summary should generate readable report."""
    engine = BacktestEngine()
    
    # Create mock results
    summary_data = {
        'total_value': 1100.0,
        'cash': 500.0,
        'positions_value': 600.0,
        'pnl': 100.0,
        'return_pct': 10.0,
    }
    
    summary = engine.summary(summary_data)
    assert summary is not None
    assert isinstance(summary, str)
    assert 'Total Value' in summary
    assert 'Cash' in summary
    assert 'Positions Value' in summary
    
    db.close()


def test_engine_equity_curve():
    """Engine should calculate equity curve correctly."""
    engine = BacktestEngine()
    
    # Create mock trades data
    trades_data = pd.DataFrame({
        'symbol': ['AAPL', 'AAPL', 'MSFT'],
        'quantity': [10, -5, 20],
        'price': [150.0, 155.0, 300.0],
        'pnl': [50.0, -25.0, 100.0]
    })
    
    # Calculate equity curve
    equity_curve = engine._build_equity_curve(trades_data)
    
    # Check that equity curve is a Series
    assert isinstance(equity_curve, pd.Series)
    assert len(equity_curve) == 3
    
    # Check first value
    assert equity_curve.iloc[0] == 0.0  # Starting at zero
    
    # Check subsequent values
    assert equity_curve.iloc[1] == pytest.approx(50.0)
    assert equity_curve.iloc[2] == pytest.approx(125.0)
    
    db.close()


def test_engine_error_handling():
    """Engine should handle errors gracefully."""
    engine = BacktestEngine()
    
    # Create invalid trades data (empty)
    empty_trades = pd.DataFrame()
    
    # This should not crash
    result = engine._empty_result(empty_trades)
    assert result is not None
    
    # Create invalid trades data (no trades)
    no_trades = pd.DataFrame({'symbol': [], 'quantity': [], 'price': [], 'pnl': []})
    
    # This should not crash
    result = engine._empty_result(no_trades)
    assert result is not None
    
    db.close()


def test_create_engine_returns_valid_instance():
    """create_engine should return a valid BacktestEngine instance."""
    engine = create_engine()
    assert engine is not None
    assert isinstance(engine, BacktestEngine)
    
    db.close()


if __name__ == "__main__":
    pytest.main()