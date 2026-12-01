import csv
import os
from pathlib import Path
import subprocess
import sys

from spending_tracker import services
from spending_tracker.database import initialise_database


def test_complete_terminal_workflow_and_restart(tmp_path):
    database = tmp_path / "data" / "spending_tracker.db"
    initialise_database(database)
    expense = services.add_category("Demo expense", "expense", database)
    income = services.add_category("Demo income", "income", database)
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    env["SPENDING_TRACKER_DATABASE"] = str(database)
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1] / "src")

    def run(*answers):
        result = subprocess.run(
            [sys.executable, "-m", "spending_tracker"],
            input="\n".join(map(str, answers)) + "\n",
            text=True, encoding="utf-8", capture_output=True,
            cwd=tmp_path, env=env, check=True, timeout=20,
        )
        assert not result.stderr, result.stderr
        return result.stdout

    output = run(
        "1", expense, "850", "2026-11-02", "Shopping", "y",
        "3", income, "1200", "2026-11-01", "", "y",
        "7", "2026-11", "1", "1000", "y",
        "7", "2026-11", "2", expense, "800", "y",
        "8", "2026-11",
        "2", "2026-11", "expense", expense,
        "5", "1", "840", "", "", "/clear", "y",
        "6", "2", "",
        "9", "2026-11", "exports/demo.csv",
        "9", "", "exports/demo.csv", "",
        "6", "2", "y",
        "7", "2026-11", "4", expense, "y",
        "7", "2026-11", "3", "y",
        "0",
    )
    for message in (
        "Expense saved", "Income saved", "Budget saved", "Net cash flow: £350.00",
        "Remaining £150.00", "Overspent £50.00", "Transaction updated.",
        "Cancelled.", "Exported 2 transactions", "Transaction deleted.",
        "Budget removed.",
    ):
        assert message in output
    assert output.count("Exported 2 transactions") == 1
    assert "Invalid input:" not in output
    assert "Could not access" not in output
    with (tmp_path / "exports/demo.csv").open(encoding="utf-8", newline="") as source:
        rows = list(csv.DictReader(source))
    assert [row["amount_gbp"] for row in rows] == ["1200.00", "840.00"]
    assert rows[1]["note"] == ""
    output = run("2", "", "", "", "0")
    assert "£840.00" in output
    assert "£1,200.00" not in output
