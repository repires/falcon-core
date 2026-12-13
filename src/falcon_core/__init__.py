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

def git_sha() -> str:
    """Return the deployed commit SHA, or ``unknown`` outside a checkout.

    Resolution order: ``FALCON_GIT_SHA`` env (baked into images at build
    time), else ``git rev-parse HEAD`` in the package's repo, else
    ``unknown``.  Callers use this to stamp health/status output so an
    operator can tell which build is actually running.
    """
    env_sha = os.environ.get("FALCON_GIT_SHA", "").strip()
    if env_sha:
        return env_sha
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    sha = out.stdout.strip()
    return sha or "unknown"

__version__ = "0.2.0"
__all__ = [
    'prices',
    "git_sha",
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
