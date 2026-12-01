import os
from pathlib import Path
import runpy
import subprocess
import sys
from types import ModuleType

import pytest

from spending_tracker import database


@pytest.mark.parametrize("platform", ["win32", "darwin", "linux"])
def test_default_path_uses_user_data_directory(tmp_path, monkeypatch, platform):
    monkeypatch.delenv("SPENDING_TRACKER_DATABASE", raising=False)
    monkeypatch.setattr(database.sys, "platform", platform)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path / "home"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))
    base = {
        "win32": tmp_path / "local",
        "darwin": tmp_path / "home" / "Library" / "Application Support",
        "linux": tmp_path / "xdg",
    }[platform]
    assert database.get_default_database_path() == base / "StudentSpendingTracker" / "spending_tracker.db"


def test_explicit_database_override(tmp_path, monkeypatch):
    path = tmp_path / "custom data" / "tracker.db"
    monkeypatch.setenv("SPENDING_TRACKER_DATABASE", str(path))
    assert database.get_default_database_path() == path


def test_different_launch_folders_share_default_database(tmp_path):
    project = Path(__file__).resolve().parents[1]
    env = dict(os.environ, PYTHONPATH=str(project / "src"), PYTHONIOENCODING="utf-8")
    env.pop("SPENDING_TRACKER_DATABASE", None)
    env.update(
        LOCALAPPDATA=str(tmp_path / "local"),
        XDG_DATA_HOME=str(tmp_path / "xdg"),
        HOME=str(tmp_path / "home"),
        USERPROFILE=str(tmp_path / "home"),
    )
    first = tmp_path / "first folder"
    second = tmp_path / "second folder"
    first.mkdir()
    second.mkdir()

    def run(arguments, cwd, answers=None):
        return subprocess.run(
            [sys.executable, *arguments], cwd=cwd, env=env, input=answers,
            capture_output=True, text=True, encoding="utf-8", check=True, timeout=20,
        ).stdout

    run(["-m", "spending_tracker"], first, "0\n")
    code = (
        "from spending_tracker import services; "
        "category = services.list_categories('expense')[0]; "
        "services.add_expense('12.50', '2026-11-01', category['id'])"
    )
    run(["-c", code], first)
    listing = run(["-m", "spending_tracker"], second, "2\n\n\n\n0\n")
    assert "£12.50" in listing
    assert not (first / "data").exists()
    assert not (second / "data").exists()


def test_double_click_launcher_uses_shared_default(monkeypatch):
    calls = []
    fake_gui = ModuleType("spending_tracker.gui")
    fake_gui.main = lambda *args, **kwargs: calls.append((args, kwargs))
    monkeypatch.setitem(sys.modules, "spending_tracker.gui", fake_gui)
    monkeypatch.setattr(sys, "path", sys.path.copy())
    launcher = Path(__file__).resolve().parents[1] / "Start Tracker.pyw"
    runpy.run_path(str(launcher), run_name="__main__")
    assert calls == [((), {})]
