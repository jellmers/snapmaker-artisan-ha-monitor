"""Offline simulated HA API tests; no live connection or admin token."""
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock
import json
import importlib.util

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "artisan_monitor"
spec = importlib.util.spec_from_file_location("dashboard_install", APP / "dashboard_install.py")
dash = importlib.util.module_from_spec(spec)
spec.loader.exec_module(dash)

class FakeAPI:
    def __init__(self, registry, dashboards=None):
        self.registry = registry
        self.dashboards = dashboards or []
        self.calls = []
        self.config = None
    def call(self, kind, **kwargs):
        self.calls.append(kind)
        if kind == "lovelace/dashboards/list":
            return self.dashboards
        if kind == "config/entity_registry/list":
            return self.registry
        if kind == "lovelace/dashboards/create":
            self.dashboards.append(kwargs)
            return {"id": "new"}
        if kind == "lovelace/config/save":
            self.config = kwargs["config"]
            return None
        raise AssertionError(kind)

class DashboardTests(unittest.TestCase):
    def setUp(self):
        self.expected = {"sensor.test_elapsed_print_time": ("sensor", "test_elapsed_seconds"),
                         "binary_sensor.test_printer_connection": ("binary_sensor", "test_connection")}
        self.registry = [
            {"entity_id":"sensor.custom_elapsed", "platform":"mqtt", "unique_id":"test_elapsed_seconds"},
            {"entity_id":"binary_sensor.custom_connection", "platform":"mqtt", "unique_id":"test_connection"}]
        self.template = """title: Workshop
views:
  - title: Printer
    cards:
      - type: markdown
        content: |
          {% set p = 'sensor.test_' %}
          {{ states(p ~ 'elapsed_print_time') }}
      - type: tile
        entity: binary_sensor.test_printer_connection
"""
    def create(self, api):
        return dash.create_if_absent(api, "Workshop", "test", True, self.template,
                                     self.expected, attempts=1, pause=lambda n: None)
    def test_create_then_never_overwrite(self):
        api = FakeAPI(self.registry)
        self.assertEqual(self.create(api), "created")
        cards = api.config["views"][0]["cards"]
        self.assertIn("sensor.custom_elapsed", cards[0]["content"])
        self.assertEqual(cards[1]["entity"], "binary_sensor.custom_connection")
        saved = api.config
        self.assertEqual(self.create(api), "exists")
        self.assertEqual(api.calls.count("lovelace/config/save"), 1)
        self.assertEqual(api.config, saved)
    def test_existing_title(self):
        api = FakeAPI(self.registry, [{"url_path":"my-custom-dashboard", "title":"Workshop"}])
        self.assertEqual(self.create(api), "exists")
        self.assertEqual(api.calls, ["lovelace/dashboards/list"])
    def test_missing_or_disabled_entity_no_create(self):
        for registry in ([], [dict(item, disabled_by="user") for item in self.registry]):
            api = FakeAPI(registry)
            with self.assertRaises(dash.DashboardError):
                self.create(api)
            self.assertNotIn("lovelace/dashboards/create", api.calls)
    def test_websocket_auth(self):
        socket = Mock()
        socket.recv.side_effect = [json.dumps({"type":"auth_required"}),json.dumps({"type":"auth_ok"}),
            json.dumps({"type":"result","id":1,"success":True,"result":[]})]
        api = dash.HA(socket)
        api.authenticate("test-token")
        self.assertEqual(api.call("lovelace/dashboards/list"), [])
        self.assertEqual(json.loads(socket.send.call_args_list[0].args[0]), {"type":"auth","access_token":"test-token"})
    def test_disabled_opt_in_no_network(self):
        # Import of websocket is lazy after the opt-in, so absent dependency is fine.
        self.assertIsNone(dash.install({"create_dashboard":False}, "test", "test", self.template))

if __name__ == "__main__":
    unittest.main()
