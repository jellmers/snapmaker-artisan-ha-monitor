"""Home Assistant App entrypoint; options are read from Supervisor at runtime."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
import urllib.request


APP = Path(__file__).resolve().parent
sys.path.insert(0, str(APP / "monitor"))
from generate_dashboard import render_dashboard


def discover_mqtt():
    """Retrieve broker service credentials without writing them to the log."""
    token = os.environ.get("SUPERVISOR_TOKEN")
    if not token:
        raise ValueError("Automatic MQTT unavailable: no Supervisor token")
    request = urllib.request.Request("http://supervisor/services/mqtt",
                                     headers={"Authorization": "Bearer " + token})
    try:
        # No external proxy or redirect for a request bearing the App token.
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self, *args, **kwargs):
                return None
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
        with opener.open(request, timeout=5) as response:
            payload = json.loads(response.read(65536))
    except Exception:
        raise ValueError("Automatic MQTT unavailable: install/start a Supervisor MQTT broker, or choose manual mode") from None
    if not isinstance(payload, dict) or payload.get("result") != "ok" or not isinstance(payload.get("data"), dict):
        raise ValueError("Automatic MQTT unavailable: no registered broker service; choose manual mode if using an external broker")
    data = payload["data"]
    if data.get("ssl") is True:
        raise ValueError("This beta supports plaintext MQTT on a trusted LAN only; TLS broker not supported")
    return dict(mqtt_host=data.get("host"), mqtt_port=data.get("port"),
                mqtt_username=data.get("username"), mqtt_password=data.get("password"))


def discover_mqtt_with_retry():
    for attempt in range(3):
        try:
            return discover_mqtt()
        except ValueError as exc:
            if attempt == 2 or "TLS" in str(exc) or "no Supervisor token" in str(exc):
                raise
            print("Waiting for MQTT service discovery...", flush=True)
            time.sleep(5)


def validate_options(options, mqtt_resolver=discover_mqtt):
    if not isinstance(options, dict):
        raise ValueError("Invalid App options")
    # Explicit auto mode ignores legacy saved credentials (including during an upgrade).
    mode = options.get("mqtt_mode", "auto")
    if mode == "auto":
        options = {**options, **mqtt_resolver()}
    elif mode == "manual":
        options = {**options, "mqtt_port": options.get("mqtt_port") or 1883}
    else:
        raise ValueError("Invalid mqtt_mode")
    for key, default in (("create_dashboard", False), ("dashboard_sidebar", True)):
        if type(options.get(key, default)) is not bool:
            raise ValueError("Invalid " + key)
    config = {}
    for key in ("printer_host", "device_name", "device_id", "base_topic", "mqtt_host", "mqtt_username", "mqtt_password"):
        value = options.get(key)
        if not isinstance(value, str) or not value.strip() or any(ord(c) < 32 for c in value):
            raise ValueError(f"Set a valid {key} in App configuration")
        config[key] = value if key == "mqtt_password" else value.strip()
    for key, low, high in (("mqtt_port", 1, 65535), ("auto_light_brightness", 1, 100)):
        value = options.get(key)
        if type(value) is not int or not low <= value <= high:
            raise ValueError(f"Invalid {key}")
        config[key] = value
    enabled = options.get("auto_light_enabled")
    if type(enabled) is not bool:
        raise ValueError("Invalid auto_light_enabled")
    config["auto_light_enabled"] = enabled
    if not re.fullmatch(r"[a-z0-9_]{1,48}", config["device_id"]):
        raise ValueError("Invalid device_id")
    if not re.fullmatch(r"[A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+)*", config["base_topic"]):
        raise ValueError("Invalid base_topic")
    if len(config["device_name"]) > 80:
        raise ValueError("Printer name too long")
    return config


def write_private_json(path, data):
    tmp = path.with_suffix(".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as out:
        json.dump(data, out, indent=2)
    os.chmod(tmp, 0o600)
    tmp.replace(path)


def setup(options, data_dir, config_dir, mqtt_resolver=discover_mqtt):
    config = validate_options(options, mqtt_resolver)
    password = config.pop("mqtt_password")
    path = data_dir / "monitor_config.json"
    lighting = data_dir / "artisan_config.json"
    # App options are authoritative on every restart. Dashboard toggles persist
    # during the run, but are reset to the configured value on next App start.
    write_private_json(path, config)
    write_private_json(lighting, {key: config[key] for key in ("auto_light_enabled", "auto_light_brightness")})
    dashboard = config_dir / "artisan_dashboard.generated.yaml"
    dashboard.write_text(render_dashboard((APP / "dashboard.yaml").read_text(encoding="utf-8"), config["device_name"], config["device_id"]), encoding="utf-8")
    dashboard.chmod(0o644)
    return {
        "SNAPMAKER_MONITOR_CONFIG": str(path),
        "SNAPMAKER_LIGHT_CONFIG": str(lighting),
        "SNAPMAKER_MQTT_PASSWORD": password,
    }


def main():
    os.umask(0o077)
    try:
        options = json.loads(Path("/data/options.json").read_text(encoding="utf-8"))
        env = setup(options, Path("/data"), Path("/config"), discover_mqtt_with_retry)
    except (OSError, ValueError, TypeError) as exc:
        # Avoid printing option values or passwords.
        print("App startup configuration error:", type(exc).__name__, flush=True)
        if type(exc) is ValueError:
            print(str(exc), flush=True)
        return 1
    os.environ.update(env)
    print("MQTT mode:", options.get("mqtt_mode", "auto"), flush=True)
    print("Registering Home Assistant MQTT entities...", flush=True)
    try:
        subprocess.run([sys.executable, "-u", str(APP / "monitor/artisan_discovery.py")], check=True, timeout=120,
                       env={key: value for key, value in os.environ.items() if key != "SUPERVISOR_TOKEN"})
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
        print("MQTT discovery failed. Verify broker, credentials and ACL.", flush=True)
        return 1
    print("Dashboard template generated in App config.", flush=True)
    if options.get("create_dashboard", False):
        # This is optional, non-fatal and only runs after successful MQTT discovery.
        try:
            from dashboard_install import install
            cfg = json.loads(Path(env["SNAPMAKER_MONITOR_CONFIG"]).read_text(encoding="utf-8"))
            install(options, cfg["device_name"], cfg["device_id"],
                    Path("/config/artisan_dashboard.generated.yaml").read_text(encoding="utf-8"))
        except Exception as exc:
            print("Optional dashboard setup failed:", type(exc).__name__, flush=True)
    # Do not pass administrative token to the long-running telemetry process.
    os.environ.pop("SUPERVISOR_TOKEN", None)
    print("Starting monitor...", flush=True)
    os.execv(sys.executable, [sys.executable, "-u", str(APP / "monitor/artisan_mqtt.py")])


if __name__ == "__main__":
    sys.exit(main())
