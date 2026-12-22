"""Register Snapmaker Artisan entities with Home Assistant."""

import json
import re
import getpass
import os
import paho.mqtt.client as mqtt

from settings import CONFIG

MQTT_HOST = CONFIG["mqtt_host"]
MQTT_PORT = CONFIG["mqtt_port"]
MQTT_USER = CONFIG["mqtt_username"]

BASE = CONFIG["base_topic"]
DEVICE_ID = CONFIG["device_id"]

DEVICE = {
    "identifiers": [DEVICE_ID],
    "name": CONFIG["device_name"],
    "manufacturer": "Snapmaker",
    "model": "Artisan"
}

AVAILABILITY = [
    {"topic": BASE + "/service"},
    {"topic": BASE + "/availability"}
]

client = None


def publish_config(component, key, config):

    config.update({
        "unique_id": f"{DEVICE_ID}_{key}",
        "default_entity_id": f"{component}.{DEVICE_ID}_" + re.sub(r"[^a-z0-9]+", "_", config["name"].lower()).strip("_"),
        "device": DEVICE
    })

    topic = (
        f"homeassistant/{component}/"
        f"{DEVICE_ID}/{key}/config"
    )

    result = client.publish(
        topic,
        json.dumps(config),
        qos=1,
        retain=True
    )

    result.wait_for_publish(timeout=10)

    if not result.is_published():
        raise RuntimeError(f"Publication failed: {key}")

    print(f"Registered: {config['name']}", flush=True)


def sensor(key, name, icon, template=None,
           unit=None, device_class=None,
           state_class=None, diagnostic=False,
           precision=None):

    config = {
        "name": name,
        "icon": icon,
        "state_topic": BASE + "/state",
        "value_template": template or (
            "{{ value_json.get('" + key + "') }}"
        ),
        "availability": AVAILABILITY,
        "availability_mode": "all",
        "expire_after": 30
    }

    if unit is not None:
        config["unit_of_measurement"] = unit

    if device_class:
        config["device_class"] = device_class

    if state_class:
        config["state_class"] = state_class

    if diagnostic:
        config["entity_category"] = "diagnostic"

    if precision is not None:
        config["suggested_display_precision"] = precision

    publish_config("sensor", key, config)


def connectivity(key, name, topic, availability=None):

    config = {
        "name": name,
        "device_class": "connectivity",
        "state_topic": topic,
        "payload_on": "online",
        "payload_off": "offline",
        "entity_category": "diagnostic"
    }

    if availability:
        config["availability"] = availability

    publish_config("binary_sensor", key, config)


def register_print_info_entities():
    sensor("print_filename", "Current print filename", "mdi:file-document-outline")
    sensor("print_total_lines", "Total G-code lines", "mdi:code-braces")
    sensor("print_progress", "Print progress", "mdi:progress-clock", unit="%", precision=1)
    sensor("remaining_hours", "Remaining print time", "mdi:timer-sand", unit="h", device_class="duration", precision=2)
    sensor("estimated_duration_hours", "Original estimated duration", "mdi:timer-outline", unit="h", device_class="duration", precision=2)
    sensor("estimated_completion", "Estimated completion", "mdi:clock-end", device_class="timestamp")
    sensor("print_info_status", "Print information status", "mdi:information-outline", diagnostic=True)


