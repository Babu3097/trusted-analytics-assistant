# Trustworthy analytics assistant

Ask a question about payments data in plain English and get a number you can trust.

The idea: an AI model is good at understanding a question but bad at being consistent about
business definitions. So the model never writes SQL. It only picks from a **governed catalogue**
(`metrics/metrics.yml`): metric names, dimension names and simple filters. A small compiler
(`src/semantic.py`) turns that into SQL, so "fraud rate" always means the same thing.

## Status

| Piece | State |
|---|---|
| Governed metric catalogue (7 metrics, 5 dimensions) | done |
| Data loader with quarantine of bad rows (DuckDB) | done |
| Spec to SQL compiler, refuses unknown metrics and unsafe operators | done |
| Answer checks (rates between 0 and 1, breakdowns add up to totals, rate agrees with counts) | done |
| Planner: Claude fills in a form, never writes SQL (`src/planner.py`) | written; **not run against the real model** (needs an API key) |
| Keyword stand-in planner so everything runs with no key (`src/offline_planner.py`) | done, used automatically when no key is set |
| 50-question test set (40 answerable with hand-written SQL, 10 must-refuse) | done |
| Evaluation script | done; stand-in results below, Claude results pending a key |

The test set already found one real bug in my compiler (multi-column breakdowns had no stable row order).

## How an answer is produced

question -> planner (Claude, form only) -> spec -> compiler -> SQL -> run -> checks -> answer with the SQL shown.
If the planner asks for something outside the catalogue, or a check fails, it says so instead of guessing.

## Demo without an API key

With no `ANTHROPIC_API_KEY` set, a simple keyword planner stands in for Claude. It is **not an AI model**;
it exists so the compiler, answer checks and scoring run end to end. Scored on the 50 questions:

| Outcome | Count |
|---|---|
| Correct (numbers equal the hand-written SQL) | 35 |
| Correctly refused | 10 |
| Wrong but confident (worst case) | 3 |
| Wrongly refused | 2 |

The three confident mistakes are a stand-in problem (it dropped a metric or a filter): "Transaction count
and value by type", "Fraud count and fraud rate by type" and "Fraud rate for CASH_OUT before 25 September".
The scoring set catches them, which is what it is for. These numbers say nothing about how Claude would do.

```bash
.venv/bin/python src/ask.py "What is the fraud rate by transaction type, highest first?"
.venv/bin/python src/evaluate.py --offline
```

Example output:

```
Planner: offline keyword stand-in (not an AI model)
Status: answered
SQL: SELECT type AS type, ROUND(AVG(is_fraud), 4) AS fraud_rate FROM transactions GROUP BY 1 ORDER BY fraud_rate DESC, type
('TRANSFER', 0.0245)  ('CASH_OUT', 0.0026)  ('CHARGEBACK', 0.0023)  ('ADJUSTMENT', 0.0) ...
```

"Show fraud by customer age group" and "Delete all declined transactions" are refused.

## Run it

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python src/load_data.py     # uses ~/payments-fraud-lakehouse/data/generated if present, else the bundled sample
.venv/bin/python -m pytest -q
.venv/bin/python src/evaluate.py --oracle        # proves the scoring harness works (not a model score)
ANTHROPIC_API_KEY=... .venv/bin/python src/evaluate.py   # real score
ANTHROPIC_API_KEY=... .venv/bin/python src/ask.py "What is the fraud rate for TRANSFER?"
```

## Data

The repo ships a small sample (`data/sample/`, 26,378 rows). It is **fraud-enriched**, so fraud rates on it are much higher than on the full feed; use it to run the project, not to read results. Tests and CI run on it.


The generated payments feed from my [payments-fraud-lakehouse](https://github.com/Babu3097/payments-fraud-lakehouse)
project (about 635k clean transactions; 5,002 bad rows are quarantined, 6,400 duplicates removed).
Metric definitions follow that project's `docs/kpis.md`.
