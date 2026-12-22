"""Generate matching local Orca config and HA package; no network access."""
import argparse
import json
import re
import secrets
from pathlib import Path
from urllib.parse import urlsplit

def generate(base_url, topic, directory):
    u = urlsplit(base_url)
    if u.scheme not in ("http", "https") or not u.hostname or u.username or u.password or u.query or u.fragment or u.path not in ("", "/"):
        raise ValueError("Enter the local HA origin, e.g. http://homeassistant.local:8123")
    if not re.fullmatch(r"[A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+)*", topic):
        raise ValueError("Invalid MQTT base topic")
    config = directory / "orca_config.json"
    package = directory / "artisan_orca_metadata.yaml"
    if config.exists() or package.exists():
        raise FileExistsError("Existing files found; move them aside before generating a new matching pair.")
    token = secrets.token_urlsafe(32)
    config.write_text(json.dumps({"webhook_url": base_url.rstrip("/") + "/api/webhook/" + token}, indent=2), encoding="utf-8")
    package.write_text("""# Private local configuration. Do not commit this file.
automation:
  - id: artisan_orca_metadata_relay
    alias: Artisan - Orca print metadata relay
    mode: queued
    max: 5
    triggers:
      - trigger: webhook
        webhook_id: "%s"
        allowed_methods:
          - POST
        local_only: true
    conditions:
      - condition: template
        value_template: >-
          {{ trigger.json is defined and trigger.json is mapping
             and trigger.json.get('source') == 'orca_artisan'
             and trigger.json.get('schema') == 1 }}
    actions:
      - action: mqtt.publish
        data:
          topic: "%s/orca_metadata"
          payload: "{{ trigger.json | to_json }}"
          qos: 1
          retain: false
""" % (token, topic), encoding="utf-8")
    # Best-effort restrictive permissions on POSIX.
    for path in (config, package):
        path.chmod(0o600)
    return config, package

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--ha-url", required=True)
    p.add_argument("--topic", default="snapmaker/artisan")
    a = p.parse_args()
    files = generate(a.ha_url, a.topic, Path(__file__).resolve().parent)
    print("Created " + " and ".join(f.name for f in files) + ". Keep both private.")
