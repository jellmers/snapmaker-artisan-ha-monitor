"""Generate a native HA dashboard using the configured display name and entity prefix."""
import argparse
import json
import re
from pathlib import Path


def render_dashboard(template, name, device_id):
    if not re.fullmatch(r"[a-z0-9_]{1,48}", device_id):
        raise ValueError("Invalid device_id")
    if not isinstance(name, str) or not name.strip() or len(name) > 80 or any(ord(c) < 32 for c in name):
        raise ValueError("Invalid device_name")
    # JSON quoted strings are compatible with YAML and Jinja string literals.
    quoted = json.dumps(name, ensure_ascii=False)
    result = template.replace("snapmaker_artisan_", device_id + "_")
    result = result.replace("title: Snapmaker Artisan\n", "title: " + quoted + "\n", 1)
    return result.replace("# Snapmaker Artisan", "# {{ " + quoted + " | e }}", 1)


def main():
    from settings import CONFIG
    parser = argparse.ArgumentParser()
    parser.add_argument("--template", type=Path, default=Path(__file__).resolve().parents[1] / "homeassistant/dashboard.yaml")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit("Output already exists; choose a new filename.")
    args.output.write_text(render_dashboard(args.template.read_text(encoding="utf-8"), CONFIG["device_name"], CONFIG["device_id"]), encoding="utf-8")
    print("Dashboard generated:", args.output)


if __name__ == "__main__":
    main()
