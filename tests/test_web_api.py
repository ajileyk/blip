from datetime import datetime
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
    RADAR_AXES,
    BlipWebApi,
    build_insights,
    compute_radar_axes,
    compute_radar_details,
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
        {
            "scan_id": "first",
            "timestamp": state["latest_scan"]["timestamp"],
            "score": 90,
            "avg_latency": 20.0,
        }
    ]
    assert state["copy"]["buttons"]["scan_network"] == "Scan network"
    assert state["glossary"]
    assert "ip_address" in state["network_info"]
    assert "subnet" in state["network_info"]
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
        "speed": 97,
        "stability": 95,
        "packet_loss": 100,
        "device_health": 100,
        "security": 60,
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
                "speed": 0,
                "stability": 0,
                "packet_loss": 0,
                "device_health": 0,
                "security": 0,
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
                "speed": 97,
                "stability": 95,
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
                "speed": 33,
                "stability": 4,
                "packet_loss": 7,
                "device_health": 50,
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
    assert all(isinstance(score, int) and 0 <= score <= 100 for score in axes.values())


def test_radar_axes_detailed_network_signals_and_help_copy(tmp_path) -> None:
    empty_details = compute_radar_details([])
    assert [empty_details[key]["label"] for key, _ in RADAR_AXES] == [
        "Speed",
        "Stability",
        "Packet loss",
        "Device health",
        "Security",
    ]
    assert all(detail["score"] == 0 and detail["summary"] for detail in empty_details.values())

    fast_lan = compute_radar_axes([
        {
            "avg_latency_ms": 12,
            "max_latency_ms": 18,
            "packet_loss_pct": 0,
            "status": "Healthy",
            "open_ports": [443],
            "is_new": False,
        },
        {
            "avg_latency_ms": 18,
            "max_latency_ms": 24,
            "packet_loss_pct": 0,
            "status": "Healthy",
            "open_ports": [],
            "is_new": False,
        },
    ])
    assert all(score >= 95 for score in fast_lan.values())

    spiky_lan = compute_radar_axes([{
        "avg_latency_ms": 15,
        "max_latency_ms": 160,
        "packet_loss_pct": 0,
        "status": "Healthy",
        "open_ports": [],
    }])
    assert spiky_lan["speed"] >= 95
    assert spiky_lan["stability"] < 25
    assert spiky_lan["stability"] < spiky_lan["speed"]

    spread_details = compute_radar_details([
        {"avg_latency_ms": 10, "max_latency_ms": 10, "packet_loss_pct": 0, "status": "Healthy"},
        {"avg_latency_ms": 20, "max_latency_ms": 20, "packet_loss_pct": 0, "status": "Healthy"},
        {"avg_latency_ms": 73, "max_latency_ms": 73, "packet_loss_pct": 0, "status": "Healthy"},
        {"avg_latency_ms": 505, "max_latency_ms": 505, "packet_loss_pct": 0, "status": "Slow"},
    ])
    assert spread_details["stability"]["summary"] == "Response times vary by up to 353 ms."

    loss_0 = compute_radar_axes([{
        "avg_latency_ms": 20,
        "max_latency_ms": 25,
        "packet_loss_pct": 0,
        "status": "Healthy",
    }])
    loss_1 = compute_radar_axes([{
        "avg_latency_ms": 20,
        "max_latency_ms": 25,
        "packet_loss_pct": 1,
        "status": "Slow",
    }])
    loss_5 = compute_radar_axes([{
        "avg_latency_ms": 20,
        "max_latency_ms": 25,
        "packet_loss_pct": 5,
        "status": "Slow",
    }])
    loss_35 = compute_radar_axes([{
        "avg_latency_ms": 20,
        "max_latency_ms": 25,
        "packet_loss_pct": 35,
        "status": "Slow",
    }])
    assert loss_0["packet_loss"] == 100
    assert 80 <= loss_1["packet_loss"] < 95
    assert 40 <= loss_5["packet_loss"] <= 55
    assert loss_35["packet_loss"] == 0
    assert loss_0["packet_loss"] > loss_1["packet_loss"] > loss_5["packet_loss"] > loss_35["packet_loss"]

    mixed_health = compute_radar_axes([
        {"avg_latency_ms": 15, "max_latency_ms": 20, "packet_loss_pct": 0, "status": "Healthy"},
        {"status": "Unreachable", "packet_loss_pct": 100},
    ])
    slow_mix = compute_radar_axes([
        {"avg_latency_ms": 15, "max_latency_ms": 20, "packet_loss_pct": 0, "status": "Healthy"},
        {"avg_latency_ms": 120, "max_latency_ms": 140, "packet_loss_pct": 0, "status": "Slow"},
    ])
    assert slow_mix["device_health"] == 75
    assert mixed_health["device_health"] == 50

    medium_only = compute_radar_axes([
        {"avg_latency_ms": 15, "status": "Healthy", "open_ports": [22], "is_new": False}
    ])
    new_only = compute_radar_axes([
        {"avg_latency_ms": 15, "status": "Healthy", "open_ports": [], "is_new": True}
    ])
    high_and_new = compute_radar_axes([
        {"avg_latency_ms": 15, "status": "Healthy", "open_ports": [23, 445], "is_new": True}
    ])
    clamped_security = compute_radar_axes([
        {"avg_latency_ms": 15, "status": "Healthy", "open_ports": [21, 23, 445, 3389, 5900], "is_new": True}
    ])
    assert medium_only["security"] == 90
    assert new_only["security"] == 85
    assert high_and_new["security"] == 35
    assert clamped_security["security"] == 0

    api = BlipWebApi(DatabaseManager(tmp_path / "radar-help.db"))
    try:
        state = api.get_initial_state()
    finally:
        api.shutdown()
    assert tuple(item[0] for item in state["copy"]["help_items"]) == (
        "Speed",
        "Stability",
        "Packet loss",
        "Device health",
        "Security",
    )
    assert set(state["radar_details"]) == {key for key, _ in RADAR_AXES}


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
    mac = "aa-bb-cc-dd-ee-ff"
    expected_mac = "AA:BB:CC:DD:EE:FF"
    try:
        state = api.get_initial_state()
        json.dumps(state)

        invalid = api.rename_device("Unknown", "Bad Device")
        assert invalid["status"] == "error"

        result = api.rename_device(mac, "Office laptop")

        assert result["status"] == "saved"
        assert result["mac_address"] == expected_mac
        assert result["nickname"] == "Office laptop"
        assert result["nicknames"] == {expected_mac: "Office laptop"}
        assert result["devices"] == []
        json.dumps(result)
        assert database.get_nicknames() == {expected_mac: "Office laptop"}
    finally:
        api.shutdown()


