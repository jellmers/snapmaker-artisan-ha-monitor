"""Create a separate storage dashboard through the documented HA Core proxy.

Opt-in only. Never write .storage directly or update/delete a pre-existing dashboard.
"""
import json
import os
import re
import time

import yaml


class DashboardError(Exception):
    pass


class HA:
    def __init__(self, socket):
        self.socket = socket
        self.next_id = 0

    def receive(self):
        msg = json.loads(self.socket.recv())
        if not isinstance(msg, dict):
            raise DashboardError("Unexpected WebSocket message")
        return msg

    def authenticate(self, token):
        if self.receive().get("type") != "auth_required":
            raise DashboardError("Core authentication handshake unavailable")
        self.socket.send(json.dumps({"type": "auth", "access_token": token}))
        if self.receive().get("type") != "auth_ok":
            raise DashboardError("Core refused App API access")

    def call(self, kind, **kwargs):
        self.next_id += 1
        msg_id = self.next_id
        self.socket.send(json.dumps({"id": msg_id, "type": kind, **kwargs}))
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            response = self.receive()
            if response.get("id") != msg_id:
                continue
            if response.get("type") != "result" or response.get("success") is not True:
                raise DashboardError("Core rejected " + kind)
            return response.get("result")
        raise DashboardError("Core WebSocket request timed out")


def expected_entities():
    """Use exact IDs emitted by the shared discovery engine, without publishing."""
    import artisan_discovery as discovery
    expected = {}
    original = discovery.publish_config

    def capture(component, key, config):
        suffix = re.sub(r"[^a-z0-9]+", "_", config["name"].lower()).strip("_")
        expected[f"{component}.{discovery.DEVICE_ID}_{suffix}"] = (component, f"{discovery.DEVICE_ID}_{key}")

    try:
        discovery.publish_config = capture
        for register in (discovery.register_entities, discovery.register_enclosure_entities,
                         discovery.register_print_info_entities, discovery.register_diagnostic_entities):
            register()
    finally:
        discovery.publish_config = original
    return expected


def dashboard_with_registry(template, device_id, expected, registry):
    """Resolve renamed/collision-suffixed MQTT IDs, including Jinja references."""
    by_identity = {}
    for item in registry:
        if item.get("platform") != "mqtt" or item.get("disabled_by"):
            continue
        entity = item.get("entity_id", "")
        if not re.fullmatch(r"[a-z_]+\.[a-z0-9_]+", entity):
            continue
        by_identity[(entity.split(".")[0], item.get("unique_id"))] = entity
    prefix = "sensor." + device_id + "_"
    # Expand the static template's p ~ 'suffix' expressions before mapping.
    expanded = re.sub(r"p\s*~\s*'([a-z0-9_]+)'", lambda m: "'" + prefix + m[1] + "'", template)
    pattern = re.compile(r"(?:binary_sensor|sensor|switch|light)\." + re.escape(device_id) + r"_[a-z0-9_]+")
    missing = []
    def replace(m):
        assumed = m[0]
        # The unused prefix literal is not an entity reference and has no suffix.
        identity = expected.get(assumed)
        actual = by_identity.get(identity)
        if actual is None:
            missing.append(assumed)
            return assumed
        return actual
    result = pattern.sub(replace, expanded)
    if missing:
        raise DashboardError("Waiting for MQTT entity discovery (" + str(len(set(missing))) + " missing or disabled)")
    return result


def create_if_absent(api, name, device_id, sidebar, template, expected, attempts=5, pause=time.sleep):
    path = "artisan-" + device_id
    def exists():
        dashboards = api.call("lovelace/dashboards/list")
        if not isinstance(dashboards, list):
            raise DashboardError("Unexpected dashboard list")
        return any(d.get("url_path") == path or d.get("title") == name for d in dashboards)
    if exists():
        return "exists"
    for attempt in range(attempts):
        registry = api.call("config/entity_registry/list")
        if not isinstance(registry, list):
            raise DashboardError("Unexpected entity registry")
        try:
            resolved = dashboard_with_registry(template, device_id, expected, registry)
        except DashboardError:
            if attempt + 1 == attempts:
                raise
            pause(2)
        else:
            break
    config = yaml.safe_load(resolved)
    if not isinstance(config, dict) or not isinstance(config.get("views"), list):
        raise DashboardError("Invalid generated dashboard")
    # Recheck immediately before create; a conflicting create is rejected by HA.
    if exists():
        return "exists"
    api.call("lovelace/dashboards/create", url_path=path, title=name,
             icon="mdi:printer-3d", require_admin=False, show_in_sidebar=sidebar)
    try:
        api.call("lovelace/config/save", url_path=path, config=config)
    except Exception:
        # If a save fails, do not delete or overwrite that dashboard on retry.
        raise DashboardError("New dashboard entry may exist but saving cards failed; inspect it before retrying")
    return "created"


def install(options, name, device_id, template):
    if not options.get("create_dashboard", False):
        return
    socket = None
    try:
        import websocket
        token = os.environ.get("SUPERVISOR_TOKEN")
        if not token:
            raise DashboardError("Supervisor token unavailable")
        socket = websocket.create_connection("ws://supervisor/core/websocket", timeout=5,
                                             http_no_proxy=["supervisor"])
        api = HA(socket)
        api.authenticate(token)
        result = create_if_absent(api, name, device_id, options.get("dashboard_sidebar", True),
                                  template, expected_entities())
        print("Dashboard:", "Created new dashboard." if result == "created" else "Matching dashboard already exists; left unchanged.", flush=True)
    except DashboardError as exc:
        print("Dashboard not installed:", str(exc), flush=True)
        print("Use the generated YAML to install manually. Monitoring will continue.", flush=True)
    except Exception as exc:
        # Do not echo network response or token data.
        print("Dashboard installation unavailable:", type(exc).__name__, flush=True)
    finally:
        if socket is not None:
            try:
                socket.close()
            except Exception:
                pass
