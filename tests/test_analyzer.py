from blip.core.analyzer import (
    analyze_open_ports,
    calculate_network_health,
    calculate_statistics,
    classify_status,
    evaluate_scan_ground_truth,
    flag_new_devices,
    generate_action_plan,
    security_recommendations,
)


def test_calculate_statistics() -> None:
    results = [{"latency_ms": 10, "packet_loss": 0}, {"latency_ms": 20, "packet_loss": 10}]
    assert calculate_statistics(results) == {
        "average_latency_ms": 15,
        "average_packet_loss": 5,
    }
    hydrated = [{"avg_latency": 14, "packet_loss": 0}, {"avg_latency_ms": 26, "packet_loss_pct": 4}]
    assert calculate_statistics(hydrated) == {
        "average_latency_ms": 20,
        "average_packet_loss": 2,
    }


def test_security_recommendations_flag_unknown_and_loss() -> None:
    devices = [{"ip_address": "192.168.1.5", "packet_loss": 25}]
    recommendations = security_recommendations(devices, known_devices={"192.168.1.1"})
    assert len(recommendations) == 2


def test_classify_status_thresholds() -> None:
    assert classify_status(20, 0) == "Healthy"
    assert classify_status(100, 0) == "Slow"
    assert classify_status(20, 100) == "Unreachable"


def test_calculate_network_health_and_activity_readiness() -> None:
    healthy = calculate_network_health(
        [{
            "avg_latency_ms": 40,
            "max_latency_ms": 60,
            "packet_loss_pct": 0,
            "status": "Healthy",
        }]
    )
    assert healthy["score"] >= 90
    assert healthy["label"] == "Excellent"
    assert healthy["tone"] == "ok"
    assert healthy["activity_readiness"]["online_gaming"]["status"] == "Ready"

    good = calculate_network_health(
        [{
            "avg_latency_ms": 80,
            "max_latency_ms": 110,
            "packet_loss_pct": 1,
            "status": "Healthy",
        }]
    )
    assert 75 <= good["score"] <= 89
    assert good["label"] == "Good"
    assert good["tone"] == "ok"

    capped_fair = calculate_network_health(
        [{
            "avg_latency_ms": 20,
            "max_latency_ms": 25,
            "packet_loss_pct": 0,
            "status": "Healthy",
            "open_ports": [21, 23, 445],
        }]
    )
    assert capped_fair["score"] >= 75
    assert capped_fair["label"] == "Fair"
    assert capped_fair["tone"] == "warn"
    assert capped_fair["capped_by_critical_factor"] is True

    fair = calculate_network_health(
        [{
            "avg_latency_ms": 250,
            "max_latency_ms": 250,
            "packet_loss_pct": 5,
            "status": "Healthy",
        }]
    )
    assert 50 <= fair["score"] <= 74
    assert fair["label"] == "Fair"
    assert fair["tone"] == "warn"

    limited = calculate_network_health(
        [{
            "avg_latency_ms": 150,
            "max_latency_ms": 220,
            "packet_loss_pct": 2,
            "status": "Slow",
        }]
    )
    assert limited["activity_readiness"]["video_calls"]["status"] == "Limited"
    assert limited["activity_readiness"]["online_gaming"]["status"] == "Not ready"

    unreachable = calculate_network_health(
        [{"status": "Unreachable", "packet_loss_pct": 100}]
    )
    assert unreachable["score"] == 0
    assert unreachable["label"] == "Poor"
    assert unreachable["tone"] == "bad"
    assert unreachable["activity_readiness"]["web_browsing"]["status"] == "Not ready"


def test_network_health_score_stays_within_bounds() -> None:
    scenarios = (
        [],
        [{"status": "Unreachable", "packet_loss_pct": 100}],
        [{
            "avg_latency_ms": 1_000_000,
            "max_latency_ms": 1_000_000,
            "packet_loss_pct": 0,
            "status": "Healthy",
        }],
    )
    for devices in scenarios:
        score = calculate_network_health(devices)["score"]
        assert 0 <= score <= 100


def test_flag_new_devices_normalizes_macs_and_handles_empty_baseline() -> None:
    devices = [
        {"mac_address": "AA-BB-CC-DD-EE-FF"},
        {"mac_address": "11:22:33:44:55:66"},
        {"mac_address": ""},
    ]

    assert flag_new_devices(devices, set()) is devices
    assert [device["is_new"] for device in devices] == [False, False, False]

    flag_new_devices(devices, {"aa:bb:cc:dd:ee:ff"})
    assert [device["is_new"] for device in devices] == [False, True, False]


def test_analyze_open_ports_includes_risk_and_generic_fallback() -> None:
    advisories = analyze_open_ports([23, 443, 445, 3389, 65000])

    assert [advisory["port"] for advisory in advisories] == [23, 443, 445, 3389, 65000]
    assert advisories[0]["service"] == "Telnet"
    assert advisories[0]["risk"] == "High"
    assert advisories[1]["risk"] == "Info"
    assert advisories[2]["service"] == "SMB"
    assert advisories[2]["risk"] == "High"
    assert advisories[3]["service"] == "Remote Desktop"
    assert advisories[3]["risk"] == "High"
    assert advisories[4]["service"] == "Unknown service"
    assert advisories[4]["fix_step"]


