import importlib.util
import json
import re
import tempfile
import types
import unittest
from threading import Event
from pathlib import Path
from unittest.mock import MagicMock, patch

module_path = Path(__file__).with_name("monitor.py")
spec = importlib.util.spec_from_file_location("searxng_monitor", module_path)
monitor_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(monitor_module)


class FakeResponse:
    def __init__(self, payload: bytes, content_type: str = "application/json"):
        self._payload = payload
        self.headers = {"Content-Type": content_type}

    def read(self):
        return self._payload

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        return False


class TestMonitor(unittest.TestCase):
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

    def test_mqtt_topic_prefix_rejects_wildcards_and_uses_default(self):
        self.assertEqual(
            monitor_module.normalize_mqtt_topic_prefix("search/metrics", "searxng"),
            "search/metrics",
        )
        self.assertEqual(
            monitor_module.normalize_mqtt_topic_prefix("search/+", "searxng"),
            "searxng",
        )
        self.assertEqual(
            monitor_module.normalize_mqtt_topic_prefix("///", "searxng"),
            "searxng",
        )

    def test_mqtt_client_id_is_ascii_safe_and_bounded(self):
        client_id = monitor_module.make_mqtt_client_id("Office #1 Café / SearXNG")

        self.assertEqual(client_id, "searxng-office-1-caf-se")
        self.assertRegex(client_id, re.compile(r"^[a-z0-9-]+$"))
        self.assertLessEqual(len(client_id), 23)

        self.assertEqual(
            monitor_module.make_mqtt_client_id("x" * 100),
            f"searxng-{'x' * 15}",
        )

    def test_monitor_options_copy_excludes_unneeded_app_options(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "options.json"
            destination = Path(directory) / "monitor-options.json"
            source.write_text(
                json.dumps({
                    "enable_metrics": True,
                    "enable_stats_entities": True,
                    "instance_name": "Private instance",
                    "enable_mqtt_discovery": True,
                    "mqtt_discovery_prefix": "homeassistant",
                    "mqtt_base_topic": "searxng",
                    "base_url": "https://private.example/",
                    "limiter_trusted_proxies": "192.168.1.1",
                }),
                encoding="utf-8",
            )

            monitor_module.write_monitor_options(str(source), str(destination))

            self.assertEqual(
                json.loads(destination.read_text(encoding="utf-8")),
                {
                    "enable_metrics": True,
                    "enable_stats_entities": True,
                    "instance_name": "Private instance",
                    "enable_mqtt_discovery": True,
                    "mqtt_discovery_prefix": "homeassistant",
                    "mqtt_base_topic": "searxng",
                },
            )

    def test_startup_drops_server_privileges_and_supervises_monitor(self):
        run_script = Path(__file__).with_name("run.sh").read_text(encoding="utf-8")

        self.assertIn("chown searxng:searxng \"$SETTINGS_FILE\"", run_script)
        self.assertIn("pwd.getpwnam(\"searxng\")", run_script)
        self.assertIn("run_monitor_as_monitor", run_script)
        self.assertIn("MONITOR_UID=65534", run_script)
        self.assertIn("MONITOR_GID=65534", run_script)
        self.assertIn("MONITOR_UID:$MONITOR_GID", run_script)
        self.assertIn("write_monitor_options", run_script)
        self.assertIn('chmod 600 "$MONITOR_OPTIONS_FILE"', run_script)
        self.assertIn("supervise_monitor()", run_script)
        self.assertIn("MONITOR_CHILD_PID", run_script)
        self.assertIn("start_valkey()", run_script)
        self.assertIn("VALKEY_PID", run_script)
        self.assertIn("unixsocket", run_script)
        self.assertIn("--appendonly no", run_script)
        self.assertIn("^[0-9a-fA-F]{64}$", run_script)

    def test_legacy_port_option_does_not_change_metrics_port(self):
        with tempfile.TemporaryDirectory() as directory:
            options_path = Path(directory) / "options.json"
            options_path.write_text(
                json.dumps({
                    "port": 12345,
                    "enable_stats_entities": True,
                    "enable_metrics": True,
                    "enable_mqtt_discovery": False,
                }),
                encoding="utf-8",
            )
            with patch.object(
                monitor_module.SearXNGMonitor, "_get_metrics_password", return_value="metrics"
            ):
                monitor = monitor_module.SearXNGMonitor(str(options_path))

        self.assertEqual(monitor.port, 18080)

    def test_parse_metrics(self):
        payload = """\
searxng_engines_request_count_total{engine_name="google"} 7
searxng_engines_response_time_total_seconds{engine_name="google"} 0.42
searxng_engines_request_count_total{engine_name="bing"} 3
"""
        self.assertEqual(
            self.monitor._parse_metrics(payload),
            {
                "requests": 10,
                "engines": {
                    "google": {"total": 7, "average_response_time": 420.0},
                    "bing": {"total": 3},
                },
                "average_response_time": 420.0,
            },
        )

    def test_get_stats_rejects_non_json_html(self):
        self.assertEqual(
            self.monitor._parse_metrics("<html>Service unavailable</html>"),
            {"requests": 0, "average_response_time": 0, "engines": {}},
        )

    def test_process_stats_publishes_discovery_and_state_topics(self):
        self.monitor._save_published_engines = MagicMock()
        self.assertTrue(self.monitor._process_stats({
            "requests": 10,
            "average_response_time": 42.5,
            "engines": {"Google News": {"total": 7, "average_response_time": 12.0}},
        }))

        publications = [call.args for call in self.monitor.mqtt_client.publish.call_args_list]
        topics = {publication[0] for publication in publications}
        self.assertIn("homeassistant/sensor/requests/config", topics)
        self.assertIn("searxng/sensor/requests/state", topics)
        self.assertIn("searxng/sensor/last_checked/state", topics)
        self.assertIn("searxng/sensor/engine_google_news/state", topics)

        discovery = next(publication[1] for publication in publications if publication[0] == "homeassistant/sensor/requests/config")
        payload = json.loads(discovery)
        self.assertEqual(payload["unique_id"], "searxng_requests")
        self.assertNotIn("object_id", payload)
        self.assertEqual(payload["default_entity_id"], "sensor.searxng_requests")
        self.assertEqual(payload["availability_topic"], "searxng/status")
        self.assertEqual(payload["state_class"], "total_increasing")
        self.assertEqual(payload["entity_category"], "diagnostic")
        self.assertEqual(payload["expire_after"], 180)

        last_checked_discovery = next(
            publication[1]
            for publication in publications
            if publication[0] == "homeassistant/sensor/last_checked/config"
        )
        self.assertEqual(json.loads(last_checked_discovery)["device_class"], "timestamp")

        attributes = next(
            publication[1]
            for publication in publications
            if publication[0] == "searxng/sensor/requests/attributes"
        )
        self.assertRegex(json.loads(attributes)["last_checked"], r"^20\d\d-\d\d-\d\dT.*\+00:00$")

        engine_discovery = next(
            publication[1]
            for publication in publications
            if publication[0] == "homeassistant/sensor/engine_google_news/config"
        )
        self.assertFalse(json.loads(engine_discovery)["enabled_by_default"])

    def test_publish_mqtt_is_noop_when_disabled(self):
        self.monitor.mqtt_enabled = False
        self.assertFalse(self.monitor._publish_mqtt("test/topic", "payload"))
        self.monitor.mqtt_client.publish.assert_not_called()

    def test_stop_publishes_retained_offline_status(self):
        self.monitor.stop_event = Event()
        self.monitor.mqtt_connected = True
        self.monitor.mqtt_client.publish.return_value.rc = 0

        self.monitor.stop()

        self.monitor.mqtt_client.publish.assert_called_once_with(
            "searxng/status", "offline", qos=1, retain=True
        )
        self.monitor.mqtt_client.disconnect.assert_called_once()
        self.monitor.mqtt_client.loop_stop.assert_called_once()
        self.assertTrue(self.monitor.stop_event.is_set())

    def test_disabled_monitor_returns_without_polling(self):
        self.monitor.enabled = False
        self.monitor._get_stats = MagicMock()

        self.monitor.run()

        self.monitor._get_stats.assert_not_called()

    def test_availability_changes_with_broker_connection(self):
        self.monitor._last_stats = None
        self.monitor._on_mqtt_connect(self.monitor.mqtt_client, None, {}, 0)
        self.assertTrue(self.monitor.mqtt_connected)
        self.monitor._on_mqtt_disconnect(self.monitor.mqtt_client, None, None, 1)
        self.assertFalse(self.monitor.mqtt_connected)
        availability = [call.args for call in self.monitor.mqtt_client.publish.call_args_list]
        self.assertEqual(availability[0][0], "searxng/status")
        self.assertEqual(availability[0][1], "online")

    def test_reconnect_republishes_last_stats(self):
        self.monitor._last_stats = {"requests": 3, "average_response_time": 10, "engines": {}}
        self.monitor._process_stats = MagicMock()
        self.monitor._on_mqtt_connect(self.monitor.mqtt_client, None, {}, 0)
        self.monitor._process_stats.assert_called_once_with(self.monitor._last_stats)

    def test_mqtt_client_uses_callback_api_v2(self):
        mqtt_module = types.ModuleType("paho.mqtt.client")
        mqtt_module.CallbackAPIVersion = types.SimpleNamespace(VERSION2="version2")
        mqtt_module.Client = MagicMock(return_value=self.monitor.mqtt_client)
        mqtt_package = types.ModuleType("paho.mqtt")
        mqtt_package.client = mqtt_module
        paho_package = types.ModuleType("paho")
        paho_package.mqtt = mqtt_package
        self.monitor.options = {}
        with patch.dict("sys.modules", {"paho": paho_package, "paho.mqtt": mqtt_package, "paho.mqtt.client": mqtt_module}):
            self.monitor._connect_mqtt({"host": "core-mosquitto", "port": 1883})
        mqtt_module.Client.assert_called_once_with(
            callback_api_version="version2", client_id="searxng-searxng"
        )

    def test_mqtt_service_config_uses_supervisor_token_and_retries(self):
        response = FakeResponse(
            json.dumps({
                "data": {
                    "host": "core-mosquitto",
                    "port": 1883,
                    "username": "searxng",
                    "password": "secret",
                }
            }).encode()
        )
        with patch.dict("os.environ", {"SUPERVISOR_TOKEN": "token"}), patch.object(
            monitor_module.urllib.request, "urlopen", return_value=response
        ) as urlopen:
            service = self.monitor._get_mqtt_service_config()

        self.assertEqual(service["host"], "core-mosquitto")
        self.assertEqual(service["password"], "secret")
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "http://supervisor/services/mqtt")
        self.assertEqual(request.get_header("Authorization"), "Bearer token")

if __name__ == "__main__":
    unittest.main()
