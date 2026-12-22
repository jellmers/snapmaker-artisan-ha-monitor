"""Load local monitor settings; credentials are intentionally separate."""
import json
import os
import re
from pathlib import Path

PATH = Path(os.environ.get("SNAPMAKER_MONITOR_CONFIG", str(Path(__file__).resolve().with_name("monitor_config.json"))))

def load_config(path=PATH):
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise SystemExit("Copy monitor_config.example.json to monitor_config.json and configure it.")
    for key in ("printer_host", "mqtt_host", "mqtt_username", "device_name"):
        if not isinstance(data.get(key), str) or not data[key].strip() or data[key].startswith("REPLACE_"):
            raise ValueError(f"Configure {key} in monitor_config.json")
    if type(data.get("mqtt_port")) is not int or not 1 <= data["mqtt_port"] <= 65535:
        raise ValueError("Invalid mqtt_port")
    if not re.fullmatch(r"[a-z0-9_]{1,48}", data.get("device_id", "")):
        raise ValueError("device_id must contain lowercase ASCII letters, digits or underscores")
    if not re.fullmatch(r"[A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+)*", data.get("base_topic", "")):
        raise ValueError("Invalid base_topic")
    if len(data["device_name"]) > 80 or any(ord(c) < 32 for c in data["device_name"]):
        raise ValueError("Invalid device_name")
    if type(data.get("auto_light_enabled", False)) is not bool:
        raise ValueError("Invalid auto_light_enabled")
    brightness = data.get("auto_light_brightness", 100)
    if type(brightness) is not int or not 1 <= brightness <= 100:
        raise ValueError("Invalid auto_light_brightness")
    return data

CONFIG = load_config()