def test_nickname_persists_across_restart_and_subsequent_scan(
    monkeypatch,
    tmp_path,
) -> None:
    db_path = tmp_path / "persist.db"
    database = DatabaseManager(db_path)
    database.save_scan(
        "192.168.1.0/24",
        [{
            "ip_address": "192.168.1.50",
            "hostname": "nas-box.local",
            "mac_address": "aa-bb-cc-dd-ee-ff",
            "avg_latency_ms": 14,
            "max_latency_ms": 22,
            "packet_loss_pct": 0,
            "status": "Healthy",
            "open_ports": [],
        }],
        scan_id="scan-1",
        health_score=95,
    )

    api = BlipWebApi(database)
    try:
        rename_result = api.rename_device("aa-bb-cc-dd-ee-ff", "Office NAS")
        assert rename_result["status"] == "saved"
        assert rename_result["devices"][0]["mac_address"] == "AA:BB:CC:DD:EE:FF"
        assert rename_result["devices"][0]["nickname"] == "Office NAS"
        assert rename_result["latest_scan"]["devices"][0]["nickname"] == "Office NAS"
    finally:
        api.shutdown()

    # Simulated app restart: new DatabaseManager + BlipWebApi instances
    restarted_db = DatabaseManager(db_path)
    restarted_api = BlipWebApi(restarted_db)
    scan_complete = threading.Event()
    completed_payloads: list[dict[str, object]] = []

    def capture_emit(controller, event_name, payload):
        if event_name == "blip:scan-complete":
            completed_payloads.append(payload)
            scan_complete.set()

    try:
        restarted_state = restarted_api.get_initial_state()
        assert restarted_state["nicknames"] == {"AA:BB:CC:DD:EE:FF": "Office NAS"}
        assert restarted_state["latest_scan"]["devices"][0]["nickname"] == "Office NAS"

        monkeypatch.setattr(
            web_api_module,
            "get_local_network_info",
            lambda: SimpleNamespace(ip_address="192.168.1.10", subnet="192.168.1.0/24"),
        )
        monkeypatch.setattr(
            web_api_module,
            "discover_devices",
            lambda *_args, **_kwargs: [{
                "ip_address": "192.168.1.50",
                "hostname": "nas-box.local",
                "mac_address": "aa:bb:cc:dd:ee:ff",
                "avg_latency_ms": 16,
                "max_latency_ms": 24,
                "packet_loss_pct": 0,
                "vendor": "Synology",
                "device_role": "Local Device",
                "open_ports": [],
            }],
        )
        monkeypatch.setattr(web_api_module._ApiController, "_emit", capture_emit)

        assert restarted_api.start_scan() == {"status": "started"}
        assert scan_complete.wait(timeout=3)
        payload = completed_payloads[0]
        assert payload["nicknames"] == {"AA:BB:CC:DD:EE:FF": "Office NAS"}
        assert payload["latest_scan"]["devices"][0]["mac_address"] == "AA:BB:CC:DD:EE:FF"
        assert payload["latest_scan"]["devices"][0]["nickname"] == "Office NAS"
        assert restarted_api.get_initial_state()["latest_scan"]["devices"][0]["nickname"] == "Office NAS"
    finally:
        restarted_api.shutdown()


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
            save_name = kwargs["save_filename"]
            assert save_name.startswith("blip_report_") and save_name.endswith(".pdf")
            stamp = save_name.removeprefix("blip_report_").removesuffix(".pdf")
            datetime.strptime(stamp, "%Y-%m-%d_%H-%M-%S")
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


