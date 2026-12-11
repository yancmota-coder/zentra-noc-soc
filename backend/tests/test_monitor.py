import socket
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from app import monitor


class MonitorTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path_patch = patch.object(monitor, "DB_PATH", Path(self.temp_dir.name) / "test.db")
        self.db_path_patch.start()
        monitor.init_db()

    def tearDown(self):
        self.db_path_patch.stop()
        self.temp_dir.cleanup()

    def test_ping_command_uses_native_windows_options(self):
        with patch.object(monitor.platform, "system", return_value="Windows"):
            self.assertEqual(
                monitor.ping_command("192.168.1.1"),
                ["ping", "-n", "1", "-w", "2000", "192.168.1.1"],
            )

    def test_interface_rates_feed_interfaces_history_and_reports(self):
        base = datetime.now(timezone.utc).replace(microsecond=0) - timedelta(seconds=10)
        counters = [
            SimpleNamespace(bytes_sent=1000, bytes_recv=2000, errin=0, errout=0),
            SimpleNamespace(bytes_sent=1001000, bytes_recv=502000, errin=1, errout=2),
        ]
        with (
            patch.object(monitor.psutil, "net_io_counters", side_effect=[
                {"Ethernet": counters[0]}, {"Ethernet": counters[1]}
            ]),
            patch.object(monitor.psutil, "net_if_stats", return_value={
                "Ethernet": SimpleNamespace(isup=True, speed=100)
            }),
            patch.object(monitor.psutil, "net_if_addrs", return_value={
                "Ethernet": [SimpleNamespace(family=socket.AF_INET, address="192.168.1.10")]
            }),
            patch.object(monitor, "now_iso", side_effect=[
                base.isoformat(), (base + timedelta(seconds=10)).isoformat()
            ]),
        ):
            monitor.sample_interfaces()
            monitor.sample_interfaces()

        interface = monitor.get_interfaces()[0]
        self.assertEqual(interface["state"], "Up")
        self.assertEqual(interface["ip"], "192.168.1.10")
        self.assertAlmostEqual(interface["rx_mbps"], 0.4)
        self.assertAlmostEqual(interface["tx_mbps"], 0.8)
        self.assertEqual(interface["errors"], 3)
        self.assertAlmostEqual(monitor.interface_totals()["bandwidth_mbps"], 1.2)
        self.assertAlmostEqual(monitor.get_history()[-1]["bandwidth"], 1.2)
        self.assertGreater(monitor.get_reports()["top_interfaces"][0]["traffic_gb"], 0)


if __name__ == "__main__":
    unittest.main()
