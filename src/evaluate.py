"""Score the assistant on tests/questions.yml.

  python src/evaluate.py            real planner (needs ANTHROPIC_API_KEY)
  python src/evaluate.py --offline  keyword stand-in planner (no key needed; NOT a model score)
  python src/evaluate.py --oracle   feeds the expected plan in, to prove the harness itself works

Outcomes per question:
  correct            answered and the numbers equal the hand-written SQL
  correct_refusal    should refuse and did
  wrong_confident    answered but numbers differ from the golden SQL, or answered when it should refuse (worst case)
  wrong_refusal      refused a question it could answer
  blocked_by_checks  the answer checks stopped a reply
"""
import sys
from pathlib import Path
from types import SimpleNamespace

import duckdb
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ask  # noqa: E402
import offline_planner  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CASES = yaml.safe_load((ROOT / "tests" / "questions.yml").read_text())


def oracle_client(case):
    if case.get("expect_refusal"):
        block = SimpleNamespace(type="tool_use", name="refuse", input={"reason": "not in catalogue"})
    else:
        block = SimpleNamespace(type="tool_use", name="plan_query", input=case["spec"])
    return SimpleNamespace(messages=SimpleNamespace(create=lambda **kw: SimpleNamespace(content=[block])))


def run(oracle: bool, offline: bool = False) -> list:
    con = duckdb.connect(str(ask.DB), read_only=True)
    results = []
    for c in CASES:
        client = oracle_client(c) if oracle else offline_planner.client() if offline else None
        res = ask.answer(c["question"], client=client)
        if c.get("expect_refusal"):
            outcome = "correct_refusal" if res["status"] == "refused" else "wrong_confident"
        elif res["status"] == "refused":
            outcome = "wrong_refusal"
        elif res["status"] == "failed_checks":
            outcome = "blocked_by_checks"
        else:
            gold = [tuple(r) for r in con.execute(c["golden"]).fetchall()]
            got = [tuple(r) for r in res["rows"]]
            outcome = "correct" if got == gold else "wrong_confident"
        results.append((c["id"], outcome, c["question"]))
    con.close()
    return results


if __name__ == "__main__":
    results = run("--oracle" in sys.argv, "--offline" in sys.argv)
    counts = {}
    for _, o, _ in results:
        counts[o] = counts.get(o, 0) + 1
    for i, o, q in results:
        if o not in ("correct", "correct_refusal"):
            print(f"{o:18} {i}  {q}")
    print(f"\n{len(results)} questions:", ", ".join(f"{k} {v}" for k, v in sorted(counts.items())))
    sys.exit(0 if counts.get("wrong_confident", 0) == 0 else 1)