def test_radar_details_and_scan_comparison_expose_measurements_and_deltas(tmp_path) -> None:
    details = compute_radar_details([{
        "avg_latency_ms": 241.6,
        "max_latency_ms": 331.4,
        "packet_loss_pct": 0,
        "status": "Slow",
        "open_ports": [],
    }])
    assert "242 ms" in details["speed"]["summary"]
    assert "90 ms" in details["stability"]["summary"]
    assert details["packet_loss"]["summary"] == "0% of test messages were lost."
    assert details["device_health"]["summary"] == "0 of 1 device responding normally."
    assert details["security"]["summary"] == "No risky open ports found."

    database = DatabaseManager(tmp_path / "deltas.db")
    database.save_scan(
        "192.168.1.0/24",
        [{
            "ip_address": "192.168.1.1",
            "hostname": "router",
            "mac_address": "00:11:22:33:44:55",
            "avg_latency_ms": 20,
            "max_latency_ms": 30,
            "packet_loss_pct": 0,
            "status": "Healthy",
            "open_ports": [],
        }],
        scan_id="baseline",
        health_score=96,
    )
    database.save_scan(
        "192.168.1.0/24",
        [
            {
                "ip_address": "192.168.1.1",
                "hostname": "router",
                "mac_address": "00:11:22:33:44:55",
                "avg_latency_ms": 40,
                "max_latency_ms": 70,
                "packet_loss_pct": 0,
                "status": "Healthy",
                "open_ports": [21, 23, 445],
            },
            {
                "ip_address": "192.168.1.25",
                "hostname": "printer",
                "mac_address": "aa:bb:cc:dd:ee:01",
                "avg_latency_ms": 60,
                "max_latency_ms": 90,
                "packet_loss_pct": 0,
                "status": "Healthy",
                "open_ports": [],
            },
        ],
        scan_id="latest",
        health_score=88,
    )

    api = BlipWebApi(database)
    try:
        state = api.get_initial_state()
    finally:
        api.shutdown()

    comp = state["scan_comparison"]
    assert comp["has_previous"] is True
    assert comp["current_device_count"] == 2
    assert comp["device_delta"] == 1
    assert comp["current_latency_ms"] == 50
    assert comp["latency_delta_ms"] == 30
    assert comp["current_max_latency_ms"] == 90
    assert comp["max_latency_delta_ms"] == 60
    assert comp["current_loss_pct"] == 0.0
    assert state["action_plan"]["health"]["label"] == "Fair"
    assert state["action_plan"]["health"]["tone"] == "warn"
    assert state["action_plan"]["health"]["capped_by_critical_factor"] is True


