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
| Test set: compiled SQL checked against hand-written SQL | 7 of 50 questions, plus 2 refusal cases |
| AI planner (question to spec) | not started |
| Show SQL and verify the answer before replying | not started |
| 50-question evaluation and results table | not started |

## Run it

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python src/load_data.py     # needs ~/payments-fraud-lakehouse/data/generated
.venv/bin/python -m pytest -q
```

## Data

The generated payments feed from my [payments-fraud-lakehouse](https://github.com/Babu3097/payments-fraud-lakehouse)
project (about 635k clean transactions; 5,002 bad rows are quarantined, 6,400 duplicates removed).
Metric definitions follow that project's `docs/kpis.md`.
