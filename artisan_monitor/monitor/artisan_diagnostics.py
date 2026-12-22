"""Thread-safe connection diagnostics; no printer commands."""
import json
import threading
import time
from datetime import datetime, timezone


def utc():
    return datetime.now(timezone.utc).isoformat()


class ConnectionDiagnostics:
    def __init__(self):
        self.lock = threading.RLock()
        self.started = time.monotonic()
        self.ready_since = None
        self.outage_since = None
        self.phase = "Starting"
        self.data = dict.fromkeys((
            "connection_attempts", "successful_connections", "reconnections",
            "unexpected_disconnections", "failed_session_attempts",
            "stale_timeouts", "mqtt_connections", "mqtt_reconnections",
            "mqtt_disconnections", "mqtt_connection_failures"
        ), 0)
        self.data.update(service_started_at=utc(), last_connected_at=None,
                         last_failure_at=None, last_error="None",
                         last_failure_phase="None", last_outage_seconds=None,
                         last_mqtt_error="None", mqtt_status="Starting")

    def event(self, name):
        try:
            print("DIAGNOSTICS: " + json.dumps({"event": name, **self.snapshot()}),
                  flush=True)
        except OSError:
            pass

    def attempt(self):
        with self.lock:
            self.data["connection_attempts"] += 1
            self.phase = "Connecting"
            self.event("printer_attempt")

    def set_phase(self, phase):
        with self.lock:
            self.phase = phase

    def ready(self):
        with self.lock:
            if self.ready_since is not None:
                return
            now = time.monotonic()
            if self.data["successful_connections"]:
                self.data["reconnections"] += 1
            self.data["successful_connections"] += 1
            self.data["last_connected_at"] = utc()
            if self.outage_since is not None:
                self.data["last_outage_seconds"] = round(now - self.outage_since, 1)
                self.outage_since = None
            self.ready_since = now
            self.phase = "Connected"
            self.event("printer_connected")

    def failure(self, error):
        with self.lock:
            self.data["last_failure_phase"] = self.phase
            if self.ready_since is not None:
                self.data["unexpected_disconnections"] += 1
                self.outage_since = time.monotonic()
            else:
                self.data["failed_session_attempts"] += 1
            if isinstance(error, TimeoutError) and str(error) == "Status telemetry stale":
                self.data["stale_timeouts"] += 1
            self.ready_since = None
            self.phase = "Offline"
            self.data["last_failure_at"] = utc()
            self.data["last_error"] = (type(error).__name__ + ": " + str(error))[:240]
            self.event("printer_failure")

    def stopped(self):
        with self.lock:
            self.ready_since = None
            self.phase = "Stopped"

    def mqtt_up(self):
        with self.lock:
            if self.data["mqtt_connections"]:
                self.data["mqtt_reconnections"] += 1
            self.data["mqtt_connections"] += 1
            self.data["mqtt_status"] = "Connected"
            self.event("mqtt_connected")

    def mqtt_down(self, reason):
        with self.lock:
            if self.data["mqtt_status"] == "Connected":
                self.data["mqtt_disconnections"] += 1
            self.data["mqtt_status"] = "Offline"
            self.data["last_mqtt_error"] = str(reason)[:240]
            self.event("mqtt_disconnected")

    def mqtt_failed(self, reason):
        with self.lock:
            self.data["mqtt_connection_failures"] += 1
            self.data["mqtt_status"] = "Offline"
            self.data["last_mqtt_error"] = str(reason)[:240]
            self.event("mqtt_connection_failed")

    def snapshot(self):
        with self.lock:
            now = time.monotonic()
            return dict(self.data, connection_phase=self.phase,
                        service_uptime_seconds=int(now - self.started),
                        connection_uptime_seconds=(int(now - self.ready_since)
                                                   if self.ready_since is not None else 0),
                        current_outage_seconds=(int(now - self.outage_since)
                                                if self.outage_since is not None else 0))


diagnostics = ConnectionDiagnostics()
