import json
import os
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import importlib.util

module_path = Path(__file__).with_name("monitor.py")
module_spec = importlib.util.spec_from_file_location("searxng_monitor", module_path)
monitor_module = importlib.util.module_from_spec(module_spec)
module_spec.loader.exec_module(monitor_module)


class TestRuntimeSecurity(unittest.TestCase):
    def setUp(self):
        self.monitor = monitor_module.SearXNGMonitor.__new__(monitor_module.SearXNGMonitor)
        self.monitor.port = 18080
        self.monitor.mqtt_enabled = True
        self.monitor.mqtt_connected = True
        self.monitor.mqtt_base_topic = "searxng"
        self.monitor.discovery_prefix = "homeassistant"
        self.monitor.instance_name = "SearXNG"
        self.monitor.mqtt_client = MagicMock()
        self.monitor.mqtt_client.publish.return_value.rc = 0
        self.monitor._published_engines = set()

    def test_mqtt_uses_tls_when_service_requests_it(self):
        mqtt_module = types.ModuleType("paho.mqtt.client")
        mqtt_module.CallbackAPIVersion = types.SimpleNamespace(VERSION2="version2")
        mqtt_module.Client = MagicMock(return_value=self.monitor.mqtt_client)
        mqtt_package = types.ModuleType("paho.mqtt")
        mqtt_package.client = mqtt_module
        paho_package = types.ModuleType("paho")
        paho_package.mqtt = mqtt_package

        with patch.dict(
            "sys.modules",
            {"paho": paho_package, "paho.mqtt": mqtt_package, "paho.mqtt.client": mqtt_module},
        ):
            self.monitor._connect_mqtt({
                "host": "core-mosquitto",
                "port": 8883,
                "username": "searxng",
                "password": "secret",
                "ssl": True,
            })

        self.monitor.mqtt_client.tls_set.assert_called_once_with()
        self.monitor.mqtt_client.connect_async.assert_called_once_with(
            "core-mosquitto", 8883, keepalive=60
        )

    def test_removed_engine_state_and_discovery_topics_are_cleaned_up(self):
        self.monitor._published_engines = {"request", "engine_google"}
        self.monitor._save_published_engines = MagicMock()

        self.monitor._process_stats({
            "requests": 5,
            "average_response_time": 42,
            "engines": {"Google": {"total": 2, "average_response_time": 12}},
        })

        publications = [call.args for call in self.monitor.mqtt_client.publish.call_args_list]
        removed_topic = next(
            publication[0]
            for publication in publications
            if publication[0] == "homeassistant/sensor/request/config"
        )
        self.assertEqual(
            self.monitor.mqtt_client.publish.call_args_list[-1].args[1],
            "",
        )
        self.assertEqual(self.monitor._published_engines, {"engine_google"})
        self.assertEqual(removed_topic, "homeassistant/sensor/request/config")

    def test_published_state_file_is_written_atomically(self):
        with tempfile.TemporaryDirectory() as directory:
            state_path = Path(directory) / "state.json"
            state_path.write_text("[]", encoding="utf-8")
            self.monitor._published_engines = {"engine_google"}
            self.monitor._state_path = str(state_path)

            self.monitor._save_published_engines()

            self.assertEqual(json.loads(state_path.read_text(encoding="utf-8")), ["engine_google"])
            self.assertFalse(state_path.with_name("state.json.tmp").exists())

    def test_published_state_uses_configured_writable_path(self):
        with tempfile.TemporaryDirectory() as directory:
            state_path = Path(directory) / "monitor" / "state.json"
            state_path.parent.mkdir()
            state_path.write_text('["engine_old"]', encoding="utf-8")
            self.monitor._published_engines = {"engine_new"}

            with patch.dict(
                "os.environ", {"SEARXNG_MONITOR_STATE_PATH": str(state_path)}
            ):
                self.assertEqual(self.monitor._load_published_engines(), {"engine_old"})
                self.monitor._save_published_engines()

            self.assertEqual(
                json.loads(state_path.read_text(encoding="utf-8")), ["engine_new"]
            )

    def test_startup_creates_private_monitor_state_directory(self):
        run_script = Path(__file__).with_name("run.sh").read_text(encoding="utf-8")

        self.assertIn("set -eu", run_script)
        self.assertIn('MONITOR_STATE_DIR="/data/searxng-monitor"', run_script)
        self.assertIn('chown "$MONITOR_UID:$MONITOR_GID" "$MONITOR_STATE_DIR"', run_script)
        self.assertIn('chmod 700 "$MONITOR_STATE_DIR"', run_script)
        self.assertIn('MONITOR_OPTIONS_FILE="/run/searxng-monitor/options.json"', run_script)
        self.assertIn('env -i', run_script)
        self.assertIn('-I -S -c', run_script)
        self.assertIn('GRANIAN_BLOCKING_THREADS="4"', run_script)
        self.assertIn('GRANIAN_WORKERS_KILL_TIMEOUT="30s"', run_script)
        self.assertIn('GRANIAN_BLOCKING_THREADS_IDLE_TIMEOUT="5m"', run_script)
        self.assertIn('GRANIAN_WEBSOCKETS="false"', run_script)
        self.assertIn('GRANIAN_PROCESS_NAME="searxng"', run_script)
        self.assertNotIn('"$PYTHON" -I /generate_settings.py', run_script)
        dockerfile = Path(__file__).with_name("Dockerfile").read_text(encoding="utf-8")
        self.assertIn("chown root:root /usr/local/searxng", dockerfile)
        self.assertNotIn('chown -R "$SEARXNG_UID:$SEARXNG_GID" "$VALKEY_DATA_DIR"', run_script)
        self.assertIn("Ignoring symlinked legacy MQTT engine state", run_script)
        self.assertIn("migrate_monitor_state", run_script)
        self.assertNotIn('mv /data/searxng_mqtt_engines.json "$MONITOR_STATE_FILE"', run_script)
        self.assertIn('export SEARXNG_MONITOR_STATE_PATH="$MONITOR_STATE_FILE"', run_script)

    def test_migrate_monitor_state_rejects_symlinks(self):
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "target.json"
            target.write_text('["engine"]', encoding="utf-8")
            source = Path(directory) / "legacy.json"
            try:
                source.symlink_to(target)
            except OSError:
                self.skipTest("Symlinks are not available in this test environment")

            destination = Path(directory) / "monitor" / "engine-state.json"
            destination.parent.mkdir()

            self.assertFalse(
                monitor_module.migrate_monitor_state(
                    str(source), str(destination), 65534, 65534
                )
            )
            self.assertFalse(destination.exists())

    def test_migrate_monitor_state_copies_regular_file_atomically(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "legacy.json"
            source.write_text('["engine_google"]', encoding="utf-8")
            destination = Path(directory) / "monitor" / "engine-state.json"
            destination.parent.mkdir()

            with patch.object(monitor_module.os, "fchown", lambda *_: None, create=True), \
                 patch.object(monitor_module.os, "fchmod", lambda *_: None, create=True):
                migrated = monitor_module.migrate_monitor_state(
                    str(source), str(destination), 65534, 65534
                )
            self.assertTrue(migrated)
            self.assertFalse(source.exists())
            self.assertEqual(
                json.loads(destination.read_text(encoding="utf-8")),
                ["engine_google"],
            )


if __name__ == "__main__":
    unittest.main()
