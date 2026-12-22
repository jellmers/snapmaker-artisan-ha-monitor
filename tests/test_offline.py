"""Offline regression suite: no sockets or real broker required."""
import importlib
import json
import pathlib
import re
import shutil
import sys
import tempfile
import time
import types
import unittest
from unittest.mock import Mock

ROOT = pathlib.Path(__file__).resolve().parents[1]

class Offline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.work = pathlib.Path(cls.temp.name)
        shutil.copytree(ROOT / 'monitor', cls.work / 'monitor')
        config = json.loads((ROOT / 'monitor/monitor_config.example.json').read_text())
        config.update(printer_host='192.0.2.10', mqtt_host='192.0.2.20')
        (cls.work / 'monitor/monitor_config.json').write_text(json.dumps(config))
        sys.path.insert(0, str(cls.work / 'monitor'))
        sys.path.insert(0, str(ROOT / 'orcaslicer'))
        # Paho is represented by a test double only: no broker calls are made.
        paho = types.ModuleType('paho')
        mqtt = types.ModuleType('paho.mqtt')
        client = types.ModuleType('paho.mqtt.client')
        paho.mqtt = mqtt
        mqtt.client = client
        sys.modules.update({'paho':paho, 'paho.mqtt':mqtt, 'paho.mqtt.client':client})
        cls.a = importlib.import_module('artisan_service')
        cls.m = importlib.import_module('artisan_mqtt')
        cls.d = importlib.import_module('artisan_discovery')
        cls.o = importlib.import_module('artisan_metadata')
        cls.g = importlib.import_module('configure')
    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()
    def test_config(self):
        self.assertEqual(self.a.IP,'192.0.2.10')
        self.assertEqual(self.m.MQTT_HOST,'192.0.2.20')
        self.assertEqual(self.d.BASE,self.m.BASE_TOPIC)
        self.assertFalse(self.a.AUTO_LIGHT_ENABLED)
    def test_gcode_unchanged(self):
        file=self.work/'example.gcode'
        original=b'G28\nG1 X10\n; estimated printing time (normal mode) = 53m 45s\n'
        file.write_bytes(original)
        meta=self.o.analyze(file,'example.gcode')
        self.assertEqual(meta['total_lines'],3)
        self.assertEqual(meta['estimated_seconds'],3225)
        self.assertEqual(file.read_bytes(),original)
        file.write_bytes(b';Lines:500\n;Estimated Print Time:100\nG1 X0\n')
        self.assertEqual(self.o.analyze(file,'example.gcode')['total_lines'],500)
    def test_generated_pair(self):
        directory=self.work/'orca'
        directory.mkdir()
        config,package=self.g.generate('http://ha.example:8123','snapmaker/artisan',directory)
        url=json.loads(config.read_text())['webhook_url']
        self.assertIn(url.rsplit('/',1)[1],package.read_text())
        self.assertIn('local_only: true',package.read_text())
        with self.assertRaises(FileExistsError):
            self.g.generate('http://ha.example:8123','snapmaker/artisan',directory)
    def test_packet_fragmentation(self):
        lib=importlib.import_module('main')
        packet=lib.SACPPacket(1,0,0,10,1,160,b'\x00\x02\x01')
        raw=bytearray(packet.encode())
        class Socket:
            def settimeout(self, timeout): pass
            def recv(self, count):
                size=min(count,2,len(raw))
                value=bytes(raw[:size])
                del raw[:size]
                return value
        parsed=lib.read_packet(Socket(),1)
        self.assertEqual(parsed.data,packet.data)
        self.assertEqual(parsed.command_id,160)
        self.assertFalse(raw)
    def test_job_metadata_and_cancel(self):
        a,m=self.a,self.m
        a.state.clear(); a.last.clear(); a.metadata_seen.clear()
        tracker=a.PrintJobInfo()
        a.print_job_info=tracker
        a.state.update(available=True,status_code=0)
        a.last[(1,160)]=time.monotonic()
        tracker.tick(None)
        info=dict(source='orca_artisan',schema=1,filename='sample.gcode',total_lines=1000,estimated_seconds=600,captured_epoch=int(time.time()),job_id='a'*32)
        self.assertFalse(a.queue_print_metadata(dict(info,captured_epoch=0)))
        self.assertTrue(a.queue_print_metadata(info))
        self.assertFalse(a.queue_print_metadata(info))
        a.state['status_code']=1
        tracker.tick(None)
        a.state.update(status_code=2,current_line=200,elapsed_seconds=100)
        a.last[(172,160)]=a.last[(172,165)]=time.monotonic()
        tracker.tick(None)
        out=m.prepare_state()
        self.assertEqual(out['print_progress'],20)
        self.assertIsNotNone(out['estimated_completion'])
        a.state['status_code']=4
        tracker.tick(None)
        self.assertIsNone(m.prepare_state()['estimated_completion'])
        a.state['status_code']=6
        tracker.tick(None)
        self.assertNotIn('print_filename',m.prepare_state())
        self.assertIsNone(a.pending_metadata())
    def test_discovery_payloads(self):
        d=self.d
        d.client=Mock()
        d.client.publish.return_value.is_published.return_value=True
        for register in (d.register_entities,d.register_enclosure_entities,d.register_print_info_entities,d.register_diagnostic_entities):
            register()
        calls=d.client.publish.call_args_list
        unique=set()
        entity_ids=set()
        for call in calls:
            topic,payload=call.args[:2]
            self.assertTrue(topic.startswith('homeassistant/'))
            v=json.loads(payload)
            self.assertNotIn(v['unique_id'],unique)
            unique.add(v['unique_id'])
            self.assertNotIn(v['default_entity_id'],entity_ids)
            entity_ids.add(v['default_entity_id'])
            self.assertEqual(v['device']['name'],'Snapmaker Artisan')
        self.assertGreater(len(unique),40)
        dashboard=(ROOT / "homeassistant/dashboard.yaml").read_text()
        for entity in re.findall(r"(?:sensor|binary_sensor|light|switch)\.snapmaker_artisan_[a-z0-9_]+", dashboard):
            self.assertIn(entity,entity_ids)
        for suffix in re.findall(r"p ~ '([a-z0-9_]+)'",dashboard):
            self.assertIn("sensor.snapmaker_artisan_"+suffix,entity_ids)
        # Full dashboard preflight with old, migrated or user-renamed entity IDs.
        from importlib.util import spec_from_file_location, module_from_spec
        spec = spec_from_file_location("dashboard_check", ROOT / "artisan_monitor/dashboard_install.py")
        installer = module_from_spec(spec)
        spec.loader.exec_module(installer)
        expected = installer.expected_entities()
        self.assertEqual(set(expected), entity_ids)
        registry = [{"entity_id": name.replace("snapmaker_artisan_", "existing_printer_"),
                     "platform":"mqtt", "unique_id": identity[1]}
                    for name, identity in expected.items()]
        rendered = installer.dashboard_with_registry(dashboard, "snapmaker_artisan", expected, registry)
        import yaml
        self.assertIsInstance(yaml.safe_load(rendered)["views"], list)
        self.assertIn("sensor.existing_printer_elapsed_print_time", rendered)
        self.assertIn("binary_sensor.existing_printer_printer_connection", rendered)
        self.assertNotIn("p ~ '", rendered)


if __name__ == '__main__':
    unittest.main()
