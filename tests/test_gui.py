import pytest

tk = pytest.importorskip("tkinter", reason="Desktop tests require Tkinter")
from tkinter import ttk

from spending_tracker import services
from spending_tracker.database import initialise_database
from spending_tracker.gui import TrackerApp


@pytest.fixture(scope="module")
def desktop_root():
    try:
        root = tk.Tk()
    except tk.TclError as error:
        pytest.skip(f"Desktop tests require a graphical session: {error}")
    root.withdraw()
    yield root
    root.destroy()


@pytest.fixture
def desktop(tmp_path, monkeypatch, desktop_root):
    path = tmp_path / "desktop.db"
    initialise_database(path)
    root = desktop_root
    errors = []
    monkeypatch.setattr("spending_tracker.gui.messagebox.showerror",
                        lambda title, message, **kwargs: errors.append(message))
    monkeypatch.setattr("spending_tracker.gui.messagebox.askyesno", lambda *args, **kwargs: True)
    app = TrackerApp(root, path)
    yield app, path, errors
    for child in root.winfo_children():
        child.destroy()


def dialog_fields(app):
    window = next(child for child in app.root.winfo_children() if isinstance(child, tk.Toplevel))
    frame = window.winfo_children()[0]
    fields = [child for child in frame.winfo_children()
              if isinstance(child, (ttk.Entry, ttk.Combobox))]
    button = next(child for child in frame.winfo_children() if isinstance(child, ttk.Button))
    return window, fields, button


def set_field(widget, value):
    if isinstance(widget, ttk.Combobox):
        widget.set(value)
    else:
        widget.delete(0, "end")
        widget.insert(0, value)


def test_desktop_transaction_edit_delete_and_filter(desktop):
    app, path, errors = desktop
    app.transaction_dialog()
    window, fields, save = dialog_fields(app)
    set_field(fields[1], "12.50")
    set_field(fields[2], "2026-11-12")
    set_field(fields[4], "Desktop test")
    save.invoke()
    assert not window.winfo_exists()
    transaction, = services.list_transactions(path)
    assert transaction["amount_pence"] == 1250
    app.filter_month.set("2026-12")
    app.refresh_transactions()
    assert not app.transaction_tree.get_children()
    app.reset_filters()
    app.transaction_tree.selection_set(str(transaction["id"]))
    app.edit_selected()
    _, fields, save = dialog_fields(app)
    set_field(fields[1], "25")
    set_field(fields[4], "")
    save.invoke()
    edited = services.get_transaction(transaction["id"], path)
    assert edited["amount_pence"] == 2500 and edited["note"] is None
    app.transaction_tree.selection_set(str(transaction["id"]))
    app.delete_selected()
    assert not services.list_transactions(path)
    assert not errors


def test_desktop_categories_budgets_and_export(desktop, tmp_path, monkeypatch):
    app, path, errors = desktop
    app.category_dialog()
    _, fields, save = dialog_fields(app)
    set_field(fields[0], "Overall")
    save.invoke()
    category = next(row for row in services.list_categories("expense", path)
                    if row["name"] == "Overall")
    app.month.set("2026-11")
    app.budget_dialog()
    _, fields, save = dialog_fields(app)
    set_field(fields[1], "Category · Overall")
    set_field(fields[2], "0")
    save.invoke()
    report = services.monthly_report("2026-11", path)
    assert report["budget_pence"] is None
    assert report["categories"][0]["budget_pence"] == 0
    app.budget_tree.selection_set(str(category["id"]))
    app.remove_category_budget()
    app.category_tree.selection_set(str(category["id"]))
    app.rename_selected()
    _, fields, save = dialog_fields(app)
    set_field(fields[0], "Books")
    save.invoke()
    app.category_tree.selection_set(str(category["id"]))
    app.delete_category()
    destination = tmp_path / "desktop.csv"
    monkeypatch.setattr("spending_tracker.gui.filedialog.asksaveasfilename",
                        lambda **kwargs: str(destination))
    app.export_dialog()
    _, _, save = dialog_fields(app)
    save.invoke()
    assert destination.read_text(encoding="utf-8").startswith("id,transaction_date,")
    assert not errors


def test_invalid_transaction_stays_open_and_can_cancel(desktop, monkeypatch):
    app, path, errors = desktop
    app.transaction_dialog()
    window, fields, save = dialog_fields(app)
    set_field(fields[1], "0")
    save.invoke()
    assert errors and window.winfo_exists()
    assert services.list_transactions(path) == []
    errors.clear()
    set_field(fields[1], "10")
    monkeypatch.setattr("spending_tracker.gui.messagebox.askyesno", lambda *args, **kwargs: False)
    save.invoke()
    assert services.list_transactions(path) == []
    assert window.winfo_exists()
