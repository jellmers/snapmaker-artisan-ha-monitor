"""Snapmaker Artisan MQTT monitoring and lighting service."""

import os
import json
import time
import getpass
import threading
from datetime import datetime, timezone, timedelta

import paho.mqtt.client as mqtt
import artisan_service as artisan
from artisan_diagnostics import diagnostics


# MQTT configuration
from settings import CONFIG

MQTT_HOST = CONFIG["mqtt_host"]
MQTT_PORT = CONFIG["mqtt_port"]
MQTT_USER = CONFIG["mqtt_username"]
MQTT_CLIENT_ID = CONFIG["device_id"] + "_monitor"

BASE_TOPIC = CONFIG["base_topic"]
STATE_TOPIC = BASE_TOPIC + "/state"
AVAILABILITY_TOPIC = BASE_TOPIC + "/availability"
SERVICE_TOPIC = BASE_TOPIC + "/service"
ORCA_METADATA_TOPIC = BASE_TOPIC + "/orca_metadata"

LIGHT_COMMAND_TOPIC = BASE_TOPIC + "/light/set"
AUTO_LIGHT_COMMAND_TOPIC = BASE_TOPIC + "/auto_light/set"
AUTO_LIGHT_STATE_TOPIC = BASE_TOPIC + "/auto_light/state"
ENCLOSURE_AVAILABILITY_TOPIC = BASE_TOPIC + "/enclosure/availability"

mqtt_connected = threading.Event()
publish_lock = threading.Lock()
diagnostics_stop = threading.Event()
DIAGNOSTICS_TOPIC = BASE_TOPIC + "/diagnostics"


# Telemetry fields belonging to each SACP subscription
SUBSCRIPTION_FIELDS = {
    "01/a0": [
        "status",
        "status_code",
        "status_detail"
    ],
    "10/a0": [
        "nozzle_0_temperature",
        "nozzle_0_target",
        "nozzle_1_temperature",
        "nozzle_1_target"
    ],
    "14/a0": [
        "bed_0_temperature",
        "bed_0_target",
        "bed_1_temperature",
        "bed_1_target"
    ],
    "ac/a0": ["current_line"],
    "ac/a5": ["elapsed_seconds"],
    "01/a2": ["x_mm", "y_mm", "z_mm"],
    "15/a0": [
        "enclosure_raw",
        "enclosure_module_key",
        "enclosure_status_code",
        "enclosure_door_open",
        "enclosure_light_on",
        "enclosure_light_brightness",
        "enclosure_fan_on",
        "enclosure_fan_speed"
    ],
    "ac/a4": ["work_speed_values_percent"]
}


def log(message):
    try:
        print(message, flush=True)
    except OSError:
        pass


def on_connect(client, userdata, flags, reason_code, properties):
    if reason_code != 0:
        diagnostics.mqtt_failed(reason_code)
        log(f"MQTT connection rejected: {reason_code}")
        return

    with publish_lock:
        client.publish(
            AVAILABILITY_TOPIC,
            "offline",
            qos=1,
            retain=True
        )

        client.publish(
            SERVICE_TOPIC,
            "online",
            qos=1,
            retain=True
        )

        client.publish(
            ENCLOSURE_AVAILABILITY_TOPIC,
            "offline",
            qos=1,
            retain=True
        )

        client.subscribe([
            (LIGHT_COMMAND_TOPIC, 0),
            (AUTO_LIGHT_COMMAND_TOPIC, 0),
            (ORCA_METADATA_TOPIC, 1)
        ])

        mqtt_connected.set()

    diagnostics.mqtt_up()
    log("MQTT connected to Home Assistant.")


def on_disconnect(
    client, userdata, disconnect_flags,
    reason_code, properties
):
    mqtt_connected.clear()
    if not diagnostics_stop.is_set() and not artisan.stop:
        diagnostics.mqtt_down(reason_code)
    log(f"MQTT disconnected: {reason_code}")


def on_connect_fail(client, userdata):
    if not diagnostics_stop.is_set() and not artisan.stop:
        diagnostics.mqtt_failed("TCP connection to broker failed")


