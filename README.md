# Student Spending Tracker

A local desktop application for tracking student income, expenses, and monthly
budgets in GBP. Built with Python, Tkinter, and SQLite, with an optional terminal
interface and no third-party runtime dependencies.

## Features

- Add income and expenses with a date, category, and optional note.
- Filter transactions by month, category, and type.
- Edit transactions with a preview, or delete them after confirmation.
- Create, rename, and delete unused income and expense categories.
- Set, update, and remove overall and category monthly budgets independently.
- View income, spending, net cash flow, remaining budgets, and overspending.
- Export all transactions or a selected month to UTF-8 CSV.
- Save records locally between sessions.

## Requirements

- Python 3.11 or later.
- Tkinter, included with the standard python.org Windows installation.
- Git to clone the repository.

The instructions below use Windows PowerShell.

## Install

```powershell
git clone https://github.com/arist-pantel/student-spending-tracker.git
cd student-spending-tracker
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
```

## Open the desktop app

From the project folder, run the following command.

```powershell
.\.venv\Scripts\python.exe -m spending_tracker --gui
```

You can also double-click **Start Tracker.pyw**. This opens the app without a
terminal and uses the same per-user database as the module commands. It requires a working
Python file association on Windows. Use the command above if double-clicking
opens an editor or Windows asks which program to use.

A new installation starts with no transactions or budgets. Default income and
expense categories are created automatically. No example financial records
are loaded.

## First steps

1. Choose **Add transaction**, select expense or income, and enter the amount,
   date, category, and optional note. Choose **Review & save**, then confirm.
2. Open **Transactions** to browse or filter records. Blank month and All
   filters show every transaction. Double-click a row to edit it.
3. Open **Overview & budgets**, enter a month, and choose **Show month**.
   Use **Set budget** for an overall limit or an expense category limit.
4. Open **Categories** to add, rename, or delete unused categories.
5. Choose **Export CSV** on the Transactions tab to save all records or one month.

Changing a transaction to a category of the other type changes it between
income and expense. In the desktop edit form, an empty note removes the note.
A category used by a transaction or category budget cannot be deleted.
Remove its budget and transactions first if you want to delete it.

### Amounts and dates

Amounts accept values such as 12, 12.5, and 12.50. Transactions must be positive.
A budget can be zero, which differs from having no budget.

Dates use YYYY-MM-DD and months use YYYY-MM. Future dates are accepted and count
in their recorded calendar month.

Overall and category budgets are independent. Remaining is limit minus expense
spending. Negative remaining is shown as overspending. Net cash flow is income
minus expenses.

### CSV export

CSV files use UTF-8, exact two-decimal amounts, and oldest-first date/ID ordering.
Existing files require overwrite confirmation. The export includes all categories
and types for the selected month, or all months when left blank.

The columns are id, transaction_date, transaction_type, category, amount_gbp,
currency, note, and created_at. Currency is GBP. Missing notes produce empty fields.

## Terminal interface

Run from the project root.

```powershell
.\.venv\Scripts\python.exe -m spending_tracker
```

Follow the numbered menus. Only y confirms a prompted action. During editing,
Enter keeps an existing field and /clear removes its note. Ctrl+C exits.

Both interfaces use the same local database.

## Tests

Install the development dependencies, then run the test suite.

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
.\.venv\Scripts\python.exe -m pytest -v
```

Tests use temporary databases and invented records. Desktop tests run when Tkinter and a graphical desktop session are available.
They are skipped when either is unavailable. Tests cover validation, persistence,
database constraints, filtering, editing, deletion, budgets, reports, CSV failure
handling, and desktop and terminal workflows.

## Project structure

| Path | Responsibility |
| --- | --- |
| src/spending_tracker/gui.py | Desktop window, forms, and confirmations |
| src/spending_tracker/cli.py | Terminal input and output |
| src/spending_tracker/services.py | Business rules and transaction coordination |
| src/spending_tracker/repositories.py | Parameterised SQL |
| src/spending_tracker/database.py | Connections, schema, and initial categories |
| src/spending_tracker/validation.py | Monetary and calendar validation |
| tests/ | Automated regression tests |
| docs/design.md | Data model and implementation decisions |

The interfaces share a service layer. Money is stored as integer pence to avoid
floating-point rounding errors. Reports sum using Python integers.

## Local data and limitations

All launch methods use the same per-user database, independent of the current
working directory. It is created automatically on first launch.

| Platform | Default database |
| --- | --- |
| Windows | %LOCALAPPDATA%/StudentSpendingTracker/spending_tracker.db |
| macOS | ~/Library/Application Support/StudentSpendingTracker/spending_tracker.db |
| Linux | ~/.local/share/StudentSpendingTracker/spending_tracker.db |

Linux respects XDG_DATA_HOME when set. To use a different database, set the
SPENDING_TRACKER_DATABASE environment variable to an absolute file path before
launching. This is also how subprocess tests isolate their data.

Earlier versions stored data/spending_tracker.db in the project folder. To keep
records from one of those versions, close the app and copy that file to the new
location before the first launch. If the destination already contains records,
back it up before replacing it.

Databases, backups, exports, caches, and virtual environments are excluded by
.gitignore. Personal financial records should stay local. The database is
plaintext and has no authentication or encryption.

This version supports one local user and GBP. It assumes one running app instance.
Bank connections, payments, shared accounts, recurring transactions, multiple
currencies, and CSV import are outside its scope. SQLite NOCASE has limited
Unicode case folding. Creating a new CSV export requires filesystem hard-link
support.
