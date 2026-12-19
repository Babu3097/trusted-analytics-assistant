"""A simple keyword planner so the project runs end to end WITHOUT an API key.

It is a stand-in for the Claude planner, not a language model: it matches phrases to the governed
catalogue and refuses anything it does not recognise. Same interface as the Anthropic client, so the
compiler, checks and evaluation run unchanged. Its scores say nothing about how Claude would do.
"""
import re
from types import SimpleNamespace

TYPES = ["CASH_OUT", "CASH_IN", "TRANSFER", "PAYMENT", "DEBIT", "CHARGEBACK", "ADJUSTMENT", "REFUND"]
BLOCKED = ["delete", "drop ", "update ", "predict", "forecast", "average", "mean ", "revenue", "fee", "country",
           "age group", "merchant", "churn", "lifetime", "false positive", "customer"]
MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                      "september", "october", "november", "december"], 1)}


def _date(q):
    m = re.search(r"(\d{1,2})\s+(" + "|".join(MONTHS) + r")\s+(\d{4})", q)
    return f"{m.group(3)}-{MONTHS[m.group(2)]:02d}-{int(m.group(1)):02d}" if m else None


def plan_text(question: str):
    q = question.lower()
    if any(b in q for b in BLOCKED):
        return "refuse", {"reason": "Not available in the governed metrics (or not a read-only question)."}

    metrics = []
    def add(m):
        if m not in metrics:
            metrics.append(m)
    if "catch rate" in q or "share of fraud we decline" in q:
        add("fraud_catch_rate")
    if "missed" in q:
        add("fraud_missed_count")
    if "fraud rate" in q:
        add("fraud_rate")
    if "approval rate" in q:
        add("approval_rate")
    if re.search(r"fraud (count|transactions)|number of fraud|how many fraud", q) and "missed" not in q:
        add("fraud_count")
    if re.search(r"\bvalue\b", q):
        add("txn_value")
    if re.search(r"how many|number of|\bcount\b|transaction count", q) and not any(
            m in metrics for m in ("fraud_count", "fraud_missed_count")):
        add("txn_count")
    if re.search(r"\bcount and\b|count and value", q) and "txn_count" not in metrics:
        add("txn_count")
    if "share of fraud" in q and not metrics:
        add("fraud_catch_rate")
    if not metrics:
        return "refuse", {"reason": "I could not match this to a governed metric."}

    dims = []
    for kw, d in (("by type", "type"), ("by transaction type", "type"), ("by amount band", "amount_band"),
                  ("by hour", "hour"), ("hour of day", "hour"), ("which hour", "hour"), ("by status", "status"),
                  ("and status", "status"), ("per day", "day"), ("by day", "day"), ("daily", "day"),
                  ("which day", "day")):
        if kw in q and d not in dims:
            dims.append(d)
    if re.search(r"top \d+ types", q) and "type" not in dims:
        dims.append("type")
    if re.search(r"\bby type and status", q):
        dims = ["type", "status"]

    filters = []
    for t in TYPES:
        if re.search(rf"\b{t}\b", question) or re.search(rf"\b{t.replace('_', ' ').lower()}\b", q):
            filters.append({"dimension": "type", "op": "=", "value": t})
            break
    if re.search(r"\bdeclined (transaction|value)|how many transactions were declined|declined transaction", q):
        filters.append({"dimension": "status", "op": "=", "value": "DECLINED"})
    d = _date(q)
    if d:
        op = ">=" if "on or after" in q else "<" if "before" in q else "="
        filters.append({"dimension": "day", "op": op, "value": d})
    if "10k or more" in q:
        filters.append({"dimension": "amount_band", "op": "=", "value": "10k+"})
    if "before 6am" in q:
        filters.append({"dimension": "hour", "op": "<", "value": 6})

    spec = {"metrics": metrics}
    if dims:
        spec["dimensions"] = dims
    if filters:
        spec["filters"] = filters
    ranked = re.search(r"most|highest|top (\d+)|largest", q)
    if ranked and dims:
        spec["order_by"] = metrics[0]
        m = re.search(r"top (\d+)", q)
        if m:
            spec["limit"] = int(m.group(1))
        elif re.search(r"which (hour|day)", q):
            spec["limit"] = 1
    return "plan_query", spec


def client():
    def create(**kw):
        name, payload = plan_text(kw["messages"][0]["content"])
        return SimpleNamespace(content=[SimpleNamespace(type="tool_use", name=name, input=payload)])
    return SimpleNamespace(messages=SimpleNamespace(create=create))
