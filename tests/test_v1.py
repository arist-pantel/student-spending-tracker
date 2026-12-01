import csv
from contextlib import closing

import pytest

from spending_tracker import services
from spending_tracker.database import get_connection, initialise_database
from spending_tracker.validation import MAX_AMOUNT_PENCE, month_bounds, parse_amount


@pytest.fixture
def tracker(tmp_path):
    path = tmp_path / "tracker.db"
    initialise_database(path)
    expense = services.add_category("Test expense", "expense", path)
    income = services.add_category("Test income", "income", path)
    return path, expense, income


def test_filters_combine_and_preserve_order(tracker):
    path, expense, income = tracker
    services.add_income("100", "2026-12-01", income, database_path=path)
    first = services.add_expense("1", "2026-12-31", expense, database_path=path)
    second = services.add_expense("2", "2026-12-31", expense, database_path=path)
    services.add_expense("3", "2027-01-01", expense, database_path=path)
    rows = services.list_transactions(
        path, month="2026-12", category_id=expense, transaction_type="expense"
    )
    assert [row["id"] for row in rows] == [second, first]
    assert services.list_transactions(
        path, category_id=expense, transaction_type="income"
    ) == []
    assert len(services.list_transactions(path)) == 4


@pytest.mark.parametrize("month,end", [
    ("2026-12", "2027-01-01"), ("2024-02", "2024-03-01"),
    ("0001-01", "0001-02-01"), ("9999-12", "9999-12-32"),
])
def test_month_boundaries(tracker, month, end):
    path, expense, _ = tracker
    assert month_bounds(month) == (month + "-01", end)
    transaction_id = services.add_expense("1", month + "-01", expense, database_path=path)
    assert services.list_transactions(path, month=month)[0]["id"] == transaction_id


@pytest.mark.parametrize("month", ["2026-1", "0000-01", "2026-13", "x", "2026-01-01"])
def test_invalid_months(tracker, month):
    with pytest.raises(ValueError):
        services.monthly_report(month, tracker[0])


def test_edit_preserves_timestamp_changes_type_and_clears_note(tracker):
    path, expense, income = tracker
    transaction_id = services.add_expense(
        "2", "2026-11-01", expense, "Old note", path
    )
    before = services.get_transaction(transaction_id, path)
    services.edit_transaction(transaction_id, "4.50", "2026-12-01", income, "", path)
    after = services.get_transaction(transaction_id, path)
    assert after["created_at"] == before["created_at"]
    assert after["transaction_type"] == "income"
    assert after["amount_pence"] == 450
    assert after["transaction_date"] == "2026-12-01"
    assert after["note"] is None
    with pytest.raises(ValueError):
        services.edit_transaction(transaction_id, "0", "2026-12-01", expense, "", path)
    assert dict(services.get_transaction(transaction_id, path)) == dict(after)
    services.delete_transaction(transaction_id, path)
    for action in (
        lambda: services.get_transaction(transaction_id, path),
        lambda: services.delete_transaction(transaction_id, path),
        lambda: services.edit_transaction(transaction_id, "1", "2026-01-01", expense, "", path),
    ):
        with pytest.raises(ValueError, match="does not exist"):
            action()


def test_independent_budgets_and_monthly_report(tracker):
    path, expense, income = tracker
    unused = services.add_category("Unused budget", "expense", path)
    services.add_income("1200", "2026-11-01", income, database_path=path)
    services.add_expense("850", "2026-11-30", expense, database_path=path)
    services.add_expense("10", "2026-12-01", expense, database_path=path)
    services.set_budget("2026-11", "1000", database_path=path)
    services.set_budget("2026-11", "800", expense, path)
    services.set_budget("2026-11", "0", unused, path)
    report = services.monthly_report("2026-11", path)
    assert (report["income_pence"], report["expenses_pence"], report["net_pence"]) == (120000, 85000, 35000)
    assert report["remaining_pence"] == 15000
    rows = {row["category_id"]: row for row in report["categories"]}
    assert rows[expense]["remaining_pence"] == -5000
    assert rows[unused]["budget_pence"] == rows[unused]["spent_pence"] == 0
    services.set_budget("2026-11", "0", database_path=path)
    assert services.monthly_report("2026-11", path)["remaining_pence"] == -85000
    services.remove_budget("2026-11", database_path=path)
    assert services.monthly_report("2026-11", path)["budget_pence"] is None
    services.remove_budget("2026-11", unused, path)
    services.delete_category(unused, path)
    with pytest.raises(ValueError, match="expense category"):
        services.set_budget("2026-11", "1", income, path)
    with pytest.raises(ValueError):
        services.set_budget("2026-11", "-1", database_path=path)


def test_empty_month_and_totals_above_sqlite_integer_range(tracker):
    path, expense, _ = tracker
    services.set_budget("2027-01", "10", expense, path)
    report = services.monthly_report("2027-01", path)
    assert report["income_pence"] == report["expenses_pence"] == report["net_pence"] == 0
    assert report["categories"][0]["remaining_pence"] == 1000
    for _ in range(2):
        services.add_expense("92233720368547758.07", "2026-11-01", expense, database_path=path)
    assert services.monthly_report("2026-11", path)["expenses_pence"] == MAX_AMOUNT_PENCE * 2
    assert parse_amount("0", allow_zero=True) == 0


def test_csv_order_unicode_quoting_and_overwrite(tracker, tmp_path):
    path, expense, income = tracker
    services.rename_category(expense, 'Books, "caf\u00e9"', path)
    later = services.add_expense("12.50", "2026-11-02", expense, 'Line 1\nLine 2, "quoted"', path)
    earlier = services.add_income("1000", "2026-11-01", income, database_path=path)
    services.add_expense("1", "2026-12-01", expense, database_path=path)
    destination = tmp_path / "exports" / "test.csv"
    assert services.export_csv(destination, "2026-11", database_path=path) == 2
    with destination.open(encoding="utf-8", newline="") as source:
        rows = list(csv.DictReader(source))
    assert [int(row["id"]) for row in rows] == [earlier, later]
    assert rows[0]["amount_gbp"] == "1000.00"
    assert rows[0]["note"] == ""
    assert rows[1]["category"] == 'Books, "caf\u00e9"'
    assert rows[1]["note"] == 'Line 1\nLine 2, "quoted"'
    original = destination.read_bytes()
    with pytest.raises(FileExistsError):
        services.export_csv(destination, database_path=path)
    assert destination.read_bytes() == original
    assert services.export_csv(destination, overwrite=True, database_path=path) == 3
    with pytest.raises(ValueError, match="database"):
        services.export_csv(path, overwrite=True, database_path=path)


def test_failed_export_preserves_destination_and_cleans_temporary_file(tracker, tmp_path, monkeypatch):
    path, _, _ = tracker
    destination = tmp_path / "out.csv"
    destination.write_text("existing", encoding="utf-8")
    def fail_replace(*args):
        raise OSError("Simulated failure")
    monkeypatch.setattr(services.os, "replace", fail_replace)
    with pytest.raises(OSError, match="Simulated"):
        services.export_csv(destination, overwrite=True, database_path=path)
    assert destination.read_text(encoding="utf-8") == "existing"
    assert not list(tmp_path.glob(".out.csv.*.tmp"))


def test_database_still_prevents_category_type_changes(tracker):
    import sqlite3
    path, expense, _ = tracker
    with closing(get_connection(path)) as connection, connection:
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                "UPDATE categories SET transaction_type = 'income' WHERE id = ?", (expense,)
            )
