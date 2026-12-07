# Edge Device Monitor

A lightweight Linux-based edge device monitor that collects system information and publishes device status via MQTT.

The service runs automatically using systemd and stores the latest device status as JSON while maintaining local log files.

## Features

- Collects hostname, IP address and timestamp
- Generates device status in JSON format
- Runs automatically as a systemd service and timer
- Publishes device status to an MQTT broker
- Uses MQTT retained messages for the latest device state
- Stores local device history in log files
- Uses logrotate for automatic log management
- Simulates industrial sensor telemetry using Python
- Validates incoming MQTT sensor measurements
- Includes automated tests using pytest and code coverage reporting
- Persists validated sensor telemetry in SQLite
- Queries stored telemetry with result limits and device filtering
- Calculates minimum, average, and maximum temperature
- Provides a command-line interface for telemetry queries and statistics

## Project Structure

```text
.
├── scripts/
│   └── device_status.sh
├── data/
│   └── device_status.json
├── logs/
│   └── device_status.log
├── device_info.txt
├── .gitignore
└── README.md
```

## Usage

Run the device status collector manually:

```bash
./scripts/device_status.sh
```

View the latest generated device status:
```bash
cat data/device_status.json
```

Monitor the log output in real time:
```bash
tail -f logs/device_status.log
```

Subscribe to the MQTT device status topic:
```bash
mosquitto_sub -h localhost -t "iot/device/status"
```

## Python Device Simulator

The project includes a Python-based industrial IoT simulator
that generates temperature, humidity, and motor current telemetry.

The simulator publishes JSON messages to the MQTT topic
`iot/device/telemetry` using QoS 1.

A separate MQTT consumer subscribes to the telemetry topic,
validates incoming sensor measurements, and stores telemetry
in SQLite when all three sensor values pass validation.

The database is created automatically at `data/telemetry.db`.
Stored measurements remain available after the consumer stops.
Local database files are excluded from Git.

### Telemetry Queries and Statistics

The SQLite storage module supports retrieving the latest stored
measurements, limiting results, and filtering by device ID.
Results are ordered by descending record ID.

Temperature statistics include the measurement count and minimum,
average, and maximum temperature, optionally filtered by device.

Query arguments are validated, and SQL parameters are used for
filter values and result limits.

### Telemetry Command-Line Interface

From the `device-simulator` directory, retrieve stored measurements
or calculate temperature statistics:

```bash
.venc/bin/python telemetry_cli.py latest --limit 3
.venc/bin/python telemetry_cli.py stats --device-id week04-mqtt-test
```

The database must already have been initialized by the consumer.
Both commands support optional device filtering and print formatted
JSON. Invalid arguments return exit code 2; database errors return
exit code 1.

Use `telemetry_cli.py --help` for available commands and options.

### Automated Testing

The Python components include automated tests covering:

- Valid sensor measurements
- Boundary values and out-of-range measurements
- Invalid data types
- Malformed JSON messages
- MQTT message processing
- SQLite persistence and telemetry queries
- Result ordering, limits, and device filtering
- Temperature statistics and empty query results
- Query argument validation
- CLI JSON output and command options
- CLI argument validation and database error handling

Historical test results (before security extensions):

- 54 passing tests; storage tests use isolated temporary databases
- 78% statement coverage of the MQTT consumer
- 100% statement coverage of the SQLite storage module
- 96% statement coverage of the telemetry CLI
- 89% combined statement coverage

Manual verification confirmed MQTT-to-SQLite storage,
persistence after shutdown, and clean shutdown with Ctrl+C.

For installation instructions and technical details,
see [Device Simulator](device-simulator/README.md).

## Monitoring and MQTT Alerting

### Architecture

Device Simulator -> Mosquitto -> MQTT Consumer -> PostgreSQL -> Grafana -> MQTT Alerts

Validated telemetry is stored in SQLite and PostgreSQL.

### Grafana Dashboard

Dashboard: `IoT Device Monitor`

The dashboard visualizes:
- Temperature (°C)
- Humidity (%)
- Motor current (A)

Data source: PostgreSQL (`iot_telemetry`).

### Temperature Alert

- Rule: `IoT Device - High Temperature Alert`
- Device: `edge-device-001`
- Threshold: Temperature > 28 °C
- Pending period: 0 seconds
- Contact point: `IoT MQTT Alerts`
- MQTT topic: `iot/device/alerts`
- Message format: JSON

### End-to-End Test

Successfully verified on November 7, 2026.

Grafana detected 28.83 °C and published a firing
notification through MQTT.

### Monitor MQTT Alerts

The secured deployment requires port 8883,
a trusted CA certificate and valid MQTT credentials.

### Security

Database credentials are stored in local environment files.
The secured MQTT deployment uses TLS on port 8883
and requires authentication.

## Monitoring and Alerting

The project includes a containerized monitoring stack using
Prometheus and Grafana.

### Monitoring

- Prometheus scrapes telemetry and health metrics from the MQTT consumer.
- Grafana provides a provisioned dashboard with nine panels.
- Metrics include MQTT connectivity, message counts, storage
  operations, temperature, humidity, motor current, and timestamps
  of the most recent telemetry and database writes.

### Alerting

