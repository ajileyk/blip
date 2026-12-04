"""pywebview window creation and shutdown wiring."""

import logging
from pathlib import Path
from typing import Any

from blip.core.paths import get_resource_root
from blip.database.db_manager import DatabaseManager
from blip.gui.web_api import BlipWebApi
from blip.reporting.report_generator import default_report_filename

logger = logging.getLogger(__name__)

_window: Any = None
_closing = False


def emit_js(script: str) -> bool:
    """Deliver JavaScript only while the native window is active."""
    window = _window
    if _closing or window is None:
        return False
    try:
        window.evaluate_js(script)
    except Exception:
        logger.exception("Could not deliver an update to the BLIP web interface.")
        return False
    return True


def save_file_dialog(extension: str) -> dict[str, object]:
    """Open the native save dialog without exposing its window to the API."""
    window = _window
    if _closing or window is None:
        return {
            "status": "error",
            "path": None,
            "message": "The native save dialog is not available.",
        }
    try:
        import webview

        dialog_types = webview.FileDialog
        dialog_type = getattr(dialog_types, "SAVE", None)
        if dialog_type is None:
            dialog_type = getattr(dialog_types, "SAVE_DIALOG", None)
        if dialog_type is None:
            raise RuntimeError("This pywebview version does not support save dialogs.")
        choices = window.create_file_dialog(
            dialog_type,
            save_filename=default_report_filename(extension),
            file_types=[f"{extension.upper()} files (*.{extension})"],
        )
        if not choices:
            return {"status": "cancelled", "path": None}
        destination = choices[0] if isinstance(choices, (tuple, list)) else choices
        output_path = Path(destination)
        if output_path.suffix.casefold() != f".{extension}":
            output_path = output_path.with_suffix(f".{extension}")
        return {"status": "selected", "path": str(output_path)}
    except Exception as exc:
        logger.exception("Could not open the native save dialog.")
        return {"status": "error", "path": None, "message": str(exc)}


def launch_web_window(database: DatabaseManager | None = None) -> None:
    """Launch the offline web interface using pywebview."""
    global _window, _closing

    import webview

    web_root = get_resource_root() / "blip" / "gui" / "web"
    if not web_root.is_dir():
        web_root = Path(__file__).resolve().parent / "web"
    index_path = web_root / "index.html"
    if not index_path.is_file():
        raise FileNotFoundError(f"BLIP web interface was not found: {index_path}")

    _closing = False
    api = BlipWebApi(database)
    _window = webview.create_window(
        "BLIP Network Monitor",
        url=str(index_path),
        js_api=api,
        width=1280,
        height=800,
        min_size=(1100, 700),
    )

    def on_closing(*_args: object) -> None:
        global _window, _closing
        _closing = True
        try:
            api.shutdown()
        finally:
            _window = None

    _window.events.closing += on_closing
    webview.start()