def test_trend_points_track_latency_across_scans_and_clear_results(tmp_path) -> None:
    database = DatabaseManager(tmp_path / "blip.db")
    database.save_scan(
        "192.168.1.0/24",
        [
            {
                "ip_address": "192.168.1.1",
                "hostname": "router",
                "mac_address": "00:11:22:33:44:55",
                "avg_latency_ms": 14,
                "max_latency_ms": 22,
                "packet_loss_pct": 0,
                "status": "Healthy",
                "open_ports": [],
            }
        ],
        scan_id="scan-a",
        health_score=96,
        avg_latency=14.0,
    )
    database.save_scan(
        "192.168.1.0/24",
        [
            {
                "ip_address": "192.168.1.1",
                "hostname": "router",
                "mac_address": "00:11:22:33:44:55",
                "avg_latency_ms": 48,
                "max_latency_ms": 80,
                "packet_loss_pct": 0,
                "status": "Healthy",
                "open_ports": [],
            }
        ],
        scan_id="scan-b",
        health_score=90,
        avg_latency=48.0,
    )
    database.set_device_nickname("00:11:22:33:44:55", "Main Router")
    database.set_finding_expected("00:11:22:33:44:55:23", True)

    api = BlipWebApi(database)
    try:
        state = api.get_initial_state()
        assert [p["scan_id"] for p in state["trend_points"]] == ["scan-a", "scan-b"]
        assert [p["avg_latency"] for p in state["trend_points"]] == [14.0, 48.0]
        assert [p["score"] for p in state["trend_points"]] == [96, 90]

        cleared = api.clear_results()
    finally:
        api.shutdown()

    assert cleared["status"] == "cleared"
    empty_state = cleared["state"]
    assert empty_state["latest_scan"] is None
    assert empty_state["history"] == []
    assert empty_state["trend_points"] == []
    assert empty_state["nicknames"] == {}
    assert empty_state["expected_findings"] == []


