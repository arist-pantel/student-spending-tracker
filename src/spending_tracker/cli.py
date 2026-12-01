import sqlite3
from pathlib import Path

from spending_tracker import services
from spending_tracker.validation import format_money, parse_amount, parse_date


def add_transaction_screen(transaction_type):
    """Collect and save either an expense or income."""
    categories = services.list_categories(transaction_type)

    if not categories:
        print(f"No {transaction_type} categories are available.")
        return

    print(f"\n{transaction_type.capitalize()} categories")

    for category in categories:
        print(f"{category['id']}. {category['name']}")

    print("\nEnter the category ID, or press Enter to cancel.")
    category_text = input("Category ID: ").strip()

    if not category_text:
        print("Cancelled.")
        return

    try:
        category_id = int(category_text)
    except ValueError:
        raise ValueError(
            "Category ID must be a whole number."
        ) from None

    # Check that the chosen ID belongs to a displayed category.
    selected_category = None

    for category in categories:
        if category["id"] == category_id:
            selected_category = category
            break

    if selected_category is None:
        raise ValueError("Choose one of the displayed category IDs.")

    amount_text = input("Amount in GBP, for example 12.50: ")
    date_text = input("Date as YYYY-MM-DD: ")
    note = input("Note (optional): ")

    print(f"\nType: {transaction_type}")
    print(f"Category: {selected_category['name']}")
    print(f"Amount entered: {amount_text}")
    print(f"Date entered: {date_text}")

    if note.strip():
        print(f"Note: {note.strip()}")

    confirmation = input(
        "Save this transaction? [y/N]: "
    ).strip().lower()

    if confirmation != "y":
        print("Cancelled.")
        return

    transaction_id = services.add_transaction(
        amount_text,
        date_text,
        category_id,
        transaction_type,
        note,
    )

    print(
        f"{transaction_type.capitalize()} saved "
        f"with ID {transaction_id}."
    )


def view_transactions_screen():
    month = input("Month YYYY-MM (Enter for all): ").strip() or None
    transaction_type = input("Type income/expense (Enter for both): ").strip().lower() or None
    category_text = input("Category ID (Enter for all): ").strip()
    category_id = int(category_text) if category_text else None
    transactions = services.list_transactions(
        month=month, category_id=category_id, transaction_type=transaction_type
    )

    if not transactions:
        print("\nNo transactions saved yet.")
        return

    print("\nSaved transactions")

    for transaction in transactions:
        amount = format_money(transaction["amount_pence"])

        print(
            f"\n#{transaction['id']} | "
            f"{transaction['transaction_date']} | "
            f"{transaction['transaction_type']} | "
            f"{transaction['category_name']} | "
            f"{amount}"
        )

        if transaction["note"]:
            print(f"  Note: {transaction['note']}")


def manage_categories_screen():
    transaction_type = input("Category type (expense/income, Enter to cancel): ").strip().lower()
    if not transaction_type:
        return

    categories = services.list_categories(transaction_type)
    print(f"\n{transaction_type.capitalize()} categories")
    for category in categories:
        print(f"{category['id']}. {category['name']}")
    if not categories:
        print("No categories of this type.")

    print("\n1. Add category")
    print("2. Rename category")
    print("3. Delete category")
    print("0. Back")
    choice = input("Choose an option: ").strip()

    if choice in ("", "0"):
        return
    if choice == "1":
        services.add_category(input("Category name: "), transaction_type)
        print("Category added.")
        return
    if choice not in ("2", "3"):
        raise ValueError("Choose 1, 2, 3, or 0.")

    category_text = input("Category ID (Enter to cancel): ").strip()
    if not category_text:
        return
    try:
        category_id = int(category_text)
    except ValueError:
        raise ValueError("Category ID must be a whole number.") from None

    selected = next((category for category in categories if category["id"] == category_id), None)
    if selected is None:
        raise ValueError("Choose one of the displayed category IDs.")

    if choice == "2":
        services.rename_category(category_id, input("New category name: "))
        print("Category renamed.")
        return

    confirmation = input(f"Delete {selected['name']} ({transaction_type})? [y/N]: ")
    if confirmation.strip().lower() != "y":
        print("Cancelled.")
        return
    services.delete_category(category_id)
    print("Category deleted.")


def confirm(prompt):
    return input(prompt + " [y/N]: ").strip().lower() == "y"


def show_transaction(transaction):
    print(
        f"#{transaction['id']} | {transaction['transaction_date']} | "
        f"{transaction['transaction_type']} | {transaction['category_name']} | "
        f"{format_money(transaction['amount_pence'])}"
    )
    if transaction["note"]:
        print(f"Note: {transaction['note']}")


def select_category(transaction_type=None):
    types = (transaction_type,) if transaction_type else ("expense", "income")
    categories = []
    for kind in types:
        rows = services.list_categories(kind)
        for row in rows:
            print(f"{row['id']}. {row['name']} ({kind})")
            categories.append(dict(row, transaction_type=kind))
    text = input("Category ID (Enter to cancel): ").strip()
    if not text:
        return None
    category_id = int(text)
    for category in categories:
        if category["id"] == category_id:
            return category
    raise ValueError("Choose one of the displayed category IDs.")


