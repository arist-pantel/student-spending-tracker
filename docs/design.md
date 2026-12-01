# V1 design

Terminal prompts and the Tkinter desktop interface call services, which validate inputs and coordinate repositories.
Repositories receive an open SQLite connection and contain parameterised SQL.
Services close connections and commit writes before reporting success.

## Data and integrity

Categories have a fixed income/expense type and a trimmed, nonempty name unique
within that type using SQLite NOCASE. Renaming preserves the ID and changes
the joined display of existing records.

Transactions contain positive integer pence, a calendar date, category reference,
optional note, and UTC creation timestamp. Monthly budgets contain one
nonnegative limit per month. Category budgets contain one nonnegative expense
limit per category and month.

Foreign keys are enabled on each connection with ON DELETE RESTRICT. Triggers
prevent category type changes and income-category budgets. Default categories
are seeded only when the categories table is first created. Existing databases
retain their categories, including intentionally empty lists.

## Rules

Filters combine with AND. Month ranges include the first day and exclude the
next month's first day. December 9999 uses a text sentinel after its final date.
Listing sorts date and ID descending, while export sorts both ascending.
Future dates count in their recorded month.

Edits replace amount, date, category, and note while preserving created_at.
Changing the category can change the transaction's derived type.

Reports read a consistent snapshot of transactions and budgets. Income and
expenses are positive totals. Net cash flow is income minus expenses. Remaining
is limit minus spending. Negative remaining is displayed as overspending.
Overall and category budgets are independent, and zero differs from missing.
Categories appear when they have spending, a budget, or both. Python integer
totals avoid SQLite SUM overflow.

## Export and failures

CSV uses UTF-8 and the standard csv module for correct delimiters and quoting.
Amounts have two decimal places without thousands separators. Currency is GBP.
Missing notes become empty fields, and timestamps are exported unchanged.

A temporary file beside the destination is flushed and synced before publication.
Confirmed overwrites use os.replace. New destinations use atomic hard-link
creation to reject concurrent path creation. Temporary files are cleaned up on
failure. Export rejects the database itself as a target. Validation and storage
failures produce an error message without announcing successful completion.

## Database location

Every entry point uses a single per-user data directory, independent of the
working directory. Windows uses LOCALAPPDATA, macOS uses Application Support,
and Linux uses XDG_DATA_HOME or ~/.local/share. SPENDING_TRACKER_DATABASE
overrides the path for explicit user configuration and isolated subprocess tests.
The double-click launcher resolves only its source import path from its location.
Financial records are never bundled with the application.
