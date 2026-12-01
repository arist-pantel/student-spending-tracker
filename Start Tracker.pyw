"""Double-click to open the desktop tracker without a terminal window."""

from pathlib import Path
import sys

project = Path(__file__).resolve().parent
sys.path.insert(0, str(project / "src"))

if __name__ == "__main__":
    from spending_tracker.gui import main

    main()
