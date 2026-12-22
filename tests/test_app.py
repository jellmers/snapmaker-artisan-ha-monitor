"""Offline App setup and packaging tests (no Docker or network)."""
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import unittest
import importlib.util

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "artisan_monitor"
spec = importlib.util.spec_from_file_location("app_bootstrap", APP / "bootstrap.py")
bootstrap = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bootstrap)


class AppTests(unittest.TestCase):
    def options(self):
        return dict(printer_host="192.0.2.9", device_name="Workshop's Printer",
                    device_id="workshop_printer", base_topic="workshop/artisan",
                    mqtt_host="core-mosquitto", mqtt_port=1883, mqtt_username="monitor",
                    mqtt_password="test-only-password", auto_light_enabled=True,
                    auto_light_brightness=65)

    def test_setup(self):
        with tempfile.TemporaryDirectory() as d:
            directory = Path(d)
            env = bootstrap.setup(self.options(), directory, directory)
            self.assertEqual(env["SNAPMAKER_MQTT_PASSWORD"], "test-only-password")
            config = json.loads((directory / "monitor_config.json").read_text())
            self.assertNotIn("mqtt_password", config)
            self.assertEqual(json.loads((directory / "artisan_config.json").read_text()),
                             {"auto_light_enabled": True, "auto_light_brightness": 65})
            dashboard = (directory / "artisan_dashboard.generated.yaml").read_text()
            self.assertIn('title: "Workshop\'s Printer"', dashboard)
            self.assertIn("sensor.workshop_printer_printer_status", dashboard)
            self.assertNotIn("snapmaker_artisan_", dashboard)
            self.assertNotIn("test-only-password", dashboard)
            if os.name != "nt":
                self.assertEqual((directory / "monitor_config.json").stat().st_mode & 0o777, 0o600)
            options = self.options()
            options["auto_light_enabled"] = False
            bootstrap.setup(options, directory, directory)
            self.assertFalse(json.loads((directory / "artisan_config.json").read_text())["auto_light_enabled"])

    def test_validation(self):
        for key, value in [("printer_host", ""), ("mqtt_password", ""), ("auto_light_brightness", 0),
                           ("auto_light_enabled", "yes"), ("device_id", "bad name"),
                           ("base_topic", "invalid/#"), ("device_name", "line\nbreak")]:
            options = self.options()
            options[key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                bootstrap.validate_options(options)

    def test_shared_files(self):
        for path in (APP / "monitor").rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts:
                self.assertEqual(path.read_bytes(), (ROOT / path.relative_to(APP)).read_bytes())
        for name in ("requirements.txt", "LICENSE"):
            self.assertEqual((APP / name).read_bytes(), (ROOT / name).read_bytes())
        self.assertEqual((APP / "dashboard.yaml").read_bytes(), (ROOT / "homeassistant/dashboard.yaml").read_bytes())


if __name__ == "__main__":
    unittest.main()
