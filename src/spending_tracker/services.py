import csv
import os
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path


from spending_tracker import repositories
from spending_tracker.database import (
    DEFAULT_DATABASE_PATH,
    get_connection,
)
from spending_tracker.validation import parse_amount, parse_date, parse_month, month_bounds


def validate_transaction_type(transaction_type):
    """Only income and expense are valid transaction types."""
    if transaction_type not in ("income", "expense"):
        raise ValueError("Transaction type must be income or expense.")


def list_categories(
    transaction_type,
    database_path=DEFAULT_DATABASE_PATH,
):
    validate_transaction_type(transaction_type)

    connection = get_connection(database_path)

    try:
        return repositories.get_categories(
            connection, transaction_type
        )
    finally:
        connection.close()


def add_transaction(
    amount_text,
    date_text,
    category_id,
    transaction_type,
    note="",
    database_path=DEFAULT_DATABASE_PATH,
):
    """Validate and save an income or expense transaction."""
    validate_transaction_type(transaction_type)

    amount_pence = parse_amount(amount_text)
    transaction_date = parse_date(date_text)

    _validate_category_id(category_id)

    note = note.strip() or None

    connection = get_connection(database_path)

    try:
        with connection:
            category = repositories.get_category(
                connection, category_id
            )

            if category is None:
                raise ValueError("That category does not exist.")

            if category["transaction_type"] != transaction_type:
                if transaction_type == "expense":
                    raise ValueError("Choose an expense category.")

                raise ValueError("Choose an income category.")

            transaction_id = repositories.insert_transaction(
                connection,
                amount_pence,
                transaction_date,
                category_id,
                note,
            )

        return transaction_id

    finally:
        connection.close()


def add_expense(
    amount_text,
    date_text,
    category_id,
    note="",
    database_path=DEFAULT_DATABASE_PATH,
):
    """Save an expense using the shared transaction function."""
    return add_transaction(
        amount_text,
        date_text,
        category_id,
        transaction_type="expense",
        note=note,
        database_path=database_path,
    )


def add_income(
    amount_text,
    date_text,
    category_id,
    note="",
    database_path=DEFAULT_DATABASE_PATH,
):
    """Save income using the shared transaction function."""
    return add_transaction(
        amount_text,
        date_text,
        category_id,
        transaction_type="income",
        note=note,
        database_path=database_path,
    )


def list_transactions(database_path=DEFAULT_DATABASE_PATH, *, month=None,
                      category_id=None, transaction_type=None):
    start, end = month_bounds(month) if month is not None else (None, None)
    if category_id is not None:
        _validate_category_id(category_id)
    if transaction_type is not None:
        validate_transaction_type(transaction_type)
    with closing(get_connection(database_path)) as connection:
        return repositories.get_transactions(
            connection, start, end, category_id, transaction_type
        )



def _validate_category_name(name):
    name = name.strip()
    if not name or "\x00" in name:
        raise ValueError("Enter a valid category name.")
    return name


def _validate_category_id(category_id):
    if type(category_id) is not int or not 0 < category_id <= 2**63 - 1:
        raise ValueError("Choose a valid category ID.")


def add_category(name, transaction_type, database_path=DEFAULT_DATABASE_PATH):
    validate_transaction_type(transaction_type)
    name = _validate_category_name(name)
    connection = get_connection(database_path)

    try:
        with connection:
            return repositories.insert_category(connection, name, transaction_type)
    except sqlite3.IntegrityError as error:
        if error.sqlite_errorcode == sqlite3.SQLITE_CONSTRAINT_UNIQUE:
            raise ValueError("A category with that name already exists for this type.") from None
        raise
    finally:
        connection.close()


def rename_category(category_id, name, database_path=DEFAULT_DATABASE_PATH):
    _validate_category_id(category_id)
    name = _validate_category_name(name)
    connection = get_connection(database_path)

    try:
        with connection:
            if not repositories.update_category_name(connection, category_id, name):
                raise ValueError("That category does not exist.")
    except sqlite3.IntegrityError as error:
        if error.sqlite_errorcode == sqlite3.SQLITE_CONSTRAINT_UNIQUE:
            raise ValueError("A category with that name already exists for this type.") from None
        raise
    finally:
        connection.close()


def delete_category(category_id, database_path=DEFAULT_DATABASE_PATH):
    _validate_category_id(category_id)
    connection = get_connection(database_path)

    try:
        with connection:
            if not repositories.delete_category(connection, category_id):
                raise ValueError("That category does not exist.")
    except sqlite3.IntegrityError as error:
        # SQLite can report ON DELETE RESTRICT as a trigger constraint.
        if str(error) == "FOREIGN KEY constraint failed":
            raise ValueError("This category is used by a transaction or category budget.") from None
        raise
    finally:
        connection.close()


def _validate_transaction_id(transaction_id):
    if type(transaction_id) is not int or not 0 < transaction_id <= 2**63 - 1:
        raise ValueError("Choose a valid transaction ID.")


