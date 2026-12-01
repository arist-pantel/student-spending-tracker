# Student Spending Tracker

A local Python terminal application for student income, spending, and budgets.
Python 3.11 or later is required. SQLite is included with Python, and there are
no runtime dependencies.

## Features

- Add income and expenses with dates, categories, and optional notes.
- List transactions newest first and combine month, category, and type filters.
- Edit transactions with a preview and delete them with confirmation.
- Manage income and expense categories, including renaming and deleting unused categories.
- Set, update, and remove independent overall and category monthly budgets.
- Show monthly income, expenses, net cash flow, remaining limits, and overspending.
- Export all records or a selected month as UTF-8 CSV.
- Preserve local data across restarts and validate money and calendar dates.

## Setup and run on Windows

Run from the repository root.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m spending_tracker
```

The editable installation picks up source changes. Activation is optional when
using the virtual environment executable directly.

## Using the menus

Dates use YYYY-MM-DD and months use YYYY-MM. Future dates are allowed and count
in their recorded month. Transactions need positive amounts. Budgets accept zero.

View and filter transactions accepts blank filters for all records. Every
supplied filter applies together. Category IDs appear in category management.

Edit transaction shows the original and a preview. Enter keeps the existing
field. Use /clear to remove a note. Changing to a category of the other type
changes the transaction type. Creation timestamps are preserved.

Overall and category budgets are independent. Missing budgets differ from zero
limits. Remove a category budget to stop it blocking deletion of an unused category.

CSV export accepts a path such as exports/2026-11.csv. Existing files require
overwrite confirmation. Rows sort oldest first, then by ID. Columns are
id,transaction_date,transaction_type,category,amount_gbp,currency,note,created_at.
Amounts have exactly two decimal places. A temporary file is completed beside
the destination before publication.

Only y confirms a prompted action. Other answers cancel. Ctrl+C or end of input exits.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

Tests use temporary databases and synthetic records. Coverage includes data
integrity, persistence, category management, combined filters, month boundaries,
editing, independent budgets, reports, CSV quoting, and failure handling.

## Structure

| Module | Responsibility |
| --- | --- |
| cli.py | Terminal prompts, previews, and confirmations |
| services.py | Validation, business rules, reports, export, and write coordination |
| repositories.py | Parameterised SQL |
| database.py | Schema, connections, guards, and default categories |
| validation.py | Money, dates, months, and display |

Modules live in src/spending_tracker. Money uses integer pence to avoid
floating-point rounding. Reports use Python integers so aggregate totals can
exceed SQLite's range for an individual amount. See docs/design.md and
examples/terminal-demo.md for the design and a synthetic walkthrough.

## Privacy and limitations

The relative database path is data/spending_tracker.db, so run from the project
root. Local databases, exports, caches, and virtual environments are ignored by
Git. The database stores records locally in plaintext. Use synthetic examples
for public screenshots.

V1 supports one local user and GBP. Bank connections, payments, authentication,
shared accounts, recurring transactions, CSV import, and a GUI are outside its
scope. SQLite NOCASE has limited Unicode case folding. The terminal assumes a
single user and does not detect simultaneous edits in other instances.
Creating a new CSV destination requires a filesystem supporting hard links.
