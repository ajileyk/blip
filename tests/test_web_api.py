import json
import sys
import threading
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from blip.database.db_manager import DatabaseManager
import blip.gui.web_api as web_api_module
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
    ("devices", "expected"),
    [
        pytest.param(
            [],
            {
                "speed": 100,
                "stability": 100,
                "packet_loss": 100,
                "device_health": 100,
                "security": 100,
            },
            id="empty",
        ),
        pytest.param(
            [{
                "avg_latency_ms": 20,
                "max_latency_ms": 30,
                "packet_loss_pct": 0,
                "status": "Healthy",
                "open_ports": [],
            }],
            {
                "speed": 84,
                "stability": 80,
                "packet_loss": 100,
                "device_health": 100,
                "security": 100,
            },
            id="healthy",
        ),
        pytest.param(
            [{
                "avg_latency_ms": 150,
                "max_latency_ms": 260,
                "packet_loss_pct": 25,
                "status": "Slow",
                "open_ports": [23],
            }],
            {
                "speed": 20,
                "stability": 0,
                "packet_loss": 75,
                "device_health": 100,
                "security": 75,
            },
            id="slow",
        ),
        pytest.param(
            [{
                "status": "Unreachable",
                "packet_loss_pct": 100,
                "open_ports": [],
            }],
            {
                "speed": 0,
                "stability": 0,
                "packet_loss": 0,
                "device_health": 0,
                "security": 100,
            },
            id="unreachable",
        ),
    ],
)
def test_radar_axes_cover_network_states_and_stay_bounded(
    devices: list[dict[str, object]],
    expected: dict[str, int],
) -> None:
    axes = compute_radar_axes(devices)

    assert axes == expected
    assert set(axes) == {
        "speed",
        "stability",
        "packet_loss",
        "device_health",
        "security",
    }
    assert all(0 <= score <= 100 for score in axes.values())


@pytest.mark.parametrize(
    ("device", "expected"),
    [
        ({"device_role": "Default Gateway"}, "router"),
        ({"hostname": "office-laptop"}, "laptop"),
        ({"vendor": "Example Android"}, "phone"),
        ({"hostname": "living-room-television"}, "tv"),
        ({"vendor": "Example Thermostat"}, "iot"),
        ({"hostname": "host-123", "vendor": "Example"}, "unknown"),
    ],
)
def test_device_type_inference_uses_role_vendor_and_hostname(
    device: dict[str, str],
    expected: str,
) -> None:
    assert infer_device_type(device) == expected


def test_insights_include_plain_english_positive_warning_and_critical_rows() -> None:
    positive = build_insights([{
        "avg_latency_ms": 20,
        "max_latency_ms": 30,
        "packet_loss_pct": 0,
        "status": "Healthy",
        "open_ports": [],
    }])
    warning = build_insights([{
        "avg_latency_ms": 120,
        "max_latency_ms": 180,
        "packet_loss_pct": 10,
        "status": "Slow",
        "open_ports": [],
    }])
    critical = build_insights([{
        "status": "Unreachable",
        "packet_loss_pct": 100,
        "open_ports": [23],
    }])

    assert any("responding quickly" in item.lower() for item in positive)
    assert any("elevated" in item.lower() for item in warning)
    assert any("packet loss was detected" in item.lower() for item in warning)
    assert any("did not respond" in item.lower() for item in critical)
    assert any("high-risk open port" in item.lower() for item in critical)


def test_initial_state_and_rename_result_are_json_safe_and_persisted(tmp_path) -> None:
    database = DatabaseManager(tmp_path / "history.db")
    api = BlipWebApi(database)
    mac = "aa:bb:cc:dd:ee:ff"
    try:
        state = api.get_initial_state()
        json.dumps(state)

        result = api.rename_device(mac, "Office laptop")

        assert result == {
            "status": "saved",
            "nicknames": {mac: "Office laptop"},
        }
        json.dumps(result)
        assert database.get_nicknames() == {mac: "Office laptop"}
    finally:
        api.shutdown()