def get_transaction(transaction_id, database_path=DEFAULT_DATABASE_PATH):
    _validate_transaction_id(transaction_id)
    with closing(get_connection(database_path)) as connection:
        row = repositories.get_transaction(connection, transaction_id)
        if row is None:
            raise ValueError("That transaction does not exist.")
        return row


def edit_transaction(transaction_id, amount_text, date_text, category_id,
                     note="", database_path=DEFAULT_DATABASE_PATH):
    _validate_transaction_id(transaction_id)
    _validate_category_id(category_id)
    amount = parse_amount(amount_text)
    date = parse_date(date_text)
    with closing(get_connection(database_path)) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        if repositories.get_category(connection, category_id) is None:
            raise ValueError("That category does not exist.")
        if not repositories.update_transaction(
            connection, transaction_id, amount, date, category_id, note.strip() or None
        ):
            raise ValueError("That transaction does not exist.")


def delete_transaction(transaction_id, database_path=DEFAULT_DATABASE_PATH):
    _validate_transaction_id(transaction_id)
    with closing(get_connection(database_path)) as connection, connection:
        if not repositories.delete_transaction(connection, transaction_id):
            raise ValueError("That transaction does not exist.")


def set_budget(month, amount_text, category_id=None, database_path=DEFAULT_DATABASE_PATH):
    month = parse_month(month)
    amount = parse_amount(amount_text, allow_zero=True)
    if category_id is not None:
        _validate_category_id(category_id)
    with closing(get_connection(database_path)) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        if category_id is not None:
            category = repositories.get_category(connection, category_id)
            if category is None:
                raise ValueError("That category does not exist.")
            if category["transaction_type"] != "expense":
                raise ValueError("Spending budgets require an expense category.")
        repositories.set_budget(connection, month, amount, category_id)


def remove_budget(month, category_id=None, database_path=DEFAULT_DATABASE_PATH):
    month = parse_month(month)
    if category_id is not None:
        _validate_category_id(category_id)
    with closing(get_connection(database_path)) as connection, connection:
        if not repositories.remove_budget(connection, month, category_id):
            raise ValueError("No budget exists for that selection.")


def monthly_report(month, database_path=DEFAULT_DATABASE_PATH):
    month = parse_month(month)
    start, end = month_bounds(month)
    with closing(get_connection(database_path)) as connection, connection:
        # Read transactions and both budget types from one consistent snapshot.
        connection.execute("BEGIN")
        transactions = repositories.get_transactions(connection, start, end)
        limit = repositories.get_monthly_budget(connection, month)
        budgets = repositories.get_category_budgets(connection, month)

    categories = {
        row["category_id"]: {
            "category_id": row["category_id"],
            "category_name": row["category_name"],
            "spent_pence": 0,
            "budget_pence": row["amount_pence"],
        } for row in budgets
    }
    income = expenses = 0
    for row in transactions:
        if row["transaction_type"] == "income":
            income += row["amount_pence"]
        else:
            expenses += row["amount_pence"]
            category = categories.setdefault(row["category_id"], {
                "category_id": row["category_id"],
                "category_name": row["category_name"],
                "spent_pence": 0, "budget_pence": None,
            })
            category["spent_pence"] += row["amount_pence"]
    for category in categories.values():
        budget = category["budget_pence"]
        category["remaining_pence"] = (
            None if budget is None else budget - category["spent_pence"]
        )
    return {
        "month": month, "income_pence": income, "expenses_pence": expenses,
        "net_pence": income - expenses, "budget_pence": limit,
        "remaining_pence": None if limit is None else limit - expenses,
        "categories": sorted(categories.values(), key=lambda row: row["category_name"].casefold()),
    }


def export_csv(destination, month=None, *, overwrite=False,
               database_path=DEFAULT_DATABASE_PATH):
    """Write a complete UTF-8 CSV beside its destination before publishing it."""
    start, end = month_bounds(month) if month is not None else (None, None)
    destination = Path(destination)
    if destination.exists() and not overwrite:
        raise FileExistsError("The export already exists.")
    if destination.resolve() == Path(database_path).resolve():
        raise ValueError("Choose a different path from the database.")
    with closing(get_connection(database_path)) as connection:
        transactions = repositories.get_transactions(connection, start, end, ascending=True)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="", dir=destination.parent,
            prefix="." + destination.name + ".", suffix=".tmp", delete=False,
        ) as output:
            temporary = Path(output.name)
            writer = csv.writer(output)
            writer.writerow([
                "id", "transaction_date", "transaction_type", "category",
                "amount_gbp", "currency", "note", "created_at",
            ])
            for row in transactions:
                pounds, pence = divmod(row["amount_pence"], 100)
                writer.writerow([
                    row["id"], row["transaction_date"], row["transaction_type"],
                    row["category_name"], f"{pounds}.{pence:02d}", "GBP",
                    row["note"] or "", row["created_at"],
                ])
            output.flush()
            os.fsync(output.fileno())
        if overwrite:
            os.replace(temporary, destination)
        else:
            # Hard-link creation fails atomically if another export claimed the path.
            os.link(temporary, destination)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return len(transactions)
