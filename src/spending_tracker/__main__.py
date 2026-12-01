import argparse
import sqlite3

from spending_tracker.cli import run
from spending_tracker.database import initialise_database


def main():
    parser = argparse.ArgumentParser(description="Student Spending Tracker")
    parser.add_argument("--gui", action="store_true", help="Open the desktop application")
    arguments = parser.parse_args()
    if arguments.gui:
        from spending_tracker.gui import main as desktop_main
        desktop_main()
        return

    try:
        initialise_database()
    except (sqlite3.Error, OSError):
        print("Could not initialise the database.")
        return

    run()


if __name__ == "__main__":
    main()
