"""Read-only Artisan telemetry service."""

import sys
import os
import struct
import time
import socket
import json
import signal
import threading
from collections import deque
from pathlib import Path

sys.path.insert(
    0,
    str(Path(__file__).resolve().parent / "SnapmakerSACP-Python")
)

from main import SACPPacket, read_packet, sacp_connect
from artisan_diagnostics import diagnostics

from settings import CONFIG

IP = CONFIG["printer_host"]
INTERVAL = 2000
PUBLISH_INTERVAL = 5
RECONNECT_DELAY = 10
STALE_TIMEOUT = 15

SUBS = [
    (0x01, 0xA0),
    (0x10, 0xA0),
    (0x14, 0xA0),
    (0xAC, 0xA0),
    (0xAC, 0xA5),
    (0x01, 0xA2),
    (0x15, 0xA0),
    (0xAC, 0xA4)
]

STATUS = {
    0: "Idle",
    1: "Starting",
    2: "Running",
    3: "Pausing",
    4: "Paused",
    5: "Stopping",
    6: "Stopped",
    7: "Finishing",
    8: "Completed",
    9: "Recovering",
    10: "Resuming"
}

stop = False
seq = 10
state = {}
last = {}


def halt(*args):
    global stop
    stop = True


signal.signal(signal.SIGINT, halt)
signal.signal(signal.SIGTERM, halt)


def emit():
    print(json.dumps(state, sort_keys=True), flush=True)


def decode(p):
    k = (p.command_set, p.command_id)

    if k not in SUBS or not p.data or p.data[0]:
        return

    d = p.data[1:]

    if k == (0x01, 0xA0) and len(d) >= 2:

        state.update(
            status_code=d[0],
            status_detail=d[1],
            status=STATUS.get(d[0], "Unknown")
        )

    elif k in [(0x10, 0xA0), (0x14, 0xA0)] and len(d) >= 2:

        size = 17 if k[0] == 0x10 else 7

        if len(d) < 2 + d[1] * size:
            return

        for i in range(d[1]):

            r = d[2+i*size:2+(i+1)*size]

            name = (
                "nozzle_" if size == 17 else "bed_"
            ) + str(r[0])

            state[name + "_temperature"] = (
                struct.unpack_from(
                    "<i", r, 9 if size == 17 else 1
                )[0] / 1000
            )

            state[name + "_target"] = (
                struct.unpack_from(
                    "<i" if size == 17 else "<h",
                    r,
                    13 if size == 17 else 5
                )[0] / (1000 if size == 17 else 1)
            )

    elif k in [(0xAC, 0xA0), (0xAC, 0xA5)] and len(d) >= 4:

        name = (
            "current_line"
            if k[1] == 0xA0
            else "elapsed_seconds"
        )

        state[name] = struct.unpack_from("<I", d)[0]

    elif k == (0x01, 0xA2) and len(d) >= 4:

        if len(d) < 4 + 5 * d[3]:
            return

        for i in range(d[3]):

            axis, value = struct.unpack_from(
                "<Bi", d, 4 + 5 * i
            )

            if axis < 3:
                state["xyz"[axis] + "_mm"] = value / 1000

    elif k == (0xAC, 0xA4) and len(d) >= 5:

        state["work_speed_values_percent"] = list(
            struct.unpack_from("<HH", d, 1)
        )

    elif k == (0x15, 0xA0):

        state["enclosure_raw"] = d.hex(" ")

        if len(d) != 12 or d[0] != 0x07 or d[3] != 3:
            return

        if d[2] > 100 or d[10] not in (0, 1):
            return

        state.update(
            enclosure_module_key=d[0],
            enclosure_status_code=d[1],
            enclosure_light_brightness=d[2],
            enclosure_light_on=bool(d[2]),
            enclosure_door_open=bool(d[10]),
            enclosure_fan_speed=d[11],
            enclosure_fan_on=bool(d[11])
        )

    else:
        return

    last[k] = time.monotonic()


