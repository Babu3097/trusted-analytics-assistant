"""Checks run on every answer before it is shown. Returns a list of problems (empty = passed)."""
import math

from semantic import QuerySpec, compile_sql

ADDITIVE = ("txn_count", "txn_value", "fraud_count", "fraud_missed_count")
RATES = ("approval_rate", "fraud_rate", "fraud_catch_rate")


def _close(a, b, tol=0.011):
    return a is None or b is None or math.isclose(float(a), float(b), abs_tol=tol, rel_tol=1e-6)


def check(spec: QuerySpec, columns: list, rows: list, con) -> list:
    problems = []
    idx = {c: i for i, c in enumerate(columns)}
    for m in spec.metrics:
        vals = [r[idx[m]] for r in rows if r[idx[m]] is not None]
        if m in RATES and any(v < 0 or v > 1 for v in vals):
            problems.append(f"{m} has a value outside 0 to 1")
        if m in ADDITIVE and any(v < 0 for v in vals):
            problems.append(f"{m} has a negative value")

    # A breakdown must add back up to the unbroken total (same filters).
    if spec.dimensions and not spec.limit:
        total_spec = QuerySpec(metrics=[m for m in spec.metrics if m in ADDITIVE], filters=spec.filters)
        if total_spec.metrics:
            sql, params = compile_sql(total_spec)
            total = con.execute(sql, params).fetchone()
            for m, t in zip(total_spec.metrics, total):
                got = sum(r[idx[m]] or 0 for r in rows)
                if not _close(got, t):
                    problems.append(f"{m}: breakdown adds to {got}, total is {t}")

    # A rate must agree with its own counts.
    if "fraud_rate" in idx and "fraud_count" in idx and "txn_count" in idx:
        for r in rows:
            if r[idx["txn_count"]] and not _close(r[idx["fraud_rate"]], r[idx["fraud_count"]] / r[idx["txn_count"]], 0.0001):
                problems.append("fraud_rate does not equal fraud_count / txn_count")
                break
    return problems
