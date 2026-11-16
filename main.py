"""Application entry point for BLIP."""

from blip.database.db_manager import DatabaseManager
from blip.gui.app_window import BlipApp


def main() -> None:
    """Initialize storage and launch the desktop application."""
    database = DatabaseManager()
    database.initialize()
    app = BlipApp()
    app.mainloop()


if __name__ == "__main__":
    main()
