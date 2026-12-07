import json
from unittest.mock import patch

import pytest

import grafana_mqtt_webhook as webhook


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(
        webhook, "WEBHOOK_TOKEN", "unit-test-token"
    )

    webhook.app.config["TESTING"] = True

    return webhook.app.test_client()


HEADERS = {
    "X-Webhook-Token": "unit-test-token"
}


def test_health(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_missing_webhook_token(client, monkeypatch):
    monkeypatch.setattr(webhook, "WEBHOOK_TOKEN", "")

    response = client.post("/grafana-alert")

    assert response.status_code == 503


def test_invalid_token(client):
    response = client.post(
        "/grafana-alert",
        headers={"X-Webhook-Token": "wrong-token"},
        json={"alerts": []},
    )

    assert response.status_code == 401


def test_invalid_json(client):
    response = client.post(
        "/grafana-alert",
        headers=HEADERS,
        data="invalid-json",
        content_type="application/json",
    )

    assert response.status_code == 400


def test_missing_alerts(client):
    response = client.post(
        "/grafana-alert",
        headers=HEADERS,
        json={"status": "firing"},
    )

    assert response.status_code == 400


@pytest.mark.parametrize("status", ["firing", "resolved"])
def test_publish_alert(client, status):
    payload = {
        "status": status,
        "receiver": "MQTT IoT Alerts",
        "alerts": [
            {
                "status": status,
                "labels": {
                    "alertname":
                        "IoT MQTT Authentication Failures"
                },
            }
        ],
    }

    with (
        patch.object(webhook.publish, "single") as mqtt_publish,
        patch.object(webhook, "create_tls_context"),
        patch.object(
            webhook, "get_mqtt_credentials",
            return_value=None
        ),
    ):
        response = client.post(
            "/grafana-alert",
            headers=HEADERS,
            json=payload,
        )

        assert response.status_code == 200
        assert response.get_json() == {"status": "published"}

        mqtt_publish.assert_called_once()

        arguments = mqtt_publish.call_args.kwargs
        message = json.loads(arguments["payload"])

        assert arguments["topic"] == "iot/device/alerts"
        assert arguments["qos"] == 1
        assert arguments["retain"] is False

        assert message["source"] == "grafana"
        assert message["status"] == status
        assert message["receiver"] == payload["receiver"]
        assert message["alerts"] == payload["alerts"]


def test_mqtt_publish_failure(client):
    with (
        patch.object(
            webhook.publish,
            "single",
            side_effect=RuntimeError("MQTT unavailable"),
        ),
        patch.object(webhook, "create_tls_context"),
        patch.object(
            webhook, "get_mqtt_credentials",
            return_value=None
        ),
    ):
        response = client.post(
            "/grafana-alert",
            headers=HEADERS,
            json={"alerts": []},
        )

        assert response.status_code == 502
        assert response.get_json() == {
            "error": "MQTT publish failed"
        }


@pytest.mark.parametrize("status", ["firing", "resolved"])
def test_alert_logging(client, caplog, status):
    payload = {
        "status": status,
        "alerts": [
            {
                "status": status,
                "labels": {
                    "alertname":
                        "IoT MQTT Authentication Failures"
                },
            }
        ],
    }

    with (
        patch.object(webhook.publish, "single"),
        patch.object(webhook, "create_tls_context"),
        patch.object(
            webhook, "get_mqtt_credentials",
            return_value=None,
        ),
        caplog.at_level("INFO"),
    ):
        response = client.post(
            "/grafana-alert",
            headers=HEADERS,
            json=payload,
        )

    assert response.status_code == 200

    expected = (
        "Alert name='IoT MQTT Authentication Failures' "
        f"status='{status}'"
    )

    assert expected in caplog.messages


def test_alert_logging_missing_labels(client, caplog):
    with (
        patch.object(webhook.publish, "single"),
        patch.object(webhook, "create_tls_context"),
        patch.object(
            webhook, "get_mqtt_credentials",
            return_value=None,
        ),
        caplog.at_level("INFO"),
    ):
        response = client.post(
            "/grafana-alert",
            headers=HEADERS,
            json={"alerts": [{"status": "firing"}]},
        )

    assert response.status_code == 200

    assert (
        "Alert name='unknown' status='firing'"
        in caplog.messages
    )


def test_alert_logging_invalid_element(client, caplog):
    with (
        patch.object(webhook.publish, "single"),
        patch.object(webhook, "create_tls_context"),
        patch.object(
            webhook, "get_mqtt_credentials",
            return_value=None,
        ),
        caplog.at_level("INFO"),
    ):
        response = client.post(
            "/grafana-alert",
            headers=HEADERS,
            json={"alerts": [None, "invalid", 123]},
        )

    assert response.status_code == 200

    assert not any(
        message.startswith("Alert name=")
        for message in caplog.messages
    )