def request(c, k, payload=b"", receiver=1):

    global seq

    seq = (seq + 1) % 65536

    packet = SACPPacket(
        receiver, 0, 0, seq, *k, payload
    )

    c.sendall(packet.encode())

    deadline = time.monotonic() + 5

    while time.monotonic() < deadline:

        p = read_packet(
            c, max(0.1, deadline - time.monotonic())
        )

        if (
            p.sequence,
            p.command_set,
            p.command_id,
            p.attribute
        ) == (seq, *k, 1):

            return p.data

        decode(p)

    raise TimeoutError("No acknowledgement")


# Metadata supplied by Orca via the HA local webhook and MQTT relay.
# No optional SACP queries are sent. The current filename cannot be independently verified.
PRINT_ACTIVE_STATES = {1, 2, 3, 4, 7, 9, 10}
PRINT_IDLE_STATES = {0, 6, 8}
PRINT_METADATA_FIELDS = ("print_filename", "print_total_lines", "print_estimated_seconds")
METADATA_WINDOW = 600
print_job_info = None
metadata_lock = threading.Lock()
metadata_pending = None
metadata_seen = deque(maxlen=64)


def clear_pending_metadata():
    global metadata_pending
    with metadata_lock:
        metadata_pending = None


def queue_print_metadata(value):
    global metadata_pending
    if not isinstance(value, dict) or value.get("source") != "orca_artisan" or value.get("schema") != 1:
        return False
    filename = value.get("filename")
    total = value.get("total_lines")
    estimate = value.get("estimated_seconds")
    stamp = value.get("captured_epoch")
    job_id = value.get("job_id")
    if not isinstance(filename, str) or not filename or len(filename) > 255 or any(ord(ch) < 32 for ch in filename):
        return False
    if type(total) is not int or not 0 < total < 1000000000:
        return False
    if type(estimate) is not int or not 0 < estimate <= 31 * 86400:
        return False
    if type(stamp) is not int or not -60 <= time.time() - stamp <= METADATA_WINDOW:
        return False
    if not isinstance(job_id, str) or len(job_id) != 32 or any(ch not in "0123456789abcdef" for ch in job_id):
        return False
    now = time.monotonic()
    with metadata_lock:
        if job_id in metadata_seen:
            return False
        # Do not replace an active job's metadata or queue a speculative next job during a print.
        if not state.get("available") or state.get("status_code") not in PRINT_IDLE_STATES or now - last.get((0x01, 0xA0), -1e12) > STALE_TIMEOUT:
            return False
        metadata_seen.append(job_id)
        # A later upload attempt supersedes an earlier one while idle.
        metadata_pending = (now + min(METADATA_WINDOW, max(0, METADATA_WINDOW - (time.time() - stamp))), {
            "print_filename": filename,
            "print_total_lines": total,
            "print_estimated_seconds": estimate,
        })
    print(f"ORCA META: Pending {filename} ({total} lines, {estimate}s)", flush=True)
    return True


def pending_metadata(consume=False):
    global metadata_pending
    with metadata_lock:
        value = metadata_pending
        if value is not None and time.monotonic() > value[0]:
            metadata_pending = None
            value = None
        if consume:
            metadata_pending = None
        return value[1] if value is not None else None


