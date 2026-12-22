"""Vendor the shared, explicitly allowlisted monitor files into the App build context."""
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
files = [
    "monitor/settings.py", "monitor/artisan_service.py", "monitor/artisan_mqtt.py",
    "monitor/artisan_discovery.py", "monitor/artisan_diagnostics.py", "monitor/generate_dashboard.py",
    "monitor/SnapmakerSACP-Python/main.py", "monitor/SnapmakerSACP-Python/LICENSE",
    "monitor/SnapmakerSACP-Python/README.md", "requirements.txt", "LICENSE",
]
for name in files:
    dest = ROOT / "artisan_monitor" / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(ROOT / name, dest)
shutil.copyfile(ROOT / "homeassistant/dashboard.yaml", ROOT / "artisan_monitor/dashboard.yaml")
