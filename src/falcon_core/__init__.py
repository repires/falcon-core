"""
Falcon Core - Shared libraries for Falcon Trading Platform

Components:
- db_manager: Database abstraction (SQLite/PostgreSQL)
- finviz_client: Rate-limited Finviz Elite API client
- config: Configuration management
- backtesting: Event-driven backtesting with feedback loop
"""

import os
import subprocess
from falcon_core.db_manager import DatabaseManager, get_db_manager
from falcon_core.finviz_client import (
    FinvizClient,
    get_finviz_client,
    RateLimitConfig,
    fetch_finviz_stocks,
)
from falcon_core.config import FalconConfig, get_config
from falcon_core import prices

# Backtesting module (lazy import to avoid dependency issues)
def get_backtest_engine(*args, **kwargs):
    """Factory function for backtest engine"""
    from falcon_core.backtesting.engine import create_engine
    return create_engine(*args, **kwargs)

def get_optimizer(*args, **kwargs):
    """Factory function for parameter optimizer"""
    from falcon_core.backtesting.optimizer import ParameterOptimizer
    return ParameterOptimizer(*args, **kwargs)

def get_data_feed(*args, **kwargs):
    """Factory function for data feed"""
    from falcon_core.backtesting.data_feed import DataFeed
    return DataFeed(*args, **kwargs)

def get_data_sync_pipeline(*args, **kwargs):
    """Factory function for data sync pipeline"""
    from falcon_core.data_sync import DataSyncPipeline
    return DataSyncPipeline(*args, **kwargs)

__version__ = "0.2.0"

_git_sha_cache = None

def git_sha() -> str:
    """Return current git SHA or build metadata fallback.

    Priority: GIT_SHA env var, then `git rev-parse HEAD`, else "unknown".
    Cached after first resolution.
    """
    global _git_sha_cache
    if _git_sha_cache is not None:
        return _git_sha_cache
    import os, subprocess
    env_sha = os.environ.get("GIT_SHA", "").strip()
    if env_sha:
        _git_sha_cache = env_sha
        return _git_sha_cache
    try:
        result = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            capture_output=True, text=True, timeout=2,
        )
        if result.returncode == 0:
            _git_sha_cache = result.stdout.strip()
            return _git_sha_cache
    except Exception:
        pass
    _git_sha_cache = "unknown"
    return _git_sha_cache
__all__ = [
    'prices',
    'git_sha',
    '__version__',
    # Database
    "DatabaseManager",
    "get_db_manager",
    # Finviz
    "FinvizClient",
    "get_finviz_client",
    "RateLimitConfig",
    "fetch_finviz_stocks",
    # Config
    "FalconConfig",
    "get_config",
    # Backtesting
    "get_backtest_engine",
    "get_optimizer",
    "get_data_feed",
    # Data Sync
    "get_data_sync_pipeline",
]
