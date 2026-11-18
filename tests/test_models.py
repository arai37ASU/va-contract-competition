"""SQL models against a tiny award history whose answers are worked out by hand."""

import duckdb
import pandas as pd
import pytest

from vacontracts.build import ReconciliationError, reconciliation_failures, run_models


def row(key, award, modification, date, obligation, potential, end="2025-12-31", action_type=None, offers=1,
        code_class="Competed", vehicle="Standalone award", parent="Firm A", fiscal_year=2024):
    return {
        "transaction_key": key, "award_key": award, "piid": award, "parent_piid": None,
        "modification_number": modification, "is_base_action": modification == "0",
        "action_date": pd.Timestamp(date), "fiscal_year": fiscal_year, "action_type": action_type,
        "obligation": obligation, "cumulative_obligation": obligation, "cumulative_potential_value": potential,
        "current_end_date": pd.Timestamp(end), "potential_end_date": pd.Timestamp(end), "office_code": "X1",
        "office_name": "Office X", "recipient_uei": "U1", "recipient_name": parent, "parent_group": parent,
        "psc": "6515", "psc_group": "65", "psc_description": "Medical", "naics": 1, "award_type": "PURCHASE ORDER",
        "vehicle_group": vehicle, "competition_class": code_class, "extent_competed": "x",
        "set_aside_group": "No set-aside", "pricing_type": "FFP", "offers": offers,
    }


@pytest.fixture
def connection():
    rows = [
        # Grows from $100 to $130 and the end date moves 31 days. The running total must not be summed.
        row("t1", "A", "0", "2024-01-01", 100.0, 100.0),
        row("t2", "A", "P00002", "2024-03-01", 10.0, 130.0, end="2026-01-31", action_type="CHANGE ORDER"),
        row("t3", "A", "P00001", "2024-02-01", 20.0, 120.0, action_type="ADDITIONAL WORK (NEW AGREEMENT)"),
        # First seen as a modification, so it began before the data starts.
        row("t4", "B", "P00009", "2024-01-05", -50.0, 500.0, offers=3),
        # Not competed, and an order: neither belongs in the competed population.
        row("t5", "C", "0", "2024-01-06", 70.0, 70.0, code_class="Not competed", parent="Firm B"),
        row("t6", "D", "0", "2024-01-07", 80.0, 80.0, vehicle="Order, single-award vehicle", parent="Firm B"),
        row("t7", "E", "0", "2024-01-08", 90.0, 90.0, offers=4, parent="Firm C"),
    ]
    frame = pd.DataFrame(rows)
    connection = duckdb.connect()
    connection.register("source", frame)
    connection.execute("CREATE TABLE transactions AS SELECT * FROM source")
    run_models(connection)
    yield connection
    connection.close()


def award(connection, key):
    cursor = connection.execute("SELECT * FROM awards WHERE award_key = ?", [key])
    columns = [item[0] for item in cursor.description]
    return dict(zip(columns, cursor.fetchone()))


def test_one_row_per_award(connection):
    assert connection.execute("SELECT COUNT(*) FROM awards").fetchone()[0] == 5


def test_obligations_sum_across_modifications(connection):
    assert award(connection, "A")["obligated_in_window"] == 130


def test_value_growth_uses_first_and_last_running_totals(connection):
    result = award(connection, "A")
    assert (result["initial_value"], result["value_change"]) == (100, 30)


def test_schedule_change_is_measured_in_days(connection):
    assert award(connection, "A")["schedule_change_days"] == 31


def test_modification_types_are_counted(connection):
    result = award(connection, "A")
    assert (result["modification_count"], result["change_orders"], result["additional_work_actions"]) == (2, 1, 1)


def test_award_first_seen_as_a_modification_is_flagged(connection):
    assert award(connection, "B")["base_action_in_window"] is False


def test_competed_population_excludes_what_it_should(connection):
    keys = {row[0] for row in connection.execute("SELECT award_key FROM competed_awards").fetchall()}
    assert keys == {"A", "E"}


def test_negative_obligations_stay_in_the_totals(connection):
    assert connection.execute("SELECT SUM(obligation) FROM mart_daily_obligations").fetchone()[0] == 320


def test_concentration_shares_sum_to_one(connection):
    last = connection.execute(
        "SELECT MAX(cumulative_share) FROM mart_supplier_concentration WHERE fiscal_year = 2024"
    ).fetchone()[0]
    assert last == pytest.approx(1)


def test_office_rate_counts_awards_not_dollars(connection):
    result = connection.execute("SELECT one_offer_rate FROM mart_office_year").fetchone()[0]
    assert result == 0.5


def test_reconciliation_passes_when_totals_match(connection):
    assert reconciliation_failures(connection, {2024: 320.0}) == []


def test_reconciliation_reports_a_mismatch(connection):
    failures = reconciliation_failures(connection, {2024: 400.0})
    assert len(failures) == 1
    assert "FY2024" in failures[0]


def test_small_snapshot_drift_is_allowed_against_published_totals(connection):
    assert reconciliation_failures(connection, {2024: 320.1}) == []


def test_error_type_is_available():
    assert issubclass(ReconciliationError, ValueError)
