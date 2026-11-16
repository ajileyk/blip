import pytest

from blip.core.scanner import validate_scan_network


def test_private_subnet_is_valid() -> None:
    assert str(validate_scan_network("192.168.1.0/24")) == "192.168.1.0/24"


def test_public_subnet_is_rejected() -> None:
    with pytest.raises(ValueError):
        validate_scan_network("8.8.8.0/24")