class PrintJobInfo:
    def __init__(self):
        self.last_success = None
        self.active = False
        self.status_code = None
        self.job_boundary = 0
        self.previous_elapsed = None
        self.previous_line = None
        self.counters_ready = False
        # Do not bind pending metadata across a lost connection.
        clear_pending_metadata()

    def clear(self):
        self.last_success = None
        self.previous_elapsed = None
        self.previous_line = None
        self.counters_ready = False
        for field in PRINT_METADATA_FIELDS:
            state.pop(field, None)

    def tick(self, c):
        now = time.monotonic()
        code = state.get("status_code")
        sample = last.get((0x01, 0xA0))
        if sample is None or now - sample > STALE_TIMEOUT:
            self.clear()
            self.active = False
            self.status_code = None
            clear_pending_metadata()
            state["print_info_status"] = "Waiting for status"
            return
        active = code in PRINT_ACTIVE_STATES
        if not active:
            if self.active:
                self.clear()
                clear_pending_metadata()
            self.active = False
            self.status_code = code
            state["print_info_status"] = "Orca metadata pending" if pending_metadata() else "No active print"
            return
        if not self.active:
            self.clear()
            self.job_boundary = now
            info = pending_metadata(consume=True) if self.status_code in PRINT_IDLE_STATES else None
            if info:
                state.update(info)
                self.last_success = now
                state["print_info_status"] = "Orca estimate (time matched)"
                print(f"ORCA META: Bound to new print: {info['print_filename']}", flush=True)
            else:
                state["print_info_status"] = "No matching Orca metadata"
            self.active = True
        elif code == 1 and self.status_code not in (1, None):
            self.clear()
            state["print_info_status"] = "New start without matching metadata"
        self.status_code = code
        if self.last_success is None or code == 1:
            return
        # Wait for new-job counters rather than values retained by the printer while idle.
        keys = ((0xAC, 0xA0), (0xAC, 0xA5))
        if any(last.get(key, -1) < self.job_boundary or now - last.get(key, -1) > STALE_TIMEOUT for key in keys):
            return
        line = state.get("current_line")
        elapsed = state.get("elapsed_seconds")
        if type(line) is not int or type(elapsed) is not int:
            return
        if not self.counters_ready:
            if 0 <= elapsed <= 120 and 0 <= line <= state.get("print_total_lines", 0):
                self.counters_ready = True
            else:
                state["print_info_status"] = "Waiting for fresh job counters"
                return
        elif elapsed < self.previous_elapsed or line < self.previous_line:
            self.clear()
            state["print_info_status"] = "Counter reset - estimate cleared"
            return
        self.previous_elapsed = elapsed
        self.previous_line = line
        if line > state.get("print_total_lines", 0):
            self.clear()
            state["print_info_status"] = "Line count mismatch - estimate cleared"
            return
        state["print_info_status"] = "Orca estimate (time matched)"


# Automatic enclosure lighting configuration

CONFIG_PATH = Path(os.environ.get("SNAPMAKER_LIGHT_CONFIG", str(Path(__file__).resolve().parent / "artisan_config.json")))

AUTO_LIGHT_ENABLED = CONFIG.get("auto_light_enabled", False)
AUTO_LIGHT_BRIGHTNESS = CONFIG.get("auto_light_brightness", 100)


def load_config():
    global AUTO_LIGHT_ENABLED, AUTO_LIGHT_BRIGHTNESS

    try:
        config = json.loads(
            CONFIG_PATH.read_text(encoding="utf-8-sig")
        )

        enabled = config["auto_light_enabled"]
        brightness = config["auto_light_brightness"]

        if type(enabled) is not bool:
            raise ValueError("Invalid automatic lighting setting")

        if type(brightness) is not int or not 1 <= brightness <= 100:
            raise ValueError("Invalid automatic lighting brightness")

        AUTO_LIGHT_ENABLED = enabled
        AUTO_LIGHT_BRIGHTNESS = brightness

    except FileNotFoundError:
        AUTO_LIGHT_ENABLED = CONFIG.get("auto_light_enabled", False)
        AUTO_LIGHT_BRIGHTNESS = CONFIG.get("auto_light_brightness", 100)
    except Exception as e:
        AUTO_LIGHT_ENABLED = False
        print("CONFIG: Loading failed:", e, flush=True)


def save_config():
    temp_path = CONFIG_PATH.with_suffix(".json.tmp")

    try:
        temp_path.write_text(
            json.dumps({
                "auto_light_enabled": AUTO_LIGHT_ENABLED,
                "auto_light_brightness": AUTO_LIGHT_BRIGHTNESS
            }, indent=4),
            encoding="utf-8"
        )

        temp_path.replace(CONFIG_PATH)

        print("CONFIG: Settings saved.", flush=True)
        return True

    except Exception as e:
        print("CONFIG: Saving failed:", e, flush=True)
        return False


load_config()