def test_cross_feature_sync_ports_expected_rename_troubleshoot_and_reports(
    monkeypatch,
    tmp_path,
) -> None:
    database = DatabaseManager(tmp_path / "sync.db")
    database.save_scan(
        "192.168.1.0/24",
        [
            {
                "ip_address": "192.168.1.1",
                "hostname": "router.local",
                "mac_address": "00:11:22:33:44:55",
                "device_role": "Main Router",
                "avg_latency_ms": 2,
                "max_latency_ms": 4,
                "packet_loss_pct": 0,
                "status": "Healthy",
                "open_ports": [],
            }
        ],
        scan_id="scan-sync",
        health_score=55,
        avg_latency=2.0,
        packet_loss=0.0,
        wan_reachable=False,
        dns_resolved=False,
        fault_layer="isp",
    )

    port_scan_done = threading.Event()
    port_payloads: list[dict[str, object]] = []
    troubleshoot_done = threading.Event()
    troubleshoot_payloads: list[dict[str, object]] = []

    def capture_emit(_controller, event_name: str, payload: dict[str, object]) -> None:
        if event_name == "blip:port-scan-complete":
            port_payloads.append(payload)
            port_scan_done.set()
        elif event_name == "blip:troubleshoot-complete":
            troubleshoot_payloads.append(payload)
            troubleshoot_done.set()

    monkeypatch.setattr(web_api_module._ApiController, "_emit", capture_emit)
    monkeypatch.setattr(web_api_module, "scan_ports", lambda _ip: [23])
    monkeypatch.setattr(
        web_api_module,
        "run_quick_troubleshoot",
        lambda: {
            "fault_layer": "none",
            "verdict_title": "Your connection looks healthy",
            "explanation": "The local adapter, gateway, internet probe, and DNS check all responded.",
            "recommended_actions": ["No action is needed."],
            "hops": {
                "adapter": {"connected": True, "interface": "Wi-Fi", "ip_address": "192.168.1.10"},
                "gateway": {"ip_address": "192.168.1.1", "reachable": True, "avg_latency_ms": 2.0},
                "internet": {"ip_address": "1.1.1.1", "reachable": True, "avg_latency_ms": 14.0},
                "dns": {"hostname": "google.com", "resolved": True, "ip_address": "142.250.72.14"},
            },
        },
    )

    html_export = tmp_path / "synced.html"
    pdf_export = tmp_path / "synced.pdf"
    monkeypatch.setattr(
        web_window,
        "save_file_dialog",
        lambda ext: {"status": "selected", "path": str(pdf_export if ext == "pdf" else html_export)},
    )
    copied_texts: list[str] = []
    monkeypatch.setattr(
        web_api_module._ApiController,
        "_copy_to_clipboard",
        staticmethod(lambda text: copied_texts.append(text)),
    )

    api = BlipWebApi(database)
    try:
        # 1) Initial LAN OK + WAN down baseline caps score and blocks readiness.
        initial = api.get_initial_state()
        assert initial["action_plan"]["health"]["score"] <= 55
        assert initial["action_plan"]["health"]["label"] == "Fair"
        assert initial["action_plan"]["health"]["activity_readiness"]["web_browsing"]["status"] == "Not ready"

        # 2) Troubleshoot finding WAN back online restores health & readiness everywhere.
        assert api.run_troubleshoot() == {"status": "started"}
        assert troubleshoot_done.wait(timeout=3)
        troubleshoot_state = troubleshoot_payloads[0]["state"]
        assert troubleshoot_state["action_plan"]["health"]["score"] >= 90
        assert troubleshoot_state["action_plan"]["health"]["label"] == "Excellent"
        assert troubleshoot_state["action_plan"]["health"]["activity_readiness"]["web_browsing"]["status"] == "Ready"
        assert database.latest_scan()["wan_reachable"] == 1

        # 3) Port scan finding Telnet (port 23) drops Security axis and adds finding.
        assert api.scan_device_ports("192.168.1.1") == {"status": "started", "target": "192.168.1.1"}
        assert port_scan_done.wait(timeout=3)
        port_state = port_payloads[0]["state"]
        assert port_state["radar_axes"]["security"] < 100
        telnet_finding = next(
            item for item in port_state["security_findings"] if item.get("port") == 23
        )
        assert telnet_finding["expected"] is False

        # 4) Marking port 23 as expected restores Security axis & clears active Telnet risk.
        expected_result = api.mark_finding_expected(telnet_finding["key"], True)
        assert expected_result["status"] == "ok"
        assert expected_result["state"]["radar_axes"]["security"] == 100
        assert not any("Telnet" in action for action in expected_result["state"]["action_plan"]["top_actions"])

        # Re-open unexpected status so Security + Insights + Reports all reflect the device name.
        api.mark_finding_expected(telnet_finding["key"], False)

        # 5) Rename device -> propagates to Devices, Security findings, and Reports.
        renamed = api.rename_device("00:11:22:33:44:55", "Living Room Gateway")
        assert renamed["status"] == "saved"
        assert renamed["devices"][0]["nickname"] == "Living Room Gateway"
        assert any(
            "Living Room Gateway" in item["title"]
            for item in renamed["security_findings"]
            if item.get("port") == 23
        )

        # 6) Dashboard, web_api report, HTML, PDF, and support summary agree on metrics & score.
        final_state = api.get_initial_state()
        report = api.get_scan_report()
        expected_score = final_state["action_plan"]["health"]["score"]
        expected_label = final_state["action_plan"]["health"]["label"]

        assert report["status"] == "ok"
        assert report["action_plan"]["health"]["score"] == expected_score
        assert report["action_plan"]["health"]["label"] == expected_label
        assert report["stats"]["average_latency_ms"] == 2.0
        assert report["stats"]["max_latency_ms"] == 4.0
        assert report["stats"]["average_packet_loss"] == 0.0
        assert report["scan"]["devices"][0]["nickname"] == "Living Room Gateway"

        assert api.export_html()["status"] == "saved"
        assert api.export_pdf()["status"] == "saved"
        summary_res = api.copy_support_summary()
        assert summary_res["status"] == "copied"

        html_text = html_export.read_text(encoding="utf-8")
        summary_text = copied_texts[0]
        assert f"{expected_score}" in html_text
        assert expected_label in html_text
        assert "Living Room Gateway" in html_text
        assert f"Health score: {expected_score}/100 ({expected_label})" in summary_text
        assert "Avg 2 ms | Max 4 ms | Loss 0%" in summary_text
        assert "Living Room Gateway" in summary_text
        assert pdf_export.read_bytes().startswith(b"%PDF-")
    finally:
        api.shutdown()


