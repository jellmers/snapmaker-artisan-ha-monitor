"""Offline blueprint checks; HA and iOS delivery are not simulated."""
from datetime import datetime
from pathlib import Path
import re
from types import SimpleNamespace
import unittest

import yaml
from jinja2.nativetypes import NativeEnvironment

ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "homeassistant/blueprints/automation/artisan_print_notifications.yaml"


class BlueprintLoader(yaml.SafeLoader):
    pass


BlueprintLoader.add_constructor("!input", lambda loader, node: ("input", loader.construct_scalar(node)))
ENV = NativeEnvironment()
ENV.tests["match"] = lambda value, pattern: bool(re.match(pattern, value))
BLUEPRINT = yaml.load(PATH.read_text(encoding="utf-8"), Loader=BlueprintLoader)


def render(template, **variables):
    return ENV.from_string(template).render(**variables)


def event_ids(*states):
    return [t["id"] for old, new in zip(states, states[1:])
            for t in BLUEPRINT["triggers"] if old in t["from"] and new == t["to"]]


class NotificationTests(unittest.TestCase):
    def test_inputs(self):
        inputs = BLUEPRINT["blueprint"]["input"]
        refs = set(re.findall(r"!input ([a-z_]+)", PATH.read_text(encoding="utf-8")))
        self.assertEqual(refs, set(inputs))
        self.assertEqual(inputs["daytime_critical"]["default"], False)
        self.assertEqual(inputs["quiet_enabled"]["default"], True)

    def test_transitions(self):
        self.assertEqual(event_ids("Idle", "Starting", "Running", "Pausing", "Paused",
                                   "Resuming", "Running", "Finishing", "Completed", "Idle"),
                         ["running", "paused", "completed"])
        self.assertEqual(event_ids("Running", "Stopping", "Stopped", "Idle"), ["stopped"])
        self.assertEqual(event_ids("Running", "Idle"), ["idle"])
        self.assertEqual(event_ids("unavailable", "Running", "Running"), [])
        self.assertEqual(event_ids("unknown", "Idle"), [])

    def test_quiet_boundaries(self):
        quiet = BLUEPRINT["actions"][0]["variables"]["quiet_now"]
        defaults = dict(quiet_enabled=True, quiet_start="22:00:00",
                        weekday_end="08:00:00", weekend_end="09:30:00")
        for moment, expected in [
            ("2026-12-31 07:59:59", True),
            ("2026-12-31 08:00:00", False),
            ("2027-01-01 21:59:59", False),
            ("2027-01-01 22:00:00", True),
            ("2027-01-02 09:29:59", True),
            ("2027-01-02 09:30:00", False),
            ("2027-01-03 09:29:59", True),
            ("2027-01-04 08:00:00", False),
        ]:
            with self.subTest(moment=moment):
                self.assertEqual(str(render(quiet, **defaults, now=lambda: datetime.fromisoformat(moment))).strip(),
                                 str(expected))
        self.assertEqual(str(render(quiet, **{**defaults, "quiet_enabled": False},
                                    now=lambda: datetime(2027, 1, 2, 1))).strip(), "False")
        self.assertEqual(str(render(quiet, **{**defaults, "weekend_end": "10:00:00"},
                                    now=lambda: datetime(2027, 1, 2, 9, 45))).strip(), "True")

    def test_payloads_and_priority(self):
        actions = BLUEPRINT["actions"][1]
        silent, critical = actions["choose"]
        self.assertEqual(silent["conditions"], "{{ quiet_now }}")
        self.assertEqual(silent["sequence"][0]["data"]["data"]["push"],
                         {"sound": "none", "interruption-level": "passive"})
        push = critical["sequence"][0]["data"]["data"]["push"]
        self.assertEqual(push["sound"]["critical"], 1)
        for event, volume in {"paused": .8, "stopped": 1., "completed": .5, "idle": .5}.items():
            trigger = SimpleNamespace(id=event)
            self.assertTrue(render(critical["conditions"], daytime_critical=True, trigger=trigger))
            self.assertFalse(render(critical["conditions"], daytime_critical=False, trigger=trigger))
            self.assertAlmostEqual(render(push["sound"]["volume"], trigger=trigger), volume)
        self.assertFalse(render(critical["conditions"], daytime_critical=True, trigger=SimpleNamespace(id="running")))
        self.assertEqual(actions["default"][0]["data"]["data"]["push"]["interruption-level"], "active")

    def test_service_guard(self):
        cond = BLUEPRINT["conditions"][0]["value_template"]
        for service, expected in [("notify.mobile_app_test_phone", True), ("notify.notify", False),
                                  ("switch.turn_on", False), ("notify.mobile_app_", False)]:
            self.assertEqual(render(cond, notify_service=service, trigger=SimpleNamespace(id="running")), expected)
        self.assertFalse(render(cond, notify_service="notify.mobile_app_test_phone"))