def register_entities():

    connectivity(
        "service",
        "Monitoring service",
        BASE + "/service"
    )

    connectivity(
        "connection",
        "Printer connection",
        BASE + "/availability",
        [{"topic": BASE + "/service"}]
    )

    sensor(
        "status",
        "Printer status",
        "mdi:printer-3d"
    )

    sensor(
        "status_code",
        "Printer status code",
        "mdi:numeric",
        diagnostic=True
    )

    sensor(
        "status_detail",
        "Printer status detail",
        "mdi:information-outline",
        diagnostic=True
    )

    heaters = [
        ("nozzle_0", "Left nozzle"),
        ("nozzle_1", "Right nozzle"),
        ("bed_0", "Bed zone 0"),
        ("bed_1", "Bed zone 1")
    ]

    for key, name in heaters:

        sensor(
            key + "_temperature",
            name + " temperature",
            "mdi:thermometer",
            unit="°C",
            device_class="temperature",
            state_class="measurement",
            precision=1
        )

        sensor(
            key + "_target",
            name + " target",
            "mdi:thermometer-check",
            unit="°C",
            device_class="temperature",
            precision=0
        )

    sensor(
        "elapsed_seconds",
        "Elapsed print time",
        "mdi:timer-outline",
        unit="s",
        device_class="duration"
    )

    sensor(
        "current_line",
        "Current G-code line",
        "mdi:code-braces"
    )

    for axis in "xyz":

        sensor(
            axis + "_mm",
            axis.upper() + " position",
            "mdi:axis-arrow",
            unit="mm",
            precision=2
        )

    for index in range(2):

        sensor(
            f"work_speed_{index + 1}",
            f"Work speed {index + 1}",
            "mdi:speedometer",
            template=(
                "{% set v = value_json.get("
                "'work_speed_values_percent', []) %}"
                "{{ v[" + str(index) + "] "
                "if v | length > " + str(index) +
                " else none }}"
            ),
            unit="%"
        )

    sensor(
        "stale_subscriptions",
        "Stale subscriptions",
        "mdi:alert-circle-outline",
        template=(
            "{{ value_json.get("
            "'stale_subscriptions', []) | length }}"
        ),
        diagnostic=True
    )

    sensor(
        "enclosure_raw",
        "Enclosure data",
        "mdi:code-braces",
        diagnostic=True
    )




# Enclosure-specific availability

ENCLOSURE_AVAILABILITY = AVAILABILITY + [
    {"topic": BASE + "/enclosure/availability"}
]


def register_enclosure_entities():

    publish_config(
        "binary_sensor",
        "enclosure_door",
        {
            "name": "Enclosure door",
            "device_class": "door",
            "state_topic": BASE + "/state",
            "value_template": (
                "{{ 'ON' if "
                "value_json.get('enclosure_door_open') "
                "else 'OFF' }}"
            ),
            "payload_on": "ON",
            "payload_off": "OFF",
            "availability": ENCLOSURE_AVAILABILITY,
            "availability_mode": "all"
        }
    )

    publish_config(
        "binary_sensor",
        "enclosure_fan",
        {
            "name": "Extraction fan",
            "icon": "mdi:fan",
            "device_class": "running",
            "state_topic": BASE + "/state",
            "value_template": (
                "{{ 'ON' if "
                "value_json.get('enclosure_fan_on') "
                "else 'OFF' }}"
            ),
            "payload_on": "ON",
            "payload_off": "OFF",
            "availability": ENCLOSURE_AVAILABILITY,
            "availability_mode": "all"
        }
    )

    publish_config(
        "sensor",
        "enclosure_fan_speed",
        {
            "name": "Extraction fan speed",
            "icon": "mdi:fan",
            "state_topic": BASE + "/state",
            "value_template": (
                "{{ value_json.get('enclosure_fan_speed') }}"
            ),
            "unit_of_measurement": "%",
            "state_class": "measurement",
            "availability": ENCLOSURE_AVAILABILITY,
            "availability_mode": "all",
            "expire_after": 30
        }
    )

    publish_config(
        "light",
        "enclosure_light",
        {
            "name": "Enclosure light",
            "icon": "mdi:led-strip-variant",
            "schema": "template",
            "command_topic": BASE + "/light/set",
            "state_topic": BASE + "/state",
            "command_on_template": (
                '{"state":"ON","brightness":'
                '{{ ((brightness | default(255) | int(255))'
                ' * 100 / 255) | round(0) | int }}}'
            ),
            "command_off_template": '{"state":"OFF"}',
            "state_template": (
                "{{ 'on' if "
                "value_json.get('enclosure_light_on') "
                "else 'off' }}"
            ),
            "brightness_template": (
                "{{ (value_json.get("
                "'enclosure_light_brightness', 0)"
                " | int(0) * 255 / 100)"
                " | round(0) | int }}"
            ),
            "availability": ENCLOSURE_AVAILABILITY,
            "availability_mode": "all",
            "optimistic": False,
            "retain": False,
            "qos": 0
        }
    )

    publish_config(
        "switch",
        "auto_light",
        {
            "name": "Automatic door lighting",
            "icon": "mdi:lightbulb-auto",
            "command_topic": BASE + "/auto_light/set",
            "state_topic": BASE + "/auto_light/state",
            "payload_on": "ON",
            "payload_off": "OFF",
            "state_on": "ON",
            "state_off": "OFF",
            "availability": ENCLOSURE_AVAILABILITY,
            "availability_mode": "all",
            "optimistic": False,
            "retain": False,
            "qos": 0
        }
    )


