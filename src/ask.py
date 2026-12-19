"""Ask a question. Shows the spec, the SQL, the result and whether the checks passed."""
import os
import sys
from pathlib import Path

import duckdb

from planner import Refusal, plan
from semantic import SpecError, compile_sql
from verify import check

DB = Path(__file__).resolve().parent.parent / "data" / "payments.duckdb"


def answer(question: str, client=None, db: Path = DB) -> dict:
    out = {"question": question}
    if client is None and not os.environ.get("ANTHROPIC_API_KEY"):
        import offline_planner
        client = offline_planner.client()      # no key: use the keyword stand-in
        out["planner"] = "offline keyword stand-in (not an AI model)"
    try:
        spec = plan(question, client=client)
        sql, params = compile_sql(spec)
    except Refusal as e:
        return {**out, "status": "refused", "reason": e.reason}
    except SpecError as e:
        return {**out, "status": "refused", "reason": str(e)}
    con = duckdb.connect(str(db), read_only=True)
    try:
        cur = con.execute(sql, params)
        columns, rows = [d[0] for d in cur.description], cur.fetchall()
        problems = check(spec, columns, rows, con)
    finally:
        con.close()
    if problems:
        return {**out, "status": "failed_checks", "spec": spec, "sql": sql, "params": params, "problems": problems}
    return {**out, "status": "answered", "spec": spec, "sql": sql, "params": params, "columns": columns, "rows": rows}


if __name__ == "__main__":
    res = answer(" ".join(sys.argv[1:]) or "What is the overall fraud rate?")
    if res.get("planner"):
        print("Planner:", res["planner"])
    print("Status:", res["status"])
    if res["status"] == "refused":
        print("Reason:", res["reason"])
    else:
        print("SQL:", res["sql"], res["params"])
        if res["status"] == "failed_checks":
            print("Checks failed, no answer given:", *res["problems"], sep="\n - ")
        else:
            print(res["columns"])
            for r in res["rows"][:25]:
                print(r)
