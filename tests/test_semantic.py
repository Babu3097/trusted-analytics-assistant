import sys
from pathlib import Path

import duckdb
import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from semantic import Filter, QuerySpec, SpecError, compile_sql  # noqa: E402

DB = ROOT / "data" / "payments.duckdb"
CASES = yaml.safe_load((Path(__file__).parent / "questions.yml").read_text())
ANSWERABLE = [c for c in CASES if "spec" in c]


def to_spec(raw: dict) -> QuerySpec:
    raw = dict(raw)
    raw["filters"] = [Filter(f["dimension"], f["op"], f["value"]) for f in raw.get("filters", [])]
    return QuerySpec(**raw)


def rows(sql, params=()):
    con = duckdb.connect(str(DB), read_only=True)
    try:
        return [tuple(r) for r in con.execute(sql, list(params)).fetchall()]
    finally:
        con.close()


@pytest.mark.skipif(not DB.exists(), reason="run src/load_data.py first")
@pytest.mark.parametrize("case", ANSWERABLE, ids=[c["id"] for c in ANSWERABLE])
def test_compiled_sql_matches_golden(case):
    sql, params = compile_sql(to_spec(case["spec"]))
    assert rows(sql, params) == rows(case["golden"]), case["question"]


def test_unknown_metric_is_refused():
    with pytest.raises(SpecError):
        compile_sql(QuerySpec(metrics=["churn_rate"]))


def test_unknown_dimension_is_refused():
    with pytest.raises(SpecError):
        compile_sql(QuerySpec(metrics=["txn_count"], dimensions=["country"]))


def test_injection_through_operator_is_refused():
    with pytest.raises(SpecError):
        compile_sql(QuerySpec(metrics=["txn_count"], filters=[Filter("type", "= 1; DROP TABLE transactions; --", "x")]))


def test_filter_value_is_parameterised():
    sql, params = compile_sql(QuerySpec(metrics=["txn_count"], filters=[Filter("type", "=", "x'; DROP TABLE t; --")]))
    assert "DROP" not in sql and params == ["x'; DROP TABLE t; --"]