def test_scan_can_be_cancelled_without_native_window_or_subprocess(
    monkeypatch,
    tmp_path,
) -> None:
    entered_discovery = threading.Event()
    release_discovery = threading.Event()
    native_window = Mock()
    subprocess_run = Mock()

    def discover(subnet, *, progress_cb, cancel_event):
        entered_discovery.set()
        assert cancel_event.wait(timeout=2)
        release_discovery.wait(timeout=2)
        return []

    monkeypatch.setitem(
        sys.modules,
        "webview",
        SimpleNamespace(create_window=native_window),
    )
    monkeypatch.setattr(web_api_module.subprocess, "run", subprocess_run)
    monkeypatch.setattr(
        web_api_module,
        "get_local_network_info",
        lambda: SimpleNamespace(
            ip_address="192.168.1.10",
            subnet="192.168.1.0/24",
        ),
    )
    monkeypatch.setattr(web_api_module, "discover_devices", discover)
    api = BlipWebApi(DatabaseManager(tmp_path / "history.db"))
    worker = None
    try:
        assert api.start_scan() == {"status": "started"}
        assert entered_discovery.wait(timeout=2)
        controller = web_api_module._controller_for(api)
        assert controller is not None
        worker = controller._scan_thread
        assert api.cancel_scan() == {"status": "cancelling"}
        assert api.cancel_scan() == {"status": "not_running"}
    finally:
        release_discovery.set()
        api.shutdown()

    assert worker is not None and not worker.is_alive()
    native_window.assert_not_called()
    subprocess_run.assert_not_called()
    assert api.get_initial_state() == {"status": "closed"}


@pytest.mark.parametrize(
    "ping_result",
    [
        {"avg_latency_ms": 12, "max_latency_ms": 18, "packet_loss_pct": 0},
        SimpleNamespace(avg_latency_ms=12, max_latency_ms=18, packet_loss_pct=0),
    ],
    ids=["mapping", "attribute-object"],
)
def test_live_watch_parses_metrics_and_stops_cleanly_without_native_window_or_live_socket(
    monkeypatch,
    tmp_path,
    ping_result,
) -> None:
    ping_started = threading.Event()
    release_ping = threading.Event()
    tick_emitted = threading.Event()
    ticks = []
    ping_calls = []
    native_window = Mock()
    subprocess_run = Mock()

    def ping_metrics(address, *, count):
        ping_calls.append((address, count))
        ping_started.set()
        assert release_ping.wait(timeout=2)
        return ping_result

    def capture_tick(controller, event_name, payload):
        if event_name == "blip:live-watch-tick":
            ticks.append(payload)
            tick_emitted.set()

    monkeypatch.setitem(
        sys.modules,
        "webview",
        SimpleNamespace(create_window=native_window),
    )
    monkeypatch.setattr(web_api_module.subprocess, "run", subprocess_run)
    monkeypatch.setattr(web_api_module, "ping_metrics", ping_metrics)
    monkeypatch.setattr(web_api_module._ApiController, "_emit", capture_tick)
    api = BlipWebApi(DatabaseManager(tmp_path / "history.db"))
    worker = None
    try:
        assert api.start_live_watch("192.168.1.25") == {
            "status": "started",
            "target": "192.168.1.25",
        }
        assert ping_started.wait(timeout=2)
        controller = web_api_module._controller_for(api)
        assert controller is not None
        worker = controller._live_watch_thread
        release_ping.set()
        assert tick_emitted.wait(timeout=2)
        assert api.stop_live_watch() == {"status": "stopped"}
        assert api.stop_live_watch() == {"status": "not_running"}
    finally:
        release_ping.set()
        api.shutdown()

    assert worker is not None and not worker.is_alive()
    native_window.assert_not_called()
    subprocess_run.assert_not_called()
    assert ping_calls == [("192.168.1.25", 1)]
    assert ticks[0]["sample"] == 12
    assert ticks[0]["samples"] == [12]
    assert ticks[0]["average_latency_ms"] == 12
    assert ticks[0]["max_latency_ms"] == 18
    assert ticks[0]["packet_loss_pct"] == 0
    assert api.get_initial_state() == {"status": "closed"}


def test_live_watch_strips_display_label_from_private_target() -> None:
    assert web_api_module._ApiController._private_target(
        "Main Router 192.168.1.1"
    ) == "192.168.1.1"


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
