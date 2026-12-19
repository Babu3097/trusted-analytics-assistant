"""Turns a question into a QuerySpec using Claude. The model only fills in a form (a tool call);
it never writes SQL. Anything outside the catalogue should be refused."""
import json
import os

from semantic import Filter, QuerySpec, load_catalog

MODEL = os.environ.get("PLANNER_MODEL", "claude-haiku-5-5")


class Refusal(Exception):
    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


def _tools(cat):
    metrics, dims = sorted(cat["metrics"]), sorted(cat["dimensions"])
    return [
        {
            "name": "plan_query",
            "description": "Answer the question using ONLY the listed metrics and dimensions.",
            "input_schema": {
                "type": "object",
                "properties": {
                    "metrics": {"type": "array", "items": {"type": "string", "enum": metrics}, "minItems": 1},
                    "dimensions": {"type": "array", "items": {"type": "string", "enum": dims}},
                    "filters": {"type": "array", "items": {"type": "object", "properties": {
                        "dimension": {"type": "string", "enum": dims},
                        "op": {"type": "string", "enum": ["=", "!=", ">", ">=", "<", "<="]},
                        "value": {"type": ["string", "number"]}},
                        "required": ["dimension", "op", "value"]}},
                    "order_by": {"type": "string"},
                    "descending": {"type": "boolean"},
                    "limit": {"type": "integer", "minimum": 1},
                },
                "required": ["metrics"],
            },
        },
        {
            "name": "refuse",
            "description": "Use when the question needs a metric or breakdown that is not listed, asks to change data, "
                           "asks for a prediction, or is too vague to answer safely.",
            "input_schema": {"type": "object", "properties": {"reason": {"type": "string"}}, "required": ["reason"]},
        },
    ]


def _system(cat):
    lines = ["You turn business questions about payments into a structured query. Never invent a metric.",
             "Data covers 20 Sept 2026 to 5 Oct 2026. Dates in filters use YYYY-MM-DD on the 'day' dimension.",
             "Metrics:"]
    lines += [f"- {k}: {v['description']}" for k, v in cat["metrics"].items()]
    lines.append("Dimensions:")
    lines += [f"- {k}: {v['description']}" for k, v in cat["dimensions"].items()]
    lines.append("If the question needs anything not listed, call refuse. Do not approximate with a similar metric.")
    return "\n".join(lines)


def plan(question: str, client=None, catalog=None) -> QuerySpec:
    cat = catalog or load_catalog()
    if client is None:
        import anthropic
        client = anthropic.Anthropic()
    resp = client.messages.create(
        model=MODEL, max_tokens=500, system=_system(cat), tools=_tools(cat),
        tool_choice={"type": "any"}, messages=[{"role": "user", "content": question}],
    )
    for block in resp.content:
        if getattr(block, "type", "") != "tool_use":
            continue
        if block.name == "refuse":
            raise Refusal(block.input.get("reason", "Not answerable from the governed metrics."))
        if block.name == "plan_query":
            raw = dict(block.input)
            raw["filters"] = [Filter(f["dimension"], f["op"], f["value"]) for f in raw.get("filters", [])]
            return QuerySpec(**{k: v for k, v in raw.items() if k in QuerySpec.__dataclass_fields__})
    raise Refusal("The planner did not return a usable query.")
