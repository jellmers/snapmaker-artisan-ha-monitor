"""Offline App setup and packaging tests (no Docker or network)."""
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import unittest
import importlib.util
from unittest.mock import patch, Mock

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "artisan_monitor"
spec = importlib.util.spec_from_file_location("app_bootstrap", APP / "bootstrap.py")
bootstrap = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bootstrap)


class AppTests(unittest.TestCase):
    def options(self):
        return dict(printer_host="192.0.2.9", device_name="Workshop's Printer",
                    device_id="workshop_printer", base_topic="workshop/artisan",
                    mqtt_mode="manual", mqtt_host="core-mosquitto", mqtt_port=1883, mqtt_username="monitor",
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

    def test_auto_mqtt(self):
        options = self.options()
        options["mqtt_mode"] = "auto"
        auto = dict(mqtt_host="broker.local", mqtt_port=1883, mqtt_username="apps", mqtt_password="new-test-secret")
        self.assertEqual(bootstrap.validate_options(options, lambda: auto)["mqtt_password"], "new-test-secret")
        self.assertEqual(bootstrap.validate_options(options, lambda: auto)["mqtt_host"], "broker.local")
        for key in auto:
            options.pop(key, None)
        self.assertEqual(bootstrap.validate_options(options, lambda: auto)["mqtt_username"], "apps")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            env = bootstrap.setup(options, path, path, lambda: auto)
            self.assertEqual(env["SNAPMAKER_MQTT_PASSWORD"], "new-test-secret")
            self.assertNotIn("new-test-secret", (path / "monitor_config.json").read_text())

    def test_supervisor_discovery(self):
        response = Mock()
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        response.read.return_value = json.dumps({"result":"ok", "data":{"host":"core-mosquitto","port":1883,
            "username":"addons","password":"test-only-secret","ssl":False}}).encode()
        opener = Mock()
        opener.open.return_value = response
        with patch.dict(os.environ, {"SUPERVISOR_TOKEN":"test-only-token"}), patch.object(bootstrap.urllib.request,"build_opener",return_value=opener):
            config = bootstrap.discover_mqtt()
            self.assertEqual(config["mqtt_username"], "addons")
            request = opener.open.call_args.args[0]
            self.assertEqual(request.full_url, "http://supervisor/services/mqtt")
            self.assertEqual(request.get_header("Authorization"), "Bearer test-only-token")
            response.read.return_value = b'{"result":"error"}'
            with self.assertRaises(ValueError):
                bootstrap.discover_mqtt()
            response.read.return_value = b'{"result":"ok","data":{"ssl":true}}'
            with self.assertRaisesRegex(ValueError,"TLS"):
                bootstrap.discover_mqtt()

    def test_shared_files(self):
        for path in (APP / "monitor").rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts:
                self.assertEqual(path.read_bytes(), (ROOT / path.relative_to(APP)).read_bytes())
        for name in ("requirements.txt", "LICENSE"):
            self.assertEqual((APP / name).read_bytes(), (ROOT / name).read_bytes())
        self.assertEqual((APP / "dashboard.yaml").read_bytes(), (ROOT / "homeassistant/dashboard.yaml").read_bytes())


if __name__ == "__main__":
    unittest.main()
