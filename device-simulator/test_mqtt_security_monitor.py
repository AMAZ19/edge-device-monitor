from mqtt_security_monitor import parse_security_event


def test_authentication_failure():
    line = (
        "Client auto-123 [172.18.0.9:37038] "
        "disconnected: not authorised."
    )

    event = parse_security_event(line)

    assert event is not None
    assert event.event_type == "authentication_failure"
    assert event.client_id == "auto-123"


def test_tls_failure():
    event = parse_security_event(
        "OpenSSL Error: handshake failed"
    )

    assert event is not None
    assert event.event_type == "tls_failure"


def test_connection_attempt():
    event = parse_security_event(
        "New connection from 172.18.0.9:37038 on port 8883."
    )

    assert event is not None
    assert event.event_type == "connection_attempt"


def test_normal_message_ignored():
    event = parse_security_event(
        "mosquitto version 2.1.2 running"
    )

    assert event is None


import pytest
import metrics

from prometheus_client import CollectorRegistry, Counter
from mqtt_security_monitor import (
    initialize_security_metrics,
    record_security_event,
)


@pytest.fixture
def security_registry(monkeypatch):
    registry = CollectorRegistry()

    counter = Counter(
        "iot_mqtt_security_events_total",
        "Test security events",
        ["event_type"],
        registry=registry,
    )

    monkeypatch.setattr(
        metrics, "MQTT_SECURITY_EVENTS", counter
    )

    return registry


def test_security_counter_initialization(security_registry):
    initialize_security_metrics()

    for event_type in (
        "authentication_failure",
        "tls_failure",
        "connection_attempt",
    ):
        value = security_registry.get_sample_value(
            "iot_mqtt_security_events_total",
            {"event_type": event_type},
        )

        assert value == 0


def test_initialized_counter_increment(security_registry):
    initialize_security_metrics()

    record_security_event(
        "Client test-client disconnected: not authorised."
    )

    value = security_registry.get_sample_value(
        "iot_mqtt_security_events_total",
        {"event_type": "authentication_failure"},
    )

    assert value == 1


def test_security_counter_reinitialization(security_registry):
    initialize_security_metrics()

    record_security_event(
        "Client test-client disconnected: not authorised."
    )

    initialize_security_metrics()

    value = security_registry.get_sample_value(
        "iot_mqtt_security_events_total",
        {"event_type": "authentication_failure"},
    )

    assert value == 1
