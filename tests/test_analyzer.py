from blip.core.analyzer import calculate_statistics, classify_status, security_recommendations


def test_calculate_statistics() -> None:
    results = [{"latency_ms": 10, "packet_loss": 0}, {"latency_ms": 20, "packet_loss": 10}]
    assert calculate_statistics(results) == {
        "average_latency_ms": 15,
        "average_packet_loss": 5,
    }


def test_security_recommendations_flag_unknown_and_loss() -> None:
    devices = [{"ip_address": "192.168.1.5", "packet_loss": 25}]
    recommendations = security_recommendations(devices, known_devices={"192.168.1.1"})
    assert len(recommendations) == 2


def test_classify_status_thresholds() -> None:
    assert classify_status(20, 0) == "Healthy"
    assert classify_status(100, 0) == "Slow"
    assert classify_status(20, 100) == "Unreachable"