def register_diagnostic_entities():
    fields = [('connection_attempts', 'Connection attempts', 'counter'), ('successful_connections', 'Successful connections', 'counter'), ('reconnections', 'Printer reconnections', 'counter'), ('unexpected_disconnections', 'Unexpected printer disconnections', 'counter'), ('failed_session_attempts', 'Failed printer session attempts', 'counter'), ('stale_timeouts', 'Stale telemetry timeouts', 'counter'), ('mqtt_connections', 'MQTT successful connections', 'counter'), ('mqtt_reconnections', 'MQTT reconnections', 'counter'), ('mqtt_disconnections', 'MQTT disconnections', 'counter'), ('mqtt_connection_failures', 'MQTT connection failures', 'counter'), ('service_started_at', 'Diagnostics started', 'timestamp'), ('last_connected_at', 'Last printer connection', 'timestamp'), ('last_failure_at', 'Last printer failure', 'timestamp'), ('last_error', 'Last printer error', 'text'), ('last_failure_phase', 'Last printer failure phase', 'text'), ('last_outage_seconds', 'Last printer outage', 'duration'), ('last_mqtt_error', 'Last MQTT error', 'text'), ('mqtt_status', 'MQTT connection status', 'text'), ('connection_phase', 'Printer connection phase', 'text'), ('service_uptime_seconds', 'Monitoring service uptime', 'duration'), ('connection_uptime_seconds', 'Printer connection uptime', 'duration'), ('current_outage_seconds', 'Current printer outage', 'duration')]
    for key, name, kind in fields:
        config = {
            "name": name,
            "state_topic": BASE + "/diagnostics",
            "value_template": "{{ value_json.get('" + key + "') }}",
            "availability": [{"topic": BASE + "/service"}],
            "expire_after": 30,
            "entity_category": "diagnostic",
            "icon": "mdi:information-outline"
        }
        if kind == "counter":
            config.update(state_class="total_increasing", icon="mdi:counter")
        elif kind == "timestamp":
            config.update(device_class="timestamp", icon="mdi:clock-outline")
        elif kind == "duration":
            config.update(device_class="duration", unit_of_measurement="s",
                          icon="mdi:timer-outline")
        publish_config("sensor", "diag_" + key, config)


if __name__ == "__main__":

    import threading

    connected = threading.Event()
    connection_result = []

    def on_connect(
        client, userdata, flags,
        reason_code, properties
    ):
        connection_result.append(reason_code)
        connected.set()

    password = os.environ.get("SNAPMAKER_MQTT_PASSWORD") or getpass.getpass("Enter MQTT password: ")
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=DEVICE_ID + "_discovery")
    client.username_pw_set(MQTT_USER, password)
    client.on_connect = on_connect

    try:
        client.connect(MQTT_HOST, MQTT_PORT, 30)
        client.loop_start()

        if not connected.wait(timeout=10):
            raise RuntimeError("MQTT connection timed out")

        if connection_result[0] != 0:
            raise RuntimeError(
                str(connection_result[0])
            )

        print("Connected to MQTT broker.")
        print("Registering Home Assistant entities...")

        import sys
        if "--print-info-only" in sys.argv:
            register_print_info_entities()
        else:
            if "--diagnostics-only" not in sys.argv:
                register_entities()
                register_enclosure_entities()
                register_print_info_entities()
            register_diagnostic_entities()

        print("")
        print("Discovery complete.")
        print("Device: " + CONFIG["device_name"])

    finally:
        client.disconnect()
        client.loop_stop()