def test_ping_single_device_resolves_gateway_alias_and_reports_unreachable_or_non_private(
    monkeypatch,
    tmp_path,
) -> None:
    monkeypatch.setattr(
        web_api_module,
        "get_local_network_info",
        lambda: SimpleNamespace(
            ip_address="192.168.254.103",
            subnet="192.168.254.0/24",
            interface="Wi-Fi",
        ),
    )
    monkeypatch.setattr(web_api_module, "get_default_gateway", lambda: "192.168.254.254")
    monkeypatch.setattr(
        web_api_module,
        "ping_metrics",
        lambda address, count=4: (
            {
                "ip_address": address,
                "avg_latency_ms": 3.0,
                "max_latency_ms": 4.0,
                "packet_loss_pct": 0.0,
                "status": "Healthy",
            }
            if address == "192.168.254.254"
            else {
                "ip_address": address,
                "avg_latency_ms": None,
                "max_latency_ms": None,
                "packet_loss_pct": 100.0,
                "status": "Unreachable",
            }
        ),
    )

    api = BlipWebApi(DatabaseManager(tmp_path / "ping.db"))
    try:
        gw_res = api.ping_single_device("Main Router")
        assert gw_res["status"] == "ok"
        assert gw_res["ip_address"] == "192.168.254.254"
        assert gw_res["reachable"] is True
        assert gw_res["host_status"] == "Healthy"

        unreachable_res = api.ping_single_device("192.168.254.99")
        assert unreachable_res["status"] == "ok"
        assert unreachable_res["ip_address"] == "192.168.254.99"
        assert unreachable_res["reachable"] is False
        assert unreachable_res["host_status"] == "Unreachable"
        assert unreachable_res["packet_loss_pct"] == 100.0
        assert "did not respond" in unreachable_res["message"]

        public_res = api.ping_single_device("8.8.8.8")
        assert public_res["status"] == "error"
        assert "private IPv4" in public_res["message"]
    finally:
        api.shutdown()


