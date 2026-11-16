import sqlite3

from blip.database.db_manager import DatabaseManager


def test_initialize_creates_tables(tmp_path) -> None:
    database = DatabaseManager(tmp_path / "history.db")
    database.initialize()
    with sqlite3.connect(tmp_path / "history.db") as connection:
        tables = {row[0] for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        )}
    assert {"scans", "devices"} <= tables
