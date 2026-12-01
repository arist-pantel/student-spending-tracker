def get_categories(connection, transaction_type):
    """Return categories belonging to the requested type."""
    return connection.execute(
        """
        SELECT id, name
        FROM categories
        WHERE transaction_type = ?
        ORDER BY name;
        """,
        (transaction_type,),
    ).fetchall()


def get_category(connection, category_id):
    """Return one category, or None if it does not exist."""
    return connection.execute(
        """
        SELECT id, name, transaction_type
        FROM categories
        WHERE id = ?;
        """,
        (category_id,),
    ).fetchone()


def insert_transaction(
    connection,
    amount_pence,
    transaction_date,
    category_id,
    note,
):
    """Insert a transaction and return its ID."""
    cursor = connection.execute(
        """
        INSERT INTO transactions (
            amount_pence,
            transaction_date,
            category_id,
            note
        )
        VALUES (?, ?, ?, ?);
        """,
        (amount_pence, transaction_date, category_id, note),
    )

    return cursor.lastrowid


TRANSACTION_SELECT = """
    SELECT t.id, t.amount_pence, t.transaction_date, t.category_id,
           t.note, t.created_at, c.name AS category_name, c.transaction_type
    FROM transactions AS t
    JOIN categories AS c ON c.id = t.category_id
"""


def get_transactions(connection, start=None, end=None, category_id=None,
                     transaction_type=None, ascending=False):
    conditions = []
    values = []
    for column, operator, value in (
        ("t.transaction_date", ">=", start),
        ("t.transaction_date", "<", end),
        ("t.category_id", "=", category_id),
        ("c.transaction_type", "=", transaction_type),
    ):
        if value is not None:
            conditions.append(f"{column} {operator} ?")
            values.append(value)
    where = " WHERE " + " AND ".join(conditions) if conditions else ""
    direction = "ASC" if ascending else "DESC"
    return connection.execute(
        TRANSACTION_SELECT + where
        + f" ORDER BY t.transaction_date {direction}, t.id {direction}",
        values,
    ).fetchall()


def get_transaction(connection, transaction_id):
    return connection.execute(
        TRANSACTION_SELECT + " WHERE t.id = ?", (transaction_id,)
    ).fetchone()


def update_transaction(connection, transaction_id, amount, date, category_id, note):
    return connection.execute(
        """UPDATE transactions
           SET amount_pence = ?, transaction_date = ?, category_id = ?, note = ?
           WHERE id = ?""",
        (amount, date, category_id, note, transaction_id),
    ).rowcount


def delete_transaction(connection, transaction_id):
    return connection.execute(
        "DELETE FROM transactions WHERE id = ?", (transaction_id,)
    ).rowcount


def get_monthly_budget(connection, month):
    row = connection.execute(
        "SELECT amount_pence FROM monthly_budgets WHERE month = ?", (month,)
    ).fetchone()
    return None if row is None else row["amount_pence"]


def get_category_budgets(connection, month):
    return connection.execute(
        """SELECT b.category_id, c.name AS category_name, b.amount_pence
           FROM category_budgets AS b JOIN categories AS c ON c.id = b.category_id
           WHERE b.month = ? ORDER BY c.name""", (month,)
    ).fetchall()


def set_budget(connection, month, amount, category_id=None):
    if category_id is None:
        connection.execute(
            """INSERT INTO monthly_budgets (month, amount_pence) VALUES (?, ?)
               ON CONFLICT(month) DO UPDATE SET amount_pence = excluded.amount_pence""",
            (month, amount),
        )
    else:
        connection.execute(
            """INSERT INTO category_budgets (month, category_id, amount_pence)
               VALUES (?, ?, ?) ON CONFLICT(month, category_id)
               DO UPDATE SET amount_pence = excluded.amount_pence""",
            (month, category_id, amount),
        )


def remove_budget(connection, month, category_id=None):
    if category_id is None:
        return connection.execute(
            "DELETE FROM monthly_budgets WHERE month = ?", (month,)
        ).rowcount
    return connection.execute(
        "DELETE FROM category_budgets WHERE month = ? AND category_id = ?",
        (month, category_id),
    ).rowcount



def insert_category(connection, name, transaction_type):
    cursor = connection.execute(
        "INSERT INTO categories (name, transaction_type) VALUES (?, ?);",
        (name, transaction_type),
    )
    return cursor.lastrowid


def update_category_name(connection, category_id, name):
    cursor = connection.execute(
        "UPDATE categories SET name = ? WHERE id = ?;",
        (name, category_id),
    )
    return cursor.rowcount


def delete_category(connection, category_id):
    cursor = connection.execute(
        "DELETE FROM categories WHERE id = ?;",
        (category_id,),
    )
    return cursor.rowcount
