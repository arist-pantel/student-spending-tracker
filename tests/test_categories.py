from contextlib import closing

import pytest

from spending_tracker import services
from spending_tracker.database import SCHEMA, get_connection, initialise_database


@pytest.fixture
def database_path(tmp_path):
    path = tmp_path / "tracker.db"
    initialise_database(path)
    return path


def test_category_names_are_trimmed_and_unique_within_type(database_path):
    expense_id = services.add_category("  Books  ", "expense", database_path)
    income_id = services.add_category("books", "income", database_path)

    assert expense_id != income_id
    assert "Books" in {
        row["name"] for row in services.list_categories("expense", database_path)
    }
    with pytest.raises(ValueError, match="already exists"):
        services.add_category("BOOKS", "expense", database_path)
    with pytest.raises(ValueError, match="already exists"):
        groceries = next(
            row for row in services.list_categories("expense", database_path)
            if row["name"] == "Groceries"
        )
        services.rename_category(groceries["id"], "books", database_path)
    with pytest.raises(ValueError, match="valid category name"):
        services.add_category("  ", "expense", database_path)
    with pytest.raises(ValueError, match="income or expense"):
        services.add_category("Books", "other", database_path)


def test_default_category_changes_survive_restart(database_path):
    ids = {
        row["name"]: row["id"]
        for row in services.list_categories("expense", database_path)
    }
    services.rename_category(ids["Groceries"], "Food shop", database_path)
    services.delete_category(ids["Eating out"], database_path)

    initialise_database(database_path)

    names = {
        row["name"]: row["id"]
        for row in services.list_categories("expense", database_path)
    }
    assert names["Food shop"] == ids["Groceries"]
    assert "Groceries" not in names
    assert "Eating out" not in names


def test_existing_database_keeps_its_categories(tmp_path):
    path = tmp_path / "legacy.db"
    with closing(get_connection(path)) as connection, connection:
        connection.executescript(SCHEMA)
        connection.execute(
            "INSERT INTO categories VALUES (?, ?, ?);",
            (42, "Existing category", "expense"),
        )

    initialise_database(path)

    rows = services.list_categories("expense", path)
    assert [tuple(row) for row in rows] == [(42, "Existing category")]
    assert services.list_categories("income", path) == []


@pytest.mark.parametrize("operation", [services.rename_category, services.delete_category])
def test_category_operations_report_missing_ids(database_path, operation):
    args = ("New name",) if operation == services.rename_category else ()
    with pytest.raises(ValueError, match="does not exist"):
        operation(999, *args, database_path=database_path)


def test_transaction_category_can_be_renamed_but_cannot_be_deleted(database_path):
    category_id = services.add_category("Books", "expense", database_path)
    services.add_expense("12.50", "2026-11-12", category_id, database_path=database_path)
    services.rename_category(category_id, "Textbooks", database_path)

    with pytest.raises(ValueError, match="used by a transaction or category budget"):
        services.delete_category(category_id, database_path)

    transaction, = services.list_transactions(database_path)
    assert transaction["category_name"] == "Textbooks"
    assert transaction["transaction_type"] == "expense"


def test_category_with_budget_cannot_be_deleted(database_path):
    category_id = services.add_category("Books", "expense", database_path)
    with closing(get_connection(database_path)) as connection, connection:
        connection.execute(
            "INSERT INTO category_budgets (month, category_id, amount_pence) "
            "VALUES (?, ?, ?);",
            ("2026-11", category_id, 1000),
        )

    with pytest.raises(ValueError, match="used by a transaction or category budget"):
        services.delete_category(category_id, database_path)

    assert category_id in {
        row["id"] for row in services.list_categories("expense", database_path)
    }
