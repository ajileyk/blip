"""Application entry point for BLIP."""

import argparse

from blip.core.paths import get_data_root
from blip.database.db_manager import DatabaseManager
from blip.gui.web_window import launch_web_window


def main(argv: list[str] | None = None) -> None:
    """Initialize storage and launch the desktop application."""
    parser = argparse.ArgumentParser(description="BLIP local network monitor")
    parser.add_argument(
        "--tk",
        action="store_true",
        help="Launch the legacy Tkinter interface.",
    )
    arguments = parser.parse_args(argv)

    # Keep SQLite history beside the executable in packaged builds or main.py in source checkouts.
    database = DatabaseManager(get_data_root() / "blip_history.db")
    database.initialize()
    # Keep --tk intact so machines without Edge WebView2 still have a desktop fallback.
    if arguments.tk:
        from blip.gui.app_window import BlipApp

        app = BlipApp(database)
        app.mainloop()
    else:
        launch_web_window(database)


if __name__ == "__main__":
    main()
