import pytest

try:
    import flask
except ImportError:
    pytest.skip("flask not available", allow_module_level=True)

from falcon_core.backtesting.results_api import BacktestResultsStore, create_api_routes


class StubStore:
    def __init__(self):
        self.recent = [{'id': 1, 'strategy_name': 'alpha'}]
        self.summary = [{'strategy_name': 'alpha', 'total_trades': 42}]
        self.daily = [{'date': '2024-01-01', 'return': 0.01}]
        self.feedback = [{'strategy_name': 'alpha', 'date': '2024-01-01'}]
        self.params = [{'strategy_name': 'alpha', 'parameter_name': 'lookback', 'parameter_value': 20}]

    def get_recent_backtests(self, strategy=None, symbol=None, days=30):
        self._last_days = days
        return self.recent

    def get_all_strategies_summary(self, days=30):
        return self.summary

    def get_strategy_summary(self, strategy_name, days=30):
        return {"strategy": strategy_name, "trades": 10} if strategy_name == "alpha" else None

    def get_daily_performance(self, strategy=None, days=30):
        return self.daily

    def get_feedback_history(self, strategy=None, days=30):
        return self.feedback

    def get_parameter_history(self, strategy_name, param=None):
        return [p for p in self.params if p['strategy_name'] == strategy_name]


@pytest.fixture
def client():
    app = flask.Flask(__name__)
    store = StubStore()
    create_api_routes(app, store)
    return app.test_client()


def test_recent_backtests_route(client):
    r = client.get("/api/backtests/recent")
    assert r.status_code == 200
    data = r.get_json()
    assert isinstance(data, list)
    assert data[0]["strategy_name"] == "alpha"


def test_recent_backtests_days_param_default_and_explicit(client):
    r = client.get("/api/backtests/recent?days=7")
    assert r.status_code == 200


def test_summary_route(client):
    r = client.get("/api/backtests/summary")
    assert r.status_code == 200
    data = r.get_json()
    assert data[0]["total_trades"] == 42


def test_strategy_summary_route(client):
    r = client.get("/api/backtests/strategy/alpha")
    assert r.status_code == 200
    assert r.get_json()["strategy"] == "alpha"


def test_daily_and_feedback_routes(client):
    assert client.get("/api/backtests/daily").status_code == 200
    assert client.get("/api/feedback/history").status_code == 200


def test_parameter_history_route(client):
    r = client.get("/api/parameters/history/alpha")
    assert r.status_code == 200
    assert r.get_json()[0]["parameter_value"] == 20