Grafana evaluates the following alert rules:

| Alert | Description |
| --- | --- |
| IoT Consumer Down | Detects an unavailable MQTT consumer |
| IoT Telemetry Missing | Detects missing incoming telemetry |
| IoT PostgreSQL Storage Stalled | Detects missing PostgreSQL writes |

Alert notifications are delivered to an authenticated HTTP webhook,
which publishes alert events to the MQTT topic `iot/device/alerts`.

The webhook accepts bearer-token authentication. Credentials are
provided through local environment configuration and are not
committed to the repository.

### Verification

The monitoring stack was validated using automated Python tests,
Docker Compose health checks, Prometheus queries, and Grafana
alert evaluations. The webhook was also tested using Grafana's
contact-point test notification.

### Local Access

- Grafana: http://localhost:3001
- Prometheus: http://localhost:9090

The Grafana URL assumes the appropriate VM port forwarding
when accessing the stack from a Windows host.

## MQTT Security and Security Monitoring

### Secure MQTT Communication

The secured deployment uses Mosquitto with:

- MQTT over TLS on port 8883
- Username and password authentication
- Anonymous access disabled
- A locally managed certificate authority (CA)
- Server certificate and hostname verification
- TLS 1.2 or higher
- Certificate rotation and monitoring

Certificate private keys and credentials must not be
committed to the repository.

Start the secured stack using both Compose files:

    docker compose -f compose.yaml -f compose.tls.yaml up -d

The TLS override is required for the secured deployment.

### Security Architecture

The MQTT Security Monitor reads Mosquitto security logs
and exposes Prometheus metrics on port 8001.

The collector detects:

- MQTT authentication failures
- TLS failures
- MQTT connection attempts
- Security log processing errors

Known security event counters are initialized at startup.
This allows Prometheus to establish a zero baseline before
the first security event, provided an initial scrape occurs.

### Security Metrics

| Metric | Description |
| --- | --- |
| iot_mqtt_security_events_total | Security events by event type |
| iot_mqtt_security_last_event_timestamp_seconds | Last security event timestamp |
| iot_mqtt_security_monitor_errors_total | Security log processing errors |
| up | Prometheus scrape availability |

The Prometheus job is mqtt-security-monitor.

### MQTT Security Dashboard

The Grafana security dashboard provides four panels:

- Authentication Failures
- Connection Attempts
- Security Events Rate
- Security Monitor Errors

Dashboard definition:

    docker/grafana/dashboards/mqtt-security.json

### Grafana Alert Rules

| Alert | Condition | Pending |
| --- | --- | --- |
| IoT Consumer Down | Consumer unavailable | 1m |
| IoT Telemetry Missing | Telemetry age > 60s | 30s |
| IoT PostgreSQL Storage Stalled | Last database write age > 60s | 30s |
| IoT MQTT Authentication Failures | Estimated increase >= 3 within 5m | 30s |
| IoT Security Monitor Down | Security monitor scrape unavailable | 30s |
| IoT Security Monitor Errors | Error counter increase > 0 within 5m | 30s |

Evaluation interval: 30 seconds.

Contact point: MQTT IoT Alerts

The exported alert definitions are version-controlled in:

    docker/grafana/alert-rules/iot-alert-rules.yaml

The export does not automatically provision alert rules
or recreate contact-point credentials.

### MQTT Alert Webhook

Grafana sends authenticated HTTP notifications to the
MQTT webhook, which publishes JSON alert payloads to
the topic iot/device/alerts.

The webhook uses:

- MQTT TLS and authentication
- HTTP token authentication
- MQTT QoS 1
- Non-retained alert messages
- HTTP error handling for failed MQTT publication
- Logging of individual alert names and statuses

Both firing and resolved notifications are supported.

### Automated Testing and CI/CD

GitHub Actions provides four validation jobs:

- python-tests
- config-validation
- docker-build
- mqtt-security-integration

The pipeline covers Python tests, dashboard JSON validation,
Docker Compose configuration, container image builds,
and MQTT TLS and authentication integration tests.

Run the local Python test suite:

    device-simulator/.venc/bin/python -m pytest device-simulator/ -q

Latest locally verified results:

- 105 passed
- 8 skipped

The skipped integration tests require a configured test broker.
The CI integration job is designed to provide this environment.

### Security Alert Verification

Verified on December 7, 2026:

| Test | Firing | MQTT Publish | Recovery |
| --- | --- | --- | --- |
| MQTT authentication failures | PASS | PASS | PASS |
| Security monitor unavailable | PASS | PASS | PASS |
| Security monitor processing errors | PASS | PASS | PASS |
| DatasourceNoData | PASS | PASS | PASS |

Successful webhook requests returned HTTP 200.

### Known Limitations

- Exact authentication threshold equality was not tested.
- Exact alert reaction times were not measured.
- Prometheus increase() may return extrapolated values.
- Notification delivery depends on Grafana grouping intervals.
- Independent MQTT subscriber reception was not verified.
- Alert definitions are not automatically provisioned.
- The updated telemetry-missing rule still requires a dedicated failure test.
- Security events generated while the collector is stopped
  may not be replayed after restart.
- The webhook uses the Flask development server in this lab.
- Production deployment requires additional hardening.
