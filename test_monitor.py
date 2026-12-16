import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import history
import sensors

from aiohttp.test_utils import AioHTTPTestCase
from aiohttp import WSServerHandshakeError

from monitor import HOST, app, rate


class Tests(AioHTTPTestCase):
    async def get_application(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        return app(Path(temp.name) / "test.sqlite3")

    def test_rates(self):
        self.assertEqual(rate(100, 20, 2), 40)
        self.assertEqual(rate(1, 100, 2), 0)
        self.assertEqual(rate(1, 1, 0), 0)

    async def test_origin(self):
        with self.assertRaises(WSServerHandshakeError) as error:
            await self.client.ws_connect("/live", headers={"Host": HOST}, origin="https://example.org")
        self.assertEqual(error.exception.status, 403)

    async def test_stream(self):
        async with self.client.ws_connect("/live", headers={"Host": HOST}, origin="http://" + HOST) as ws:
            for _ in range(2):
                data = await ws.receive_json(timeout=5)
                for key in ("cpu", "ram", "disk"):
                    self.assertTrue(0 <= data[key] <= 100)
                self.assertGreaterEqual(data["down"], 0)
                self.assertLessEqual(len(data["tasks"]), 50)

    async def test_history(self):
        headers = {"Host": HOST, "X-VAY": "history"}
        async with self.client.ws_connect("/live", headers={"Host": HOST}, origin="http://" + HOST) as ws:
            self.assertTrue((await ws.receive_json(timeout=5))["recording"])
            for seconds in (900, 86400):
                response = await self.client.get(f"/history?seconds={seconds}", headers=headers)
                rows = await response.json()
                self.assertEqual(set(rows[-1]), set(history.COLUMNS) | {"bucket"})
        self.assertEqual((await self.client.get("/history?seconds=1", headers=headers)).status, 400)
        self.assertEqual((await self.client.get("/history?seconds=900")).status, 403)

    async def test_assets(self):
        for path in ["/", "/react.js", "/react-dom.js", "/app.js", "/style.css"]:
            async with self.client.get(path) as response:
                self.assertEqual(response.status, 200)
                self.assertTrue(await response.read())
        self.assertEqual((await self.client.get("/metrics.sqlite3")).status, 404)


class HardwareTests(unittest.TestCase):
    @patch("sensors.shutil.which", return_value=None)
    def test_missing_driver(self, _):
        self.assertEqual(sensors.nvidia(), [])

    @patch("sensors.shutil.which", return_value="nvidia-smi")
    @patch("sensors.subprocess.check_output")
    def test_gpu_readings(self, run, _):
        run.return_value = "NVIDIA GeForce RTX 4090, 93, 74, 14000, 24564\nGPU 2, N/A, NaN, 0, 8192\n"
        first, second = sensors.nvidia()
        self.assertEqual(first["temp"], 74)
        self.assertEqual(first["load"], 93)
        self.assertEqual(first["used"], 14000)
        self.assertIsNone(second["load"])
        self.assertIsNone(second["temp"])
        self.assertEqual(second["used"], 0)
        run.side_effect = subprocess.TimeoutExpired("nvidia-smi", 2)
        self.assertEqual(sensors.nvidia(), [])

    @patch("sensors.sys.platform", "linux")
    @patch("sensors.psutil.sensors_temperatures", create=True)
    def test_cpu_sensor_selection(self, probe):
        probe.return_value = {"nvme": [SimpleNamespace(current=80)]}
        self.assertIsNone(sensors.cpu_temperature())
        probe.return_value["coretemp"] = [SimpleNamespace(current=n) for n in [32, 55]]
        self.assertEqual(sensors.cpu_temperature(), 55)


class HistoryTests(unittest.TestCase):
    def test_rollups_and_retention(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "history.db"
            for ts, load in [(0, 20), (86400, 60), (86405, 80)]:
                history.save(path, dict.fromkeys(history.COLUMNS, None) | {"ts": ts, "cpu": load})
            self.assertFalse(history.read(path, 900, 10))
            self.assertEqual(len(history.read(path, 900, 86405)), 2)
            rows = history.read(path, 86400, 86405)
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["cpu"], 70)
            self.assertIsNone(rows[0]["gpu"])


class ShutdownTests(unittest.IsolatedAsyncioTestCase):
    async def test_cleanup_waits_for_pending_write(self):
        import asyncio
        import threading
        from aiohttp.test_utils import TestServer

        started, finished = threading.Event(), threading.Event()

        def slow_write(path, data):
            started.set()
            threading.Event().wait(0.15)
            finished.set()

        with patch("history.save", slow_write):
            async with TestServer(app()):
                self.assertTrue(await asyncio.to_thread(started.wait, 5))
            self.assertTrue(finished.is_set())
