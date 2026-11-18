"""Load cleaned transactions into DuckDB, build the marts and check them.

Usage: python -m vacontracts.build
"""

import json
from pathlib import Path

import duckdb

from vacontracts.analysis import office_comparison
from vacontracts.config import CLEAN_DIR, MANIFEST_PATH, MARTS_DIR, PROJECT_ROOT, SQL_DIR

DATABASE_PATH = PROJECT_ROOT / "data" / "va_contracts.duckdb"
PARENT_OVERRIDES = PROJECT_ROOT / "seeds" / "parent_overrides.csv"
TOP_PARENT_COUNT = 4
# The extract is a dated snapshot and the published figure is live, so agencies'
# later corrections leave a small gap. Internal checks must match to the dollar.
PUBLISHED_TOLERANCE_SHARE = 0.0005
INTERNAL_TOLERANCE = 1.0
EXPORTED_TABLES = [
    "mart_competed_awards",
    "mart_competition_mix",
    "mart_daily_obligations",
    "mart_supplier_concentration",
    "mart_office_year",
]


class ReconciliationError(ValueError):
    """Raised when the data no longer adds up to the published totals."""


def load_transactions(connection: duckdb.DuckDBPyConnection, clean_dir: Path, overrides_path: Path) -> None:
    connection.execute(
        f"CREATE OR REPLACE TEMP TABLE parent_overrides AS SELECT * FROM read_csv('{overrides_path}', header = true)"
    )
    connection.execute(
        f"""
        CREATE OR REPLACE TABLE transactions AS
        SELECT
            t.*,
            COALESCE(o.parent_group, t.parent_name, t.recipient_name) AS parent_group
        FROM read_parquet('{clean_dir}/transactions_fy*.parquet') AS t
        LEFT JOIN parent_overrides AS o ON t.parent_name = o.parent_name
        """
    )


def run_models(connection: duckdb.DuckDBPyConnection, sql_dir: Path = SQL_DIR) -> None:
    connection.execute((sql_dir / "01_awards.sql").read_text())
    connection.execute((sql_dir / "02_competed_awards.sql").read_text())
    connection.execute(
        f"""
        CREATE OR REPLACE VIEW transactions_scoped AS
        WITH largest AS (
            SELECT parent_group FROM transactions GROUP BY parent_group
            ORDER BY SUM(obligation) DESC LIMIT {TOP_PARENT_COUNT}
        )
        SELECT t.*, t.parent_group IN (SELECT parent_group FROM largest) AS is_top_parent
        FROM transactions AS t
        """
    )
    connection.execute((sql_dir / "03_marts.sql").read_text())


def reconciliation_failures(connection: duckdb.DuckDBPyConnection, published: dict[int, float]) -> list[str]:
    """Check totals against USAspending, then each model against the transactions."""
    failures = []
    yearly = dict(connection.execute("SELECT fiscal_year, SUM(obligation) FROM transactions GROUP BY 1").fetchall())
    for fiscal_year, expected in published.items():
        actual = yearly.get(fiscal_year, 0.0)
        if abs(actual - expected) > abs(expected) * PUBLISHED_TOLERANCE_SHARE:
            failures.append(f"FY{fiscal_year}: ${actual:,.2f} against published ${expected:,.2f}")

    total = connection.execute("SELECT SUM(obligation) FROM transactions").fetchone()[0]
    for table, column in (("awards", "obligated_in_window"), ("mart_daily_obligations", "obligation")):
        modelled = connection.execute(f"SELECT SUM({column}) FROM {table}").fetchone()[0]
        if abs(modelled - total) > INTERNAL_TOLERANCE:
            failures.append(f"{table} sums to ${modelled:,.2f} against ${total:,.2f}")

    duplicates = connection.execute(
        "SELECT COUNT(*) - COUNT(DISTINCT transaction_key) FROM transactions"
    ).fetchone()[0]
    if duplicates:
        failures.append(f"{duplicates} duplicate transaction keys")

    award_rows, award_keys = connection.execute(
        "SELECT COUNT(*), COUNT(DISTINCT award_key) FROM awards"
    ).fetchone()
    if award_rows != award_keys:
        failures.append("awards has more than one row for an award")
    return failures


def export_marts(connection: duckdb.DuckDBPyConnection) -> None:
    MARTS_DIR.mkdir(parents=True, exist_ok=True)
    office_comparison(connection.execute("SELECT * FROM competed_awards").df()).to_csv(
        MARTS_DIR / "mart_office_comparison.csv", index=False
    )
    for table in EXPORTED_TABLES:
        connection.execute(f"COPY {table} TO '{MARTS_DIR / table}.csv' (HEADER, DELIMITER ',')")


def main() -> None:
    published = {
        int(year): entry["published_contract_total"]
        for year, entry in json.loads(MANIFEST_PATH.read_text()).items()
    }
    with duckdb.connect(DATABASE_PATH) as connection:
        load_transactions(connection, CLEAN_DIR, PARENT_OVERRIDES)
        run_models(connection)
        failures = reconciliation_failures(connection, published)
        if failures:
            raise ReconciliationError("; ".join(failures))
        export_marts(connection)
        for table in EXPORTED_TABLES:
            rows = connection.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            print(f"{table}: {rows:,} rows")


if __name__ == "__main__":
    main()
