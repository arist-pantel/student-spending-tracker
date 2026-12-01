"""Desktop interface using the same services as the terminal application."""

from datetime import date
from pathlib import Path
import sqlite3
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from spending_tracker import services
from spending_tracker.database import DEFAULT_DATABASE_PATH, initialise_database
from spending_tracker.validation import format_money, parse_amount, parse_date


BACKGROUND = "#f3f5f8"
INK = "#182b42"
MUTED = "#607087"
ACCENT = "#176b58"


def amount_text(pence):
    pounds, pennies = divmod(pence, 100)
    return f"{pounds}.{pennies:02d}"


class TrackerApp:
    """Own the window state and translate user actions into service calls."""

    def __init__(self, root, database_path=DEFAULT_DATABASE_PATH):
        self.root = root
        self.database_path = Path(database_path)
        self.month = tk.StringVar(value=date.today().strftime("%Y-%m"))
        self.filter_month = tk.StringVar()
        self.filter_type = tk.StringVar(value="All types")
        self.filter_category = tk.StringVar(value="All categories")
        self.status = tk.StringVar(value="Ready")
        root.title("Student Spending Tracker")
        width = min(1180, root.winfo_screenwidth() - 80)
        height = min(800, root.winfo_screenheight() - 100)
        root.geometry(f"{width}x{height}")
        root.minsize(900, 620)
        root.configure(bg=BACKGROUND)
        root.report_callback_exception = self.callback_error
        self.configure_styles()
        self.build()
        self.refresh()

    def configure_styles(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure(".", font=("Segoe UI", 10), background=BACKGROUND, foreground=INK)
        style.configure("TFrame", background=BACKGROUND)
        style.configure("TLabel", background=BACKGROUND)
        style.configure("Title.TLabel", font=("Segoe UI", 25, "bold"))
        style.configure("Sub.TLabel", foreground=MUTED)
        style.configure("Value.TLabel", font=("Segoe UI", 23, "bold"))
        style.configure("TButton", padding=(14, 9), background="#e3e9ef")
        style.configure("Accent.TButton", background=ACCENT, foreground="white")
        style.map("Accent.TButton", background=[("active", "#125444")])
        style.configure("TEntry", padding=7, fieldbackground="white")
        style.configure("TCombobox", padding=6, fieldbackground="white")
        style.configure("Treeview", rowheight=36, background="white", fieldbackground="white")
        style.configure("Treeview.Heading", padding=9, font=("Segoe UI", 10, "bold"))
        style.map("Treeview", background=[("selected", ACCENT)])
        style.configure("TNotebook.Tab", padding=(22, 11))

    def call(self, function, *args, **kwargs):
        return function(*args, database_path=self.database_path, **kwargs)

    def callback_error(self, exception_type, error, traceback):
        if isinstance(error, (ValueError, sqlite3.Error, OSError)):
            messagebox.showerror("Unable to complete action", str(error), parent=self.root)
        else:
            import traceback as traceback_module
            traceback_module.print_exception(exception_type, error, traceback)
            messagebox.showerror("Application error", str(error), parent=self.root)

    def build(self):
        content = ttk.Frame(self.root, padding=24)
        content.pack(fill="both", expand=True)
        header = ttk.Frame(content)
        header.pack(fill="x", pady=(0, 22))
        ttk.Label(header, text="Student Spending Tracker", style="Title.TLabel").pack(side="left")
        ttk.Button(header, text="+ Add transaction", style="Accent.TButton",
                   command=self.transaction_dialog).pack(side="right")
        ttk.Label(content, text="Your money, month by month · GBP · Stored on this computer",
                  style="Sub.TLabel").pack(anchor="w", pady=(0, 18))
        notebook = ttk.Notebook(content)
        notebook.pack(fill="both", expand=True)
        self.overview = ttk.Frame(notebook, padding=18)
        self.transactions = ttk.Frame(notebook, padding=18)
        self.categories = ttk.Frame(notebook, padding=18)
        notebook.add(self.overview, text="Overview & budgets")
        notebook.add(self.transactions, text="Transactions")
        notebook.add(self.categories, text="Categories")
        self.build_overview()
        self.build_transactions()
        self.build_categories()
        footer = ttk.Frame(content)
        footer.pack(side="bottom", fill="x", pady=(14, 0))
        notebook.pack_forget()
        notebook.pack(fill="both", expand=True)
        ttk.Label(footer, textvariable=self.status, style="Sub.TLabel").pack(side="left")
        ttk.Button(footer, text="Refresh", command=self.refresh).pack(side="right")

    def table(self, parent, columns):
        frame = ttk.Frame(parent)
        frame.pack(fill="both", expand=True, pady=12)
        tree = ttk.Treeview(frame, height=6, columns=[key for key, _, _ in columns], show="headings",
                            selectmode="browse")
        for key, title, width in columns:
            tree.heading(key, text=title)
            tree.column(key, width=width, minwidth=60)
        scroll = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        tree.tag_configure("overspent", foreground="#b33e38")
        return tree

    def build_overview(self):
        toolbar = ttk.Frame(self.overview)
        toolbar.pack(fill="x")
        ttk.Label(toolbar, text="Month").pack(side="left", padx=(0, 8))
        ttk.Entry(toolbar, textvariable=self.month, width=10).pack(side="left")
        ttk.Button(toolbar, text="Show month", command=self.refresh_overview).pack(side="left", padx=8)
        ttk.Button(toolbar, text="Set budget", command=self.budget_dialog).pack(side="right")
        self.metric_values = {}
        metrics = ttk.Frame(self.overview)
        metrics.pack(fill="x", pady=24)
        for key, label in (("income_pence", "Income"), ("expenses_pence", "Expenses"),
                           ("net_pence", "Net cash flow")):
            card = ttk.Frame(metrics, padding=14)
            card.pack(side="left", fill="x", expand=True)
            ttk.Label(card, text=label, style="Sub.TLabel").pack(anchor="w")
            value = tk.StringVar()
            self.metric_values[key] = value
            ttk.Label(card, textvariable=value, style="Value.TLabel").pack(anchor="w", pady=6)
        self.overall = tk.StringVar()
        ttk.Label(self.overview, textvariable=self.overall, font=("Segoe UI", 12, "bold")).pack(anchor="w")
        actions = ttk.Frame(self.overview)
        actions.pack(side="bottom", fill="x")
        ttk.Button(actions, text="Remove selected category budget",
                   command=self.remove_category_budget).pack(side="left")
        ttk.Button(actions, text="Remove overall budget",
                   command=self.remove_overall_budget).pack(side="right")
        self.budget_tree = self.table(self.overview, [
            ("name", "Expense category", 220), ("spent", "Spent", 130),
            ("limit", "Budget", 130), ("remaining", "Status", 260),
        ])

    def build_transactions(self):
        filters = ttk.Frame(self.transactions)
        filters.pack(fill="x")
        ttk.Label(filters, text="Month (blank for all)").pack(side="left")
        ttk.Entry(filters, textvariable=self.filter_month, width=10).pack(side="left", padx=8)
        ttk.Combobox(filters, textvariable=self.filter_type, state="readonly", width=12,
                     values=("All types", "expense", "income")).pack(side="left", padx=4)
        self.category_filter_box = ttk.Combobox(
            filters, textvariable=self.filter_category, state="readonly", width=24)
        self.category_filter_box.pack(side="left", padx=4)
        ttk.Button(filters, text="Apply", command=self.refresh_transactions).pack(side="left", padx=4)
        ttk.Button(filters, text="Reset", command=self.reset_filters).pack(side="left")
        self.transaction_tree = self.table(self.transactions, [
            ("date", "Date", 110), ("type", "Type", 90), ("category", "Category", 180),
            ("amount", "Amount", 110), ("note", "Note", 350),
        ])
        self.transaction_tree.bind("<Double-1>", lambda event: self.edit_selected())
        actions = ttk.Frame(self.transactions)
        actions.pack(side="bottom", fill="x", before=self.transaction_tree.master)
        ttk.Button(actions, text="Edit selected", command=self.edit_selected).pack(side="left")
        ttk.Button(actions, text="Delete selected", command=self.delete_selected).pack(side="left", padx=8)
        ttk.Button(actions, text="Export CSV", command=self.export_dialog).pack(side="right")

    def build_categories(self):
        self.category_tree = self.table(self.categories, [
            ("name", "Category", 400), ("type", "Transaction type", 220),
        ])
        actions = ttk.Frame(self.categories)
        actions.pack(side="bottom", fill="x", before=self.category_tree.master)
        ttk.Button(actions, text="Add category", command=self.category_dialog).pack(side="left")
        ttk.Button(actions, text="Rename selected", command=self.rename_selected).pack(side="left", padx=8)
        ttk.Button(actions, text="Delete selected", command=self.delete_category).pack(side="left")

    def all_categories(self):
        return [dict(row, transaction_type=kind)
                for kind in ("expense", "income")
                for row in self.call(services.list_categories, kind)]

    def refresh(self):
        self.category_rows = self.all_categories()
        self.category_choices = {
            f"{row['name']} ({row['transaction_type']})": row["id"]
            for row in self.category_rows
        }
        choices = ["All categories", *self.category_choices]
        self.category_filter_box.configure(values=choices)
        if self.filter_category.get() not in choices:
            self.filter_category.set("All categories")
        self.category_tree.delete(*self.category_tree.get_children())
        for row in self.category_rows:
            self.category_tree.insert("", "end", iid=str(row["id"]),
                                      values=(row["name"], row["transaction_type"]))
        self.refresh_overview()
        self.refresh_transactions()

    @staticmethod
    def remaining_text(remaining):
        if remaining is None:
            return "No budget"
        if remaining < 0:
            return f"Overspent by {format_money(-remaining)}"
        return f"{format_money(remaining)} remaining"

    def refresh_overview(self):
        report = self.call(services.monthly_report, self.month.get())
        for key, variable in self.metric_values.items():
            variable.set(format_money(report[key]))
        limit = report["budget_pence"]
        self.overall.set(
            "Overall budget · " + ("Not set" if limit is None else format_money(limit))
            + " · " + self.remaining_text(report["remaining_pence"])
        )
        self.budget_tree.delete(*self.budget_tree.get_children())
        for row in report["categories"]:
            self.budget_tree.insert("", "end", iid=str(row["category_id"]), values=(
                row["category_name"], format_money(row["spent_pence"]),
                "Not set" if row["budget_pence"] is None else format_money(row["budget_pence"]),
                self.remaining_text(row["remaining_pence"]),
            ), tags=("overspent",) if (row["remaining_pence"] or 0) < 0 else ())

    def refresh_transactions(self):
        rows = self.call(
            services.list_transactions, month=self.filter_month.get().strip() or None,
            transaction_type=None if self.filter_type.get() == "All types" else self.filter_type.get(),
            category_id=self.category_choices.get(self.filter_category.get()),
        )
        self.transaction_tree.delete(*self.transaction_tree.get_children())
        for row in rows:
            self.transaction_tree.insert("", "end", iid=str(row["id"]), values=(
                row["transaction_date"], row["transaction_type"], row["category_name"],
                format_money(row["amount_pence"]), row["note"] or "",
            ))
        self.status.set(f"{len(rows)} transactions shown" if rows else "No transactions match these filters")

    def reset_filters(self):
        self.filter_month.set("")
        self.filter_type.set("All types")
        self.filter_category.set("All categories")
        self.refresh_transactions()

    def selected_id(self, tree):
        selection = tree.selection()
        if not selection:
            raise ValueError("Select a row first.")
        return int(selection[0])

    def dialog(self, title):
        window = tk.Toplevel(self.root)
        window.title(title)
        window.configure(bg=BACKGROUND)
        window.resizable(False, False)
        window.transient(self.root)
        window.grab_set()
        frame = ttk.Frame(window, padding=24)
        frame.pack(fill="both", expand=True)
        window.bind("<Escape>", lambda event: window.destroy())
        window.after_idle(lambda: self.center_dialog(window))
        return window, frame

    def center_dialog(self, window):
        """Keep forms inside the display and centered over the main window."""
        if not window.winfo_exists():
            return
        window.update_idletasks()
        width = window.winfo_reqwidth()
        height = window.winfo_reqheight()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - width) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - height) // 2
        x = max(0, min(x, window.winfo_screenwidth() - width))
        y = max(30, min(y, window.winfo_screenheight() - height - 60))
        window.geometry(f"+{x}+{y}")

    @staticmethod
    def field(frame, label, value="", choices=None):
        ttk.Label(frame, text=label).pack(anchor="w", pady=(10, 4))
        variable = tk.StringVar(value=value)
        if choices is None:
            widget = ttk.Entry(frame, textvariable=variable, width=44)
        else:
            widget = ttk.Combobox(frame, textvariable=variable, values=choices,
                                  state="readonly", width=42)
        widget.pack(fill="x")
        return variable, widget

    def finish(self, window, text):
        window.destroy()
        self.refresh()
        self.status.set(text)

    def transaction_dialog(self, transaction_id=None):
        current = self.call(services.get_transaction, transaction_id) if transaction_id else None
        window, frame = self.dialog("Edit transaction" if current else "Add transaction")
        kind, kind_widget = self.field(
            frame, "Type", current["transaction_type"] if current else "expense",
            ("expense", "income"))
        amount, _ = self.field(frame, "Amount in GBP", amount_text(current["amount_pence"]) if current else "")
        day, _ = self.field(frame, "Date · YYYY-MM-DD", current["transaction_date"] if current else date.today().isoformat())
        category, category_widget = self.field(frame, "Category", choices=[])
        note, _ = self.field(frame, "Note · leave empty to clear", (current["note"] or "") if current else "")

        def update_categories(event=None):
            names = [row["name"] for row in self.category_rows if row["transaction_type"] == kind.get()]
            category_widget.configure(values=names)
            if category.get() not in names:
                category.set(names[0] if names else "")

        update_categories()
        if current:
            category.set(current["category_name"])
        kind_widget.bind("<<ComboboxSelected>>", update_categories)

        def save():
            category_id = self.category_choices.get(f"{category.get()} ({kind.get()})")
            if category_id is None:
                raise ValueError("Add a category for this transaction type first.")
            parsed_amount = parse_amount(amount.get())
            parsed_day = parse_date(day.get())
            preview = (
                f"{kind.get().capitalize()} · {category.get()}\n"
                f"{format_money(parsed_amount)} · {parsed_day}\n\n{note.get().strip()}"
            )
            if not messagebox.askyesno("Save transaction?", preview, parent=window):
                return
            if current:
                self.call(services.edit_transaction, transaction_id, amount.get(), day.get(), category_id, note.get())
            else:
                self.call(services.add_transaction, amount.get(), day.get(), category_id, kind.get(), note.get())
            self.finish(window, "Transaction saved")

        ttk.Button(frame, text="Review & save", style="Accent.TButton", command=save).pack(fill="x", pady=(22, 0))

    def edit_selected(self):
        self.transaction_dialog(self.selected_id(self.transaction_tree))

    def delete_selected(self):
        transaction_id = self.selected_id(self.transaction_tree)
        row = self.call(services.get_transaction, transaction_id)
        if messagebox.askyesno("Delete transaction?",
                              f"{row['transaction_date']} · {row['category_name']}\n"
                              f"{format_money(row['amount_pence'])}\n\nPermanently delete this transaction?",
                              parent=self.root):
            self.call(services.delete_transaction, transaction_id)
            self.refresh()
            self.status.set("Transaction deleted")

    def category_dialog(self, category_id=None):
        current = next((row for row in self.category_rows if row["id"] == category_id), None)
        window, frame = self.dialog("Rename category" if current else "Add category")
        name, _ = self.field(frame, "Category name", current["name"] if current else "")
        kind, _ = self.field(frame, "Type", current["transaction_type"] if current else "expense",
                             (current["transaction_type"],) if current else ("expense", "income"))

        def save():
            if current:
                self.call(services.rename_category, category_id, name.get())
            else:
                self.call(services.add_category, name.get(), kind.get())
            self.finish(window, "Category saved")

        ttk.Button(frame, text="Save category", style="Accent.TButton", command=save).pack(fill="x", pady=(22, 0))

    def rename_selected(self):
        self.category_dialog(self.selected_id(self.category_tree))

    def delete_category(self):
        category_id = self.selected_id(self.category_tree)
        name = self.category_tree.item(str(category_id), "values")[0]
        if messagebox.askyesno("Delete category?", f"Delete {name}?", parent=self.root):
            self.call(services.delete_category, category_id)
            self.refresh()
            self.status.set("Category deleted")

    def budget_dialog(self):
        window, frame = self.dialog("Set monthly budget")
        month, _ = self.field(frame, "Month · YYYY-MM", self.month.get())
        options = {"Overall": None}
        options.update({f"Category · {row['name']}": row["id"] for row in self.category_rows
                        if row["transaction_type"] == "expense"})
        scope, _ = self.field(frame, "Budget for", "Overall", list(options))
        amount, _ = self.field(frame, "Limit in GBP · zero is allowed")

        def save():
            self.call(services.set_budget, month.get(), amount.get(), options[scope.get()])
            self.month.set(month.get().strip())
            self.finish(window, "Budget saved")

        ttk.Button(frame, text="Save budget", style="Accent.TButton", command=save).pack(fill="x", pady=(22, 0))

    def remove_category_budget(self):
        category_id = self.selected_id(self.budget_tree)
        if messagebox.askyesno("Remove budget?", "Remove this category budget for the selected month?", parent=self.root):
            self.call(services.remove_budget, self.month.get(), category_id)
            self.refresh_overview()

    def remove_overall_budget(self):
        if messagebox.askyesno("Remove budget?", "Remove the overall budget for the selected month?", parent=self.root):
            self.call(services.remove_budget, self.month.get())
            self.refresh_overview()

    def export_dialog(self):
        window, frame = self.dialog("Export transactions")
        month, _ = self.field(frame, "Month · YYYY-MM, or blank for all", self.filter_month.get())
        ttk.Label(frame, text="Export includes all categories and transaction types.",
                  style="Sub.TLabel").pack(pady=12)

        def save():
            destination = filedialog.asksaveasfilename(
                parent=window, title="Export CSV", defaultextension=".csv",
                filetypes=[("CSV files", "*.csv")], confirmoverwrite=False)
            if not destination:
                return
            overwrite = Path(destination).exists()
            if overwrite and not messagebox.askyesno("Overwrite export?", destination, parent=window):
                return
            count = self.call(services.export_csv, destination, month.get().strip() or None, overwrite=overwrite)
            self.finish(window, f"Exported {count} transactions to {destination}")

        ttk.Button(frame, text="Choose file & export", style="Accent.TButton", command=save).pack(fill="x", pady=(12, 0))


def main(database_path=DEFAULT_DATABASE_PATH):
    root = tk.Tk()
    root.withdraw()
    try:
        initialise_database(database_path)
        TrackerApp(root, database_path)
    except (sqlite3.Error, OSError) as error:
        messagebox.showerror("Unable to open tracker", str(error), parent=root)
        root.destroy()
        return
    root.deiconify()
    root.mainloop()


if __name__ == "__main__":
    main()
