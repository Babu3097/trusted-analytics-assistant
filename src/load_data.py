"""Load the generated payments feed (JSON lines) into a local DuckDB file.

The feed contains deliberately bad rows (the lakehouse quarantines them). We do the same:
rows that fail typing/quality go to `transactions_quarantine` and are excluded from every metric.
"""
import sys
from pathlib import Path

import duckdb

SRC = Path.home() / "payments-fraud-lakehouse" / "data" / "generated"
DB = Path(__file__).resolve().parent.parent / "data" / "payments.duckdb"
COLS = ["event_id", "event_ts", "type", "amount", "customer_id", "counterparty_id",
        "origin_balance_before", "origin_balance_after", "status", "decline_reason", "is_fraud", "source_system"]


SAMPLE = Path(__file__).resolve().parent.parent / "data" / "sample" / "transactions_sample.csv.gz"


def load_sample(db: Path = DB) -> None:
    """Small fraud-enriched sample shipped in the repo, so anyone can run the project."""
    con = duckdb.connect(str(db))
    con.execute(f"CREATE OR REPLACE TABLE transactions AS SELECT * FROM read_csv('{SAMPLE}')")
    con.execute("CREATE OR REPLACE TABLE transactions_quarantine AS SELECT * FROM transactions WHERE false")
    n = con.execute("SELECT COUNT(*), SUM(is_fraud) FROM transactions").fetchone()
    print(f"Loaded SAMPLE data: {n[0]:,} rows, {n[1]:,} fraud (fraud-enriched, so rates differ from the full feed)")
    con.close()


def main(src: Path = SRC, db: Path = DB) -> None:
    files = sorted(src.glob("transactions_*.jsonl"))
    if not files:
        print(f"No transactions_*.jsonl files in {src}; using the bundled sample.")
        return load_sample(db)
    con = duckdb.connect(str(db))
    cols = ", ".join(f"'{c}': 'VARCHAR'" for c in COLS)
    con.execute(f"""CREATE OR REPLACE TEMP TABLE raw AS
        SELECT * FROM read_json('{src}/transactions_*.jsonl', columns={{{cols}}}, ignore_errors=true)""")
    con.execute("""CREATE OR REPLACE TEMP TABLE typed AS
        SELECT event_id, TRY_CAST(event_ts AS TIMESTAMP) AS event_ts, type, TRY_CAST(amount AS DOUBLE) AS amount,
               customer_id, counterparty_id, TRY_CAST(origin_balance_before AS DOUBLE) AS origin_balance_before,
               TRY_CAST(origin_balance_after AS DOUBLE) AS origin_balance_after, upper(status) AS status,
               decline_reason, TRY_CAST(is_fraud AS INTEGER) AS is_fraud, source_system FROM raw""")
    good = """event_id IS NOT NULL AND event_ts IS NOT NULL AND amount IS NOT NULL AND amount > 0
              AND type IS NOT NULL AND status IN ('APPROVED','DECLINED') AND is_fraud IN (0,1)"""
    con.execute(f"CREATE OR REPLACE TABLE transactions AS SELECT DISTINCT * FROM typed WHERE {good}")
    con.execute(f"CREATE OR REPLACE TABLE transactions_quarantine AS SELECT * FROM typed WHERE NOT COALESCE(({good}), false)")
    total = con.execute("SELECT COUNT(*) FROM raw").fetchone()[0]
    ok, bad = (con.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("transactions", "transactions_quarantine"))
    dup = total - bad - ok
    print(f"Files: {len(files)}  raw rows: {total:,}  loaded: {ok:,}  quarantined: {bad:,}  duplicates removed: {dup:,}")
    con.close()


if __name__ == "__main__":
    main()
