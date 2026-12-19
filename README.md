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
| Planner: Claude fills in a form, never writes SQL (`src/planner.py`) | written, tested with a fake client, **not yet run against the real model** |
| 50-question test set (40 answerable with hand-written SQL, 10 must-refuse) | done |
| Evaluation script and results table | script done; real results pending an API key |

The test set already found one real bug in my compiler (multi-column breakdowns had no stable row order).

## How an answer is produced

question -> planner (Claude, form only) -> spec -> compiler -> SQL -> run -> checks -> answer with the SQL shown.
If the planner asks for something outside the catalogue, or a check fails, it says so instead of guessing.

## Run it

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python src/load_data.py     # needs ~/payments-fraud-lakehouse/data/generated
.venv/bin/python -m pytest -q
.venv/bin/python src/evaluate.py --oracle        # proves the scoring harness works (not a model score)
ANTHROPIC_API_KEY=... .venv/bin/python src/evaluate.py   # real score
ANTHROPIC_API_KEY=... .venv/bin/python src/ask.py "What is the fraud rate for TRANSFER?"
```

## Data

The generated payments feed from my [payments-fraud-lakehouse](https://github.com/Babu3097/payments-fraud-lakehouse)
project (about 635k clean transactions; 5,002 bad rows are quarantined, 6,400 duplicates removed).
Metric definitions follow that project's `docs/kpis.md`.
