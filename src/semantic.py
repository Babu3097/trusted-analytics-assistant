"""Governed query compiler.

An AI planner (added later) may only produce a QuerySpec: metric names, dimension names and
simple filters. This module turns it into SQL from the definitions in metrics/metrics.yml.
The model never writes SQL, so it cannot invent a metric or change a definition.
"""
from dataclasses import dataclass, field
from pathlib import Path

import yaml

CATALOG = Path(__file__).resolve().parent.parent / "metrics" / "metrics.yml"
ALLOWED_OPS = {"=", "!=", ">", ">=", "<", "<="}


class SpecError(ValueError):
    """The question asked for something outside the governed catalogue."""


@dataclass
class Filter:
    dimension: str
    op: str
    value: object


@dataclass
class QuerySpec:
    metrics: list
    dimensions: list = field(default_factory=list)
    filters: list = field(default_factory=list)
    order_by: str = None      # a metric or dimension name
    descending: bool = True
    limit: int = None


def load_catalog(path: Path = CATALOG) -> dict:
    return yaml.safe_load(path.read_text())


def compile_sql(spec: QuerySpec, catalog: dict = None):
    """Return (sql, params). Raises SpecError for anything not in the catalogue."""
    cat = catalog or load_catalog()
    metrics, dims = cat["metrics"], cat["dimensions"]
    if not spec.metrics:
        raise SpecError("Ask for at least one metric.")
    for m in spec.metrics:
        if m not in metrics:
            raise SpecError(f"Unknown metric '{m}'. Known: {sorted(metrics)}")
    for d in spec.dimensions:
        if d not in dims:
            raise SpecError(f"Unknown dimension '{d}'. Known: {sorted(dims)}")

    select = [f"{dims[d]['sql']} AS {d}" for d in spec.dimensions]
    select += [f"{metrics[m]['sql']} AS {m}" for m in spec.metrics]

    where, params = [], []
    for f in spec.filters:
        if f.dimension not in dims:
            raise SpecError(f"Unknown filter dimension '{f.dimension}'.")
        if f.op not in ALLOWED_OPS:
            raise SpecError(f"Operator '{f.op}' is not allowed.")
        where.append(f"{dims[f.dimension]['sql']} {f.op} ?")
        params.append(f.value)

    sql = f"SELECT {', '.join(select)} FROM {cat['table']}"
    if where:
        sql += " WHERE " + " AND ".join(where)
    if spec.dimensions:
        sql += " GROUP BY " + ", ".join(str(i + 1) for i in range(len(spec.dimensions)))
    if spec.order_by:
        if spec.order_by not in spec.metrics and spec.order_by not in spec.dimensions:
            raise SpecError(f"Cannot order by '{spec.order_by}'.")
        sql += f" ORDER BY {spec.order_by} {'DESC' if spec.descending else 'ASC'}"
        # ties broken by the dimensions so the same question always gives the same row order
        sql += "".join(f", {d}" for d in spec.dimensions if d != spec.order_by)
    elif spec.dimensions:
        sql += " ORDER BY " + ", ".join(str(i + 1) for i in range(len(spec.dimensions)))
    if spec.limit:
        sql += f" LIMIT {int(spec.limit)}"
    return sql, params