def edit_transaction_screen():
    text = input("Transaction ID (Enter to cancel): ").strip()
    if not text:
        return
    transaction_id = int(text)
    current = services.get_transaction(transaction_id)
    show_transaction(current)
    print("Press Enter to keep the existing value.")
    amount = input("New amount in GBP: ").strip()
    if not amount:
        pounds, pence = divmod(current["amount_pence"], 100)
        amount = f"{pounds}.{pence:02d}"
    date = input("New date YYYY-MM-DD: ").strip() or current["transaction_date"]
    print("Choose a category to change it, or Enter to keep it.")
    category = select_category()
    category_id = current["category_id"] if category is None else category["id"]
    note = input("New note (Enter to keep, /clear to remove): ")
    if not note:
        note = current["note"] or ""
    elif note.strip() == "/clear":
        note = ""
    preview = dict(current)
    preview.update(
        amount_pence=parse_amount(amount), transaction_date=parse_date(date),
        category_id=category_id, note=note.strip() or None,
    )
    if category is not None:
        preview.update(category_name=category["name"], transaction_type=category["transaction_type"])
    print("Updated transaction")
    show_transaction(preview)
    if confirm("Save these changes?"):
        services.edit_transaction(transaction_id, amount, date, category_id, note)
        print("Transaction updated.")
    else:
        print("Cancelled.")


def delete_transaction_screen():
    text = input("Transaction ID (Enter to cancel): ").strip()
    if not text:
        return
    transaction_id = int(text)
    show_transaction(services.get_transaction(transaction_id))
    if confirm("Delete this transaction?"):
        services.delete_transaction(transaction_id)
        print("Transaction deleted.")
    else:
        print("Cancelled.")


def budget_status(limit, remaining):
    if limit is None:
        return "No budget"
    if remaining < 0:
        return f"Limit {format_money(limit)} | Overspent {format_money(-remaining)}"
    return f"Limit {format_money(limit)} | Remaining {format_money(remaining)}"


def show_report(report):
    print(f"Monthly report for {report['month']}")
    print(f"Income: {format_money(report['income_pence'])}")
    print(f"Expenses: {format_money(report['expenses_pence'])}")
    print(f"Net cash flow: {format_money(report['net_pence'])}")
    print("Overall: " + budget_status(report["budget_pence"], report["remaining_pence"]))
    for category in report["categories"]:
        print(
            f"{category['category_name']} | Spent {format_money(category['spent_pence'])} | "
            + budget_status(category["budget_pence"], category["remaining_pence"])
        )


def monthly_report_screen():
    month = input("Month YYYY-MM (Enter to cancel): ").strip()
    if month:
        show_report(services.monthly_report(month))


def manage_budgets_screen():
    month = input("Month YYYY-MM (Enter to cancel): ").strip()
    if not month:
        return
    show_report(services.monthly_report(month))
    print("1. Set overall budget")
    print("2. Set category budget")
    print("3. Remove overall budget")
    print("4. Remove category budget")
    print("0. Back")
    choice = input("Choose an option: ").strip()
    if choice in ("", "0"):
        return
    if choice not in ("1", "2", "3", "4"):
        raise ValueError("Choose 1, 2, 3, 4, or 0.")
    category_id = None
    if choice in ("2", "4"):
        category = select_category("expense")
        if category is None:
            return
        category_id = category["id"]
    if choice in ("1", "2"):
        amount = input("Budget in GBP (zero is allowed): ")
        parsed = parse_amount(amount, allow_zero=True)
        if confirm(f"Set budget to {format_money(parsed)} for {month}?"):
            services.set_budget(month, amount, category_id)
            print("Budget saved.")
        else:
            print("Cancelled.")
    elif confirm(f"Remove this budget for {month}?"):
        services.remove_budget(month, category_id)
        print("Budget removed.")
    else:
        print("Cancelled.")


def export_csv_screen():
    month = input("Month YYYY-MM (Enter for all): ").strip() or None
    text = input("Destination CSV path (Enter to cancel): ").strip()
    if not text:
        return
    destination = Path(text)
    overwrite = destination.exists()
    if overwrite and not confirm(f"Overwrite {destination}?"):
        print("Cancelled.")
        return
    count = services.export_csv(destination, month, overwrite=overwrite)
    print(f"Exported {count} transactions to {destination}.")


def run():
    actions = {
        "1": lambda: add_transaction_screen("expense"),
        "2": view_transactions_screen,
        "3": lambda: add_transaction_screen("income"),
        "4": manage_categories_screen,
        "5": edit_transaction_screen,
        "6": delete_transaction_screen,
        "7": manage_budgets_screen,
        "8": monthly_report_screen,
        "9": export_csv_screen,
    }
    while True:
        print("\nStudent Spending Tracker")
        print("1. Add expense")
        print("2. View and filter transactions")
        print("3. Add income")
        print("4. Manage categories")
        print("5. Edit transaction")
        print("6. Delete transaction")
        print("7. Manage budgets")
        print("8. Monthly report")
        print("9. Export CSV")
        print("0. Exit")
        try:
            choice = input("Choose an option: ").strip()
            if choice == "0":
                print("Goodbye.")
                return
            action = actions.get(choice)
            if action is None:
                print("Choose an option from 0 to 9.")
            else:
                action()
        except ValueError as error:
            print(f"Invalid input: {error}")
        except (sqlite3.Error, OSError) as error:
            print(f"Could not access or save the data: {error}")
        except (KeyboardInterrupt, EOFError):
            print("\nGoodbye.")
            return
