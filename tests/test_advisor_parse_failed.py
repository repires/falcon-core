import os
import sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from falcon_core.backtesting.advisor import StrategyAdvisor


class FakeDB:
    def __init__(self):
        self.proposals = []

    def execute(self, query, params=None, fetch=None):
        norm = " ".join(query.split())
        if norm.startswith("INSERT INTO strategy_proposals"):
            self.proposals.append((query, params))
            return 1
        if "strategy_advisor_budget" in norm and fetch == "one":
            return {"monthly_budget_usd": 1.0, "current_month_spent": 0.0,
                    "max_months": 12, "months_active": 0, "status": "active"}
        if fetch == "all":
            return []
        if fetch == "one":
            return None
        return 1


class FakeMessages:
    def __init__(self, response):
        self._response = response

    def create(self, **kwargs):
        return self._response


class FakeClient:
    def __init__(self, response):
        self.messages = FakeMessages(response)


class FakeResponse:
    def __init__(self, text, stop_reason):
        self.content = [type("obj", (), {"text": text})()]
        self.stop_reason = stop_reason
        self.usage = type("usage", (), {"input_tokens": 100, "output_tokens": 100})()


def _advisor(db, response):
    adv = StrategyAdvisor(db, model="claude-haiku-4-5")
    adv._client = FakeClient(response)
    return adv


def _failed_proposals(db):
    return [p for p in db.proposals if p[1] and len(p[1]) > 9 and p[1][9] == "parse_failed"]


def _call(adv):
    return adv.analyze_and_propose(
        strategy_name="teststrat",
        strategy_code="code here",
        backtest_results={"n_trades": 100},
    )


def test_parse_failed_truncated():
    db = FakeDB()
    adv = _advisor(db, FakeResponse('"truncated": "data"', "max_tokens"))
    assert _call(adv) is None
    failed = _failed_proposals(db)
    assert len(failed) == 1
    params = failed[0][1]
    assert params[0] == "teststrat"
    assert params[1] == "parse_failed"
    assert "truncated" in params[4]


def test_parse_failed_invalid_json():
    db = FakeDB()
    adv = _advisor(db, FakeResponse('not json {{{', "end_turn"))
    assert _call(adv) is None
    failed = _failed_proposals(db)
    assert len(failed) == 1
    assert "invalid_json" in failed[0][1][4]


def test_parse_failed_no_proposed_code():
    db = FakeDB()
    adv = _advisor(db, FakeResponse('"analysis_summary": "test"}', "end_turn"))
    assert _call(adv) is None
    failed = _failed_proposals(db)
    assert len(failed) == 1
    assert "no_proposed_code" in failed[0][1][4]