def test_scan_worker_runs_port_sweep_and_syncs_dashboard_security_and_reports(
    monkeypatch,
    tmp_path,
) -> None:
    database = DatabaseManager(tmp_path / "sweep.db")
    api = BlipWebApi(database)
    scan_done = threading.Event()
    progress_messages: list[str] = []
    completed_payloads: list[dict[str, object]] = []

    def capture_emit(_controller, event_name: str, payload: dict[str, object]) -> None:
        if event_name == "blip:scan-progress" and payload.get("message"):
            progress_messages.append(str(payload["message"]))
        elif event_name == "blip:scan-complete":
            completed_payloads.append(payload)
            scan_done.set()

    def fake_port_sweep(devices, cancel_event=None, progress_cb=None, timeout=0.45):
        out = {}
        for dev in devices:
            if dev.get("status") != "Unreachable":
                ports = [23] if dev["ip_address"] == "192.168.1.5" else [80]
                dev["open_ports"] = ports
                out[dev["ip_address"]] = ports
        if progress_cb is not None:
            progress_cb(2, 2, "192.168.1.5")
        return out

    monkeypatch.setattr(web_api_module._ApiController, "_emit", capture_emit)
    monkeypatch.setattr(
        web_api_module,
        "get_local_network_info",
        lambda: SimpleNamespace(ip_address="192.168.1.10", subnet="192.168.1.0/24", gateway_ip="192.168.1.1"),
    )
    monkeypatch.setattr(
        web_api_module,
        "discover_devices",
        lambda *_args, **_kwargs: [
            {
                "ip_address": "192.168.1.1",
                "hostname": "router.local",
                "mac_address": "00:11:22:33:44:01",
                "device_role": "Main Router",
                "avg_latency_ms": 2.0,
                "max_latency_ms": 4.0,
                "packet_loss_pct": 0.0,
                "status": "Healthy",
                "open_ports": [],
            },
            {
                "ip_address": "192.168.1.5",
                "hostname": "nas.local",
                "mac_address": "00:11:22:33:44:05",
                "device_role": "Local Device",
                "avg_latency_ms": 4.0,
                "max_latency_ms": 6.0,
                "packet_loss_pct": 0.0,
                "status": "Healthy",
                "open_ports": [],
            },
            {
                "ip_address": "192.168.1.20",
                "hostname": "offline.local",
                "mac_address": "00:11:22:33:44:20",
                "device_role": "Local Device",
                "avg_latency_ms": None,
                "max_latency_ms": None,
                "packet_loss_pct": 100.0,
                "status": "Unreachable",
                "open_ports": [],
            },
        ],
    )
    monkeypatch.setattr(web_api_module, "scan_all_device_ports", fake_port_sweep)
    monkeypatch.setattr(
        web_api_module,
        "probe_wan_connectivity",
        lambda: {"internet_reachable": True, "dns_resolved": True, "fault_layer": "none"},
    )

    try:
        assert api.start_scan() == {"status": "started"}
        assert scan_done.wait(timeout=3)
        payload = completed_payloads[0]
        assert any("Checking open ports on 2 active devices" in msg for msg in progress_messages)
        devices_by_ip = {d["ip_address"]: d for d in payload["latest_scan"]["devices"]}
        assert devices_by_ip["192.168.1.1"]["open_ports"] == [80]
        assert devices_by_ip["192.168.1.5"]["open_ports"] == [23]
        assert devices_by_ip["192.168.1.20"]["open_ports"] == []
        assert payload["radar_axes"]["security"] < 100
        assert any(f.get("port") == 23 and f.get("ip_address") == "192.168.1.5" for f in payload["security_findings"])
        report = api.get_scan_report()
        assert report["radar_axes"]["security"] == payload["radar_axes"]["security"]
        assert report["action_plan"]["health"]["score"] == payload["action_plan"]["health"]["score"]
    finally:
        api.shutdown()


