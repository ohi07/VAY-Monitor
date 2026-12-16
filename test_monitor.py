import unittest

from aiohttp.test_utils import AioHTTPTestCase
from aiohttp import WSServerHandshakeError

from monitor import HOST, app, rate


class Tests(AioHTTPTestCase):
    async def get_application(self):
        return app()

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