def test_generate_action_plan_prioritizes_findings_and_compares_trend() -> None:
    result = generate_action_plan(
        [{
            "ip_address": "192.168.1.1",
            "hostname": "router",
            "mac_address": "00:11:22:33:44:55",
            "avg_latency_ms": 20,
            "max_latency_ms": 35,
            "packet_loss_pct": 0,
            "status": "Healthy",
            "is_new": True,
            "open_ports": [23],
        }],
        previous_summary={"health_score": 50},
    )

    assert result["health"]["score"] >= 85
    assert len(result["top_actions"]) <= 3
    assert any("Telnet" in action for action in result["top_actions"])
    assert "improved by" in result["trend_summary"]
    assert all(
        "severity" in recommendation and "fix_step" in recommendation
        for recommendation in result["recommendations"]
    )
    assert any(
        recommendation["title"].startswith("Review new device")
        for recommendation in result["recommendations"]
    )
    assert any(
        recommendation["title"] == "Keep the router firewall enabled"
        for recommendation in result["recommendations"]
    )


def test_generate_action_plan_reports_first_baseline_and_metric_trend() -> None:
    baseline = generate_action_plan([])
    assert baseline["trend_summary"] == "First recorded scan baseline."
    assert baseline["top_actions"] == []

    compared = generate_action_plan(
        [{"avg_latency_ms": 20, "packet_loss_pct": 0, "status": "Healthy"}],
        previous_summary={"avg_latency": 40, "packet_loss": 2},
    )
    assert "Average latency improved" in compared["trend_summary"]
    assert "Packet loss improved" in compared["trend_summary"]


def test_empty_device_list_scores_zero_poor_and_not_ready() -> None:
    truth = evaluate_scan_ground_truth([])

    assert truth["health"]["score"] == 0
    assert truth["health"]["label"] == "Poor"
    assert truth["health"]["tone"] == "bad"
    assert truth["summary"]["avg_latency_ms"] is None
    assert truth["summary"]["max_latency_ms"] is None
    assert all(
        item["status"] == "Not ready"
        for item in truth["health"]["activity_readiness"].values()
    )


def test_all_unreachable_devices_preserve_none_latency_and_score_zero() -> None:
    truth = evaluate_scan_ground_truth(
        [
            {
                "ip_address": "192.168.1.1",
                "avg_latency_ms": None,
                "max_latency_ms": None,
                "packet_loss_pct": 100,
                "status": "Unreachable",
            },
            {
                "ip_address": "192.168.1.2",
                "avg_latency_ms": 0,
                "max_latency_ms": 0,
                "packet_loss_pct": 100,
                "status": "Unreachable",
            },
        ]
    )

    assert truth["health"]["score"] == 0
    assert truth["health"]["label"] == "Poor"
    assert truth["health"]["tone"] == "bad"
    assert truth["summary"]["avg_latency_ms"] is None
    assert truth["summary"]["max_latency_ms"] is None
    assert truth["summary"]["packet_loss_pct"] == 100.0
    assert all(
        item["status"] == "Not ready"
        for item in truth["health"]["activity_readiness"].values()
    )


def test_self_only_scan_is_capped_and_explains_missing_peers() -> None:
    truth = evaluate_scan_ground_truth(
        [
            {
                "ip_address": "192.168.1.10",
                "device_role": "This PC",
                "avg_latency_ms": 1.0,
                "max_latency_ms": 1.0,
                "packet_loss_pct": 0.0,
                "status": "Healthy",
            }
        ]
    )

    assert truth["health"]["score"] <= 45
    assert truth["health"]["score"] < 100
    assert truth["health"]["label"] == "Poor"
    assert truth["health"]["capped_reason"] == "self_only"
    assert truth["health"]["is_self_only"] is True
    assert "only this pc responded" in truth["health"]["verdict"].lower()
    assert any("only this pc responded" in item.lower() for item in truth["insights"])
    assert all(
        item["status"] == "Not ready"
        for item in truth["health"]["activity_readiness"].values()
    )


def test_lan_ok_wan_down_caps_score_marks_readiness_not_ready_and_explains_cause() -> None:
    truth = evaluate_scan_ground_truth(
        [
            {
                "ip_address": "192.168.1.1",
                "device_role": "Main Router",
                "avg_latency_ms": 2.0,
                "max_latency_ms": 2.0,
                "packet_loss_pct": 0.0,
                "status": "Healthy",
            }
        ],
        wan_status={
            "internet_reachable": False,
            "dns_resolved": False,
            "fault_layer": "isp",
        },
    )

    assert truth["health"]["score"] <= 55
    assert truth["health"]["label"] not in {"Excellent", "Good"}
    assert truth["health"]["label"] == "Fair"
    assert truth["health"]["capped_reason"] == "wan_offline"
    for activity in ("video_calls", "online_gaming", "hd_streaming", "web_browsing"):
        readiness = truth["health"]["activity_readiness"][activity]
        assert readiness["status"] == "Not ready"
        assert "No internet connection (LAN only)" in readiness["reason"]
    assert "router responded" in truth["health"]["verdict"].lower()
    assert "no internet connection" in truth["health"]["verdict"].lower()
    assert any("no internet connection" in item.lower() for item in truth["insights"])
