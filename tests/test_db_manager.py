"""Tests for falcon_core.db_manager (falcon-core#22).

Tests for database manager functionality including account initialization and cash handling.
"""
import datetime as dt
import pytest

from falcon_core.db_manager import DatabaseManager


def test_init_account_creates_record():
    """Account should be created with initial_balance when none exists."""
    config = {"db_type": "sqlite", "db_path": ":memory:"}
    db = DatabaseManager(config)
    
    # Initialize account with $10,000 starting balance
    db.init_account(initial_balance=10000.0)
    
    # Verify account was created
    result = db.execute('SELECT cash FROM account WHERE id = %s', (1,), fetch='one')
    assert result is not None
    assert result[0] == pytest.approx(10000.0)
    
    db.close()


def test_init_account_does_not_create_duplicate():
    """Account should not be created if it already exists."""
    config = {"db_type": "sqlite", "db_path": ":memory:"}
    db = DatabaseManager(config)
    
    # Initialize account first time
    db.init_account(initial_balance=10000.0)
    
    # Initialize again - should not fail
    db.init_account(initial_balance=20000.0)
    
    # Verify account still exists with original balance
    result = db.execute('SELECT cash FROM account WHERE id = %s', (1,), fetch='one')
    assert result is not None
    assert result[0] == pytest.approx(10000.0)
    
    db.close()


def test_init_account_uses_correct_timestamp_format():
    """Timestamp should be in correct format for SQLite."""
    config = {"db_type": "sqlite", "db_path": ":memory:"}
    db = DatabaseManager(config)
    
    # Initialize account
    db.init_account(initial_balance=10000.0)
    
    # Check that last_updated is stored
    result = db.execute('SELECT last_updated FROM account WHERE id = %s', (1,), fetch='one')
    assert result is not None
    assert isinstance(result[0], str)
    
    db.close()


def test_init_account_postgresql_formatting():
    """Account initialization should work with PostgreSQL too."""
    config = {"db_type": "postgresql", "db_host": "localhost", "db_name": "test"}
    db = DatabaseManager(config)
    
    # Initialize account with PostgreSQL
    db.init_account(initial_balance=5000.0)
    
    # Verify account exists
    result = db.execute('SELECT COUNT(*) FROM account WHERE id = %s', (1,), fetch='one')
    assert result[0] == 1
    
    db.close()


def test_cash_balance_query():
    """Cash balance should be queryable from account table."""
    config = {"db_type": "sqlite", "db_path": ":memory:"}
    db = DatabaseManager(config)
    
    # Initialize account
    db.init_account(initial_balance=15000.0)
    
    # Query cash balance
    result = db.execute('SELECT cash FROM account WHERE id = %s', (1,), fetch='one')
    assert result is not None
    assert result[0] == pytest.approx(15000.0)
    
    db.close()


if __name__ == "__main__":
    pytest.main()