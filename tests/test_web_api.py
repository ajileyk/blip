import json
import sys
from types import SimpleNamespace

import pytest

from blip.database.db_manager import DatabaseManager
import blip.gui.web_window as web_window
from blip.gui.web_api import (
    BlipWebApi,
    build_insights,
    compute_radar_axes,
    infer_device_type,
)


def test_initial_state_includes_latest_scan_trend_and_shared_copy(tmp_path) -> None:
    database = DatabaseManager(tmp_path / "history.db")
    database.save_scan(
        "192.168.1.0/24",
        [{
            "ip_address": "192.168.1.2",
            "hostname": "living-room-tv",
            "mac_address": "aa:bb:cc:dd:ee:ff",
            "avg_latency_ms": 20,
            "max_latency_ms": 30,
            "packet_loss_pct": 0,
            "status": "Healthy",
            "open_ports": [],
        }],
        scan_id="first",
        health_score=90,
    )
    database.set_device_nickname("aa:bb:cc:dd:ee:ff", "Living Room")

    api = BlipWebApi(database)
    state = api.get_initial_state()
    api.shutdown()

    assert state["latest_scan"]["devices"][0]["nickname"] == "Living Room"
    assert state["latest_scan"]["devices"][0]["device_type"] == "tv"
    assert state["trend_points"] == [
        {"scan_id": "first", "timestamp": state["latest_scan"]["timestamp"], "score": 90}
    ]
    assert state["copy"]["buttons"]["scan_network"] == "Scan network"
    assert state["glossary"]
    json.dumps(state)


def test_radar_insights_and_device_type_helpers() -> None:
    devices = [{
        "avg_latency_ms": 20,
        "max_latency_ms": 30,
        "packet_loss_pct": 0,
        "status": "Healthy",
        "open_ports": [23],
        "hostname": "living-room-tv",
        "is_new": True,
    }]

    assert compute_radar_axes(devices) == {
        "speed": 84,
        "stability": 80,
        "packet_loss": 100,
        "device_health": 100,
        "security": 75,
    }
    assert infer_device_type(devices[0]) == "tv"
    assert any("new device" in item.lower() for item in build_insights(devices))
    assert any("high-risk open port" in item.lower() for item in build_insights(devices))
    assert infer_device_type({"hostname": "office-laptop"}) == "laptop"


@pytest.mark.parametrize(
    ("enum_name", "dialog_value"),
    [("SAVE", "save"), ("SAVE_DIALOG", "save-dialog")],
)
def test_save_dialog_supports_pywebview_enum_variants(
    monkeypatch,
    enum_name: str,
    dialog_value: str,
) -> None:
    enum = SimpleNamespace(**{enum_name: dialog_value})
    monkeypatch.setitem(sys.modules, "webview", SimpleNamespace(FileDialog=enum))

    class FakeWindow:
        def create_file_dialog(self, selected_type, **kwargs):
            assert selected_type == dialog_value
            assert kwargs["save_filename"] == "blip_report.pdf"
            return ["report"]

    monkeypatch.setattr(web_window, "_window", FakeWindow())
    monkeypatch.setattr(web_window, "_closing", False)

    assert web_window.save_file_dialog("pdf") == {
        "status": "selected",
        "path": "report.pdf",
    }


def test_api_instance_contains_no_controller_or_window_objects(tmp_path) -> None:
    api = BlipWebApi(DatabaseManager(tmp_path / "history.db"))

    assert api._controller_id == id(api)
    assert not hasattr(api, "window")
    assert not hasattr(api, "database")
    assert not hasattr(api, "__dict__")

    api.shutdown()


def test_live_watch_rejects_non_private_targets() -> None:
    api = BlipWebApi()
    result = api.start_live_watch("8.8.8.8")

    assert result["status"] == "error"
    assert "private IPv4" in result["message"]
    api.shutdown()


def test_window_closing_shuts_down_api_before_disposing_window(
    monkeypatch,
) -> None:
    class FakeEvent:
        callback = None

        def __iadd__(self, callback):
            self.callback = callback
            return self

    class FakeWindow:
        def __init__(self):
            self.events = SimpleNamespace(closing=FakeEvent())

    fake_window = FakeWindow()
    api = None

    def create_window(*_args, **kwargs):
        nonlocal api
        api = kwargs["js_api"]
        return fake_window

    def start():
        fake_window.events.closing.callback()

    monkeypatch.setitem(
        sys.modules,
        "webview",
        SimpleNamespace(create_window=create_window, start=start),
    )
    monkeypatch.setattr(web_window, "_window", None)
    monkeypatch.setattr(web_window, "_closing", False)

    web_window.launch_web_window()

    assert web_window._closing is True
    assert web_window._window is None
    assert api is not None
    assert api.get_initial_state() == {"status": "closed"}