class AutoLighting:

    def __init__(self):
        self.previous_door = None
        self.owned = False
        self.pending = False
        self.pending_since = 0
        self.last_sample = None

    def set_light(self, c, brightness):

        result = request(
            c,
            (0x15, 0x02),
            bytes([0x07, brightness])
        )

        if not result or result[0] != 0:
            print("AUTO LIGHT: Command rejected.", flush=True)
            return False

        print(
            f"AUTO LIGHT: Requested {brightness}%",
            flush=True
        )

        return True

    def update(self, c):

        if not AUTO_LIGHT_ENABLED:
            return

        sample = last.get((0x15, 0xA0))

        if sample is None or time.monotonic() - sample > STALE_TIMEOUT:
            self.previous_door = None
            self.owned = False
            self.pending = False
            return

        if sample == self.last_sample:
            return

        self.last_sample = sample

        door = state.get("enclosure_door_open")
        brightness = state.get("enclosure_light_brightness")

        if door is None or brightness is None:
            return

        if self.previous_door is None:
            self.previous_door = door
            return

        opened = door and not self.previous_door
        closed = not door and self.previous_door

        self.previous_door = door

        if self.pending:

            if brightness == AUTO_LIGHT_BRIGHTNESS:
                self.pending = False
                self.owned = True

            elif time.monotonic() - self.pending_since > 6:
                self.pending = False
                self.owned = False
                print("AUTO LIGHT: State not confirmed.", flush=True)

            elif closed:
                self.pending = False
                self.owned = False
                return

            else:
                return

        if self.owned and brightness != AUTO_LIGHT_BRIGHTNESS:
            self.owned = False
            print("AUTO LIGHT: Manual override detected.", flush=True)

        if opened and brightness == 0:

            print("AUTO LIGHT: Door opened.", flush=True)

            if self.set_light(c, AUTO_LIGHT_BRIGHTNESS):
                self.pending = True
                self.pending_since = time.monotonic()

        elif closed and self.owned:

            self.owned = False

            print("AUTO LIGHT: Door closed.", flush=True)

            self.set_light(c, 0)


# External lighting control queue

control_queue = deque()
control_lock = threading.Lock()
control_active = False

CONTROL_TIMEOUT = 10
CONTROL_QUEUE_LIMIT = 20


def set_control_active(active):

    global control_active

    with control_lock:
        control_active = active
        control_queue.clear()


def queue_control(kind, value):

    if kind == "light":

        if type(value) is not int or not 0 <= value <= 100:
            return False

    elif kind == "auto_light":

        if type(value) is not bool:
            return False

    else:
        return False

    with control_lock:

        if not control_active or stop:
            return False

        if len(control_queue) >= CONTROL_QUEUE_LIMIT:
            return False

        control_queue.append(
            (time.monotonic(), kind, value)
        )

    return True


def process_control(c, auto_lighting):

    global AUTO_LIGHT_ENABLED

    with control_lock:

        if not control_queue:
            return

        queued_at, kind, value = control_queue.popleft()

    now = time.monotonic()

    if now - queued_at > CONTROL_TIMEOUT:
        print("CONTROL: Expired command discarded.", flush=True)
        return

    if kind == "auto_light":

        previous_value = AUTO_LIGHT_ENABLED
        AUTO_LIGHT_ENABLED = value

        if not save_config():
            AUTO_LIGHT_ENABLED = previous_value
            return

        auto_lighting.owned = False
        auto_lighting.pending = False
        auto_lighting.previous_door = None

        state["auto_light_enabled"] = value

        print(
            f"CONTROL: Automatic lighting "
            f"{'enabled' if value else 'disabled'}",
            flush=True
        )

        return

    enclosure_sample = last.get((0x15, 0xA0))
    status_sample = last.get((0x01, 0xA0))

    if (
        enclosure_sample is None
        or status_sample is None
        or now - enclosure_sample > STALE_TIMEOUT
        or now - status_sample > STALE_TIMEOUT
        or state.get("enclosure_module_key") != 7
    ):
        print(
            "CONTROL: Lighting command rejected - stale telemetry.",
            flush=True
        )
        return

    # Manual control takes precedence over door automation.

    auto_lighting.owned = False
    auto_lighting.pending = False

    result = request(
        c,
        (0x15, 0x02),
        bytes([0x07, value])
    )

    auto_lighting.previous_door = state.get(
        "enclosure_door_open"
    )

    if not result or result[0] != 0:
        print("CONTROL: Lighting command rejected.", flush=True)
        return

    print(
        f"CONTROL: Manual lighting requested at {value}%",
        flush=True
    )

    # Actual brightness is confirmed through telemetry.
    # Never assume the requested state has been reached.


