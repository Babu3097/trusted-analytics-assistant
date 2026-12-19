import sys
from pathlib import Path
from types import SimpleNamespace

import duckdb
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import ask  # noqa: E402
from semantic import QuerySpec  # noqa: E402
from verify import check  # noqa: E402

DB = ROOT / "data" / "payments.duckdb"
pytestmark = pytest.mark.skipif(not DB.exists(), reason="run src/load_data.py first")


def fake_client(name, payload):
    block = SimpleNamespace(type="tool_use", name=name, input=payload)
    return SimpleNamespace(messages=SimpleNamespace(create=lambda **kw: SimpleNamespace(content=[block])))


def test_answers_through_fake_planner():
    res = ask.answer("fraud rate?", client=fake_client("plan_query", {"metrics": ["fraud_rate"]}))
    assert res["status"] == "answered" and 0 < res["rows"][0][0] < 0.01


def test_refusal_from_planner():
    res = ask.answer("revenue?", client=fake_client("refuse", {"reason": "no revenue metric"}))
    assert res["status"] == "refused"


def test_planner_inventing_a_metric_is_stopped_by_the_compiler():
    res = ask.answer("churn?", client=fake_client("plan_query", {"metrics": ["churn_rate"]}))
    assert res["status"] == "refused" and "Unknown metric" in res["reason"]


def test_check_catches_breakdown_that_does_not_add_up():
    con = duckdb.connect(str(DB), read_only=True)
    spec = QuerySpec(metrics=["txn_count"], dimensions=["type"])
    problems = check(spec, ["type", "txn_count"], [("CASH_OUT", 1), ("PAYMENT", 2)], con)
    assert any("adds to" in p for p in problems)


def test_check_catches_impossible_rate():
    con = duckdb.connect(str(DB), read_only=True)
    assert check(QuerySpec(metrics=["fraud_rate"]), ["fraud_rate"], [(1.7,)], con)