def publish_diagnostics_loop():
    while not diagnostics_stop.is_set():
        try:
            if mqtt_connected.is_set():
                client.publish(
                    DIAGNOSTICS_TOPIC,
                    json.dumps(diagnostics.snapshot(), allow_nan=False),
                    qos=0, retain=False
                )
        except Exception as error:
            log(f"Diagnostics publication warning: {error}")
        diagnostics_stop.wait(5)


def on_message(client, userdata, message):

    if message.retain:
        log("CONTROL: Retained command ignored.")
        return

    try:

        payload = message.payload.decode("utf-8").strip()

        if message.topic == ORCA_METADATA_TOPIC:
            accepted = artisan.queue_print_metadata(json.loads(payload))
            if not accepted:
                log("ORCA META: Metadata rejected (invalid, duplicate, stale or printer busy).")
            return

        if message.topic == LIGHT_COMMAND_TOPIC:

            value = json.loads(payload)

            if not isinstance(value, dict):
                raise ValueError("Expected JSON object")

            command = value.get("state", "").upper()

            if command == "OFF":
                brightness = 0

            elif command == "ON":
                brightness = value.get("brightness", 100)

            elif "brightness" in value:
                brightness = value["brightness"]

            else:
                raise ValueError("Invalid lighting command")

            if type(brightness) is not int:
                raise ValueError("Invalid brightness type")

            if not 0 <= brightness <= 100:
                raise ValueError("Brightness must be 0-100")

            accepted = artisan.queue_control(
                "light", brightness
            )

        elif message.topic == AUTO_LIGHT_COMMAND_TOPIC:

            if payload.upper() not in ("ON", "OFF"):
                raise ValueError("Expected ON or OFF")

            accepted = artisan.queue_control(
                "auto_light",
                payload.upper() == "ON"
            )

        else:
            return

        if accepted:
            log(f"CONTROL: Queued {message.topic}: {payload}")
        else:
            log("CONTROL: Command not accepted.")

    except Exception as error:
        log(f"CONTROL: Invalid command: {error}")


def prepare_state():
    """Prepare a clean MQTT snapshot without altering SACP data."""

    data = dict(artisan.state)

    if not data.get("available", False):
        return {
            "available": False,
            "status": "Offline"
        }

    # Remove stale telemetry from the published snapshot.
    for subscription in data.get("stale_subscriptions", []):
        for field in SUBSCRIPTION_FIELDS.get(
            subscription.lower(), []
        ):
            data.pop(field, None)

    # The printer retains previous-job counters when idle.
    if data.get("status_code") == 0:
        data["current_line"] = None
        data["elapsed_seconds"] = None

    # Derive job progress only from validated metadata and fresh counters.
    for field in ("print_progress", "remaining_hours", "estimated_duration_hours", "estimated_completion"):
        data[field] = None
    if data.get("status_code") not in artisan.PRINT_ACTIVE_STATES:
        for field in artisan.PRINT_METADATA_FIELDS:
            data.pop(field, None)
        return data

    estimate = data.get("print_estimated_seconds")
    if isinstance(estimate, int) and estimate > 0:
        data["estimated_duration_hours"] = round(estimate / 3600, 4)
    total = data.get("print_total_lines")
    line = data.get("current_line")
    elapsed = data.get("elapsed_seconds")
    tracker = artisan.print_job_info
    if tracker is None or tracker.last_success is None or not tracker.counters_ready or data.get("status_code") == 1:
        return data
    if any(artisan.last.get(key, -1) < tracker.job_boundary for key in ((0xAC, 0xA0), (0xAC, 0xA5))):
        return data
    if not (isinstance(total, int) and total > 0 and isinstance(line, int) and 0 <= line <= total):
        return data
    p = line / total
    data["print_progress"] = round(p * 100, 2)
    if not (isinstance(elapsed, int) and elapsed >= 0 and isinstance(estimate, int) and estimate > 0):
        return data
    # Formula used by the Artisan screen (progress fraction, elapsed and original ETA in seconds).
    remaining = max(0, int((1 - p) * elapsed + (1 - p) ** 2 * estimate))
    data["remaining_hours"] = round(remaining / 3600, 4)
    if data.get("status_code") in (2, 10):
        data["estimated_completion"] = (datetime.now(timezone.utc) + timedelta(seconds=remaining)).isoformat(timespec="seconds")

    return data