def session():

    global print_job_info
    print_job_info = PrintJobInfo()
    diagnostics.attempt()
    c = None
    active = []
    auto_lighting = AutoLighting()
    set_control_active(False)

    state.clear()
    last.clear()

    state["available"] = False
    emit()

    try:

        print("Connecting to Artisan...", flush=True)

        c = sacp_connect(IP, 30)

        diagnostics.set_phase("Subscribing")
        print("Registering subscriptions...", flush=True)

        for k in SUBS:

            if stop:
                return

            result = request(
                c,
                (0x01, 0x00),
                bytes(k) + struct.pack("<H", INTERVAL)
            )

            if result and result[0] == 0:
                active.append(k)

            print(
                "Subscription", k, result.hex(),
                flush=True
            )

        if (0x01, 0xA0) not in active:
            raise RuntimeError(
                "Status subscription rejected"
            )

        diagnostics.set_phase("Waiting for telemetry")
        started = time.monotonic()
        next_emit = started

        set_control_active(True)

        print("Continuous monitoring started.", flush=True)

        while not stop:

            try:
                decode(read_packet(c, 3))

            except socket.timeout:
                pass

            if not stop:
                process_control(c, auto_lighting)
                auto_lighting.update(c)
                print_job_info.tick(c)

            state["auto_light_enabled"] = AUTO_LIGHT_ENABLED

            now = time.monotonic()

            if now - last.get(
                (0x01, 0xA0), started
            ) > STALE_TIMEOUT:

                raise TimeoutError(
                    "Status telemetry stale"
                )

            if not stop and (0x01, 0xA0) in last:
                diagnostics.ready()

            if now >= next_emit:

                state["available"] = (
                    (0x01, 0xA0) in last
                )

                state["stale_subscriptions"] = [
                    "%02x/%02x" % k
                    for k in SUBS
                    if now - last.get(k, started)
                    > STALE_TIMEOUT
                    or k not in active
                ]

                emit()

                next_emit = now + PUBLISH_INTERVAL

    except Exception as error:
        if not stop:
            diagnostics.failure(error)
        raise

    finally:
        if stop:
            diagnostics.stopped()
        set_control_active(False)
        state.clear()
        state["available"] = False
        emit()

        if c is not None:

            print("Removing subscriptions...", flush=True)

            try:

                for k in active:

                    try:
                        request(
                            c, (0x01, 0x01), bytes(k)
                        )

                    except Exception as e:
                        print(
                            "Unsubscribe warning:", e,
                            flush=True
                        )

                try:

                    result = request(
                        c, (0x01, 0x06), receiver=2
                    )

                    print(
                        "Disconnect response:",
                        result.hex(),
                        flush=True
                    )

                except EOFError as e:
                    if "after 0/4 bytes" in str(e):
                        print("Artisan closed remote connection.", flush=True)
                    else:
                        print("Disconnect warning:", e, flush=True)
                except Exception as e:
                    print("Disconnect warning:", e, flush=True)

            finally:

                c.close()

                print("Connection closed.", flush=True)


if __name__ == "__main__":

    while not stop:

        try:
            session()

        except Exception as e:

            print(
                type(e).__name__, str(e),
                flush=True
            )

        if not stop:

            print(
                f"Reconnecting in {RECONNECT_DELAY} seconds...",
                flush=True
            )

        for _ in range(RECONNECT_DELAY):

            if stop:
                break

            time.sleep(1)

    print("Monitoring service stopped.", flush=True)