def test_rescan_all_ports_and_recheck_device_port_update_ground_truth(
    monkeypatch,
    tmp_path,
) -> None:
    database = DatabaseManager(tmp_path / "rescan.db")
    database.save_scan(
        "192.168.1.0/24",
        [
            {
                "ip_address": "192.168.1.1",
                "hostname": "router.local",
                "mac_address": "00:11:22:33:44:01",
                "device_role": "Main Router",
                "avg_latency_ms": 2.0,
                "max_latency_ms": 3.0,
                "packet_loss_pct": 0.0,
                "status": "Healthy",
                "open_ports": [],
            },
            {
                "ip_address": "192.168.1.10",
                "hostname": "desktop.local",
                "mac_address": "00:11:22:33:44:10",
                "device_role": "Local Device",
                "avg_latency_ms": 5.0,
                "max_latency_ms": 7.0,
                "packet_loss_pct": 0.0,
                "status": "Healthy",
                "open_ports": [],
            },
            {
                "ip_address": "192.168.1.99",
                "hostname": "sleeping.local",
                "mac_address": "00:11:22:33:44:99",
                "device_role": "Local Device",
                "avg_latency_ms": None,
                "max_latency_ms": None,
                "packet_loss_pct": 100.0,
                "status": "Unreachable",
                "open_ports": [],
            },
        ],
        scan_id="baseline",
        health_score=95,
        avg_latency=3.5,
        packet_loss=0.0,
        wan_reachable=True,
        dns_resolved=True,
        fault_layer="none",
    )

    scanned_ips: list[str] = []
    port_map: dict[str, list[int]] = {"192.168.1.1": [], "192.168.1.10": [23]}

    def fake_scan_ports(ip_address: str, ports=None, **_kwargs) -> list[int]:
        scanned_ips.append(ip_address)
        configured = port_map.get(ip_address, [])
        if ports is not None:
            return [p for p in configured if p in ports]
        return list(configured)

    monkeypatch.setattr("blip.core.scanner.scan_ports", fake_scan_ports)
    monkeypatch.setattr(web_api_module, "scan_ports", fake_scan_ports)

    api = BlipWebApi(database)
    try:
        # Full sweep skips Unreachable .99 and lowers Security axis due to port 23 on .10
        full_res = api.rescan_all_ports()
        assert full_res["status"] == "ok"
        assert full_res["scanned_count"] == 2
        assert "192.168.1.99" not in scanned_ips
        assert full_res["scanned_ports"] == {"192.168.1.1": [], "192.168.1.10": [23]}
        assert full_res["radar_axes"]["security"] < 100
        assert any(f.get("port") == 23 for f in full_res["security_findings"])

        # Filtered single-device rescan updates only target device
        port_map["192.168.1.1"] = [80]
        single_res = api.rescan_all_ports("192.168.1.1")
        assert single_res["status"] == "ok"
        assert single_res["scanned_ports"] == {"192.168.1.1": [80]}
        by_ip = {d["ip_address"]: d for d in single_res["latest_scan"]["devices"]}
        assert by_ip["192.168.1.1"]["open_ports"] == [80]
        assert by_ip["192.168.1.10"]["open_ports"] == [23]

        # Re-checking closed Telnet port restores Security axis and persists
        port_map["192.168.1.10"] = []
        recheck = api.recheck_device_port("192.168.1.10", 23)
        assert recheck["status"] == "ok"
        assert recheck["is_open"] is False
        assert recheck["open_ports"] == []
        assert not any(
            f.get("port") == 23 and f.get("ip_address") == "192.168.1.10"
            for f in recheck["state"]["security_findings"]
        )

        invalid = api.rescan_all_ports("8.8.8.8")
        assert invalid["status"] == "error"
        assert "private IPv4" in invalid["message"]
    finally:
        api.shutdown()