def publish_telemetry():
    """Replacement for the existing service's emit function."""

    try:
        data = prepare_state()
        payload = json.dumps(data, sort_keys=True)

        log(payload)

        with publish_lock:
            if not mqtt_connected.is_set():
                return

            available = data.get("available", False)

            enclosure_available = (
                available
                and "enclosure_light_brightness" in data
                and "enclosure_door_open" in data
            )

            if not enclosure_available:
                client.publish(
                    ENCLOSURE_AVAILABILITY_TOPIC,
                    "offline",
                    qos=1,
                    retain=True
                )

            client.publish(
                AUTO_LIGHT_STATE_TOPIC,
                "ON" if artisan.AUTO_LIGHT_ENABLED else "OFF",
                qos=1,
                retain=True
            )

            if not available:
                client.publish(
                    AVAILABILITY_TOPIC,
                    "offline",
                    qos=1,
                    retain=True
                )

            client.publish(
                STATE_TOPIC,
                payload,
                qos=0,
                retain=True
            )

            if enclosure_available:
                client.publish(
                    ENCLOSURE_AVAILABILITY_TOPIC,
                    "online",
                    qos=1,
                    retain=True
                )

            if available:
                client.publish(
                    AVAILABILITY_TOPIC,
                    "online",
                    qos=1,
                    retain=True
                )

    except Exception as error:
        # MQTT failure must never interrupt SACP cleanup.
        log(f"MQTT publication warning: {error}")


def shutdown_mqtt():
    """Publish offline availability before clean shutdown."""

    if client.is_connected():
        for topic in (
            ENCLOSURE_AVAILABILITY_TOPIC,
            AVAILABILITY_TOPIC,
            SERVICE_TOPIC
        ):
            try:
                result = client.publish(
                    topic,
                    "offline",
                    qos=1,
                    retain=True
                )

                result.wait_for_publish(timeout=3)

            except Exception as error:
                log(f"MQTT shutdown warning: {error}")

    client.disconnect()
    client.loop_stop()


if __name__ == "__main__":

    password = os.environ.get("SNAPMAKER_MQTT_PASSWORD")

    if not password:
        password = getpass.getpass("Enter MQTT password: ")

    client = mqtt.Client(
        mqtt.CallbackAPIVersion.VERSION2,
        client_id=MQTT_CLIENT_ID
    )

    client.username_pw_set(MQTT_USER, password)

    client.will_set(
        SERVICE_TOPIC,
        payload="offline",
        qos=1,
        retain=True
    )

    client.on_connect = on_connect
    client.on_disconnect = on_disconnect
    client.on_connect_fail = on_connect_fail
    client.on_message = on_message

    client.reconnect_delay_set(
        min_delay=2,
        max_delay=60
    )

    # Replace only the output function.
    # All existing SACP communication remains unchanged.
    artisan.emit = publish_telemetry
    diagnostics_thread = threading.Thread(
        target=publish_diagnostics_loop, daemon=True, name="artisan-diagnostics"
    )

    try:
        log("Connecting to MQTT broker...")

        client.connect_async(MQTT_HOST, MQTT_PORT, 30)
        client.loop_start()
        diagnostics_thread.start()

        if not mqtt_connected.wait(timeout=15):
            log(
                "MQTT unavailable - continuing local monitoring."
            )

        while not artisan.stop:

            try:
                artisan.session()

            except Exception as error:
                log(
                    f"{type(error).__name__}: {error}"
                )

            if not artisan.stop:
                log(
                    "Reconnecting to Artisan in "
                    f"{artisan.RECONNECT_DELAY} seconds..."
                )

            for _ in range(artisan.RECONNECT_DELAY):
                if artisan.stop:
                    break

                time.sleep(1)

    except Exception as error:
        log(f"Service error: {error}")
        raise

    finally:
        diagnostics_stop.set()
        if diagnostics_thread.is_alive():
            diagnostics_thread.join(timeout=5)
        shutdown_mqtt()
        log("Artisan MQTT monitoring service stopped.")